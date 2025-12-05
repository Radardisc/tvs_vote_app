"""
Comprehensive tests for TVS Scheduler.
Tests scheduler tasks that orchestrate TVS client calls with database updates.
"""

import pytest
from datetime import datetime, timedelta, timezone
from uuid import uuid4, UUID
from unittest.mock import AsyncMock, MagicMock, patch
from sqlalchemy.orm import Session

from tvs_scheduler import TVSScheduler, TVSSchedulerConfig
from tvs_client import TVSClient
from db.models import VoteStatus
from db.queries import (
    create_simple_vote,
    get_vote_by_uuid,
    update_vote_tvs_started,
    update_vote_urls,
)


# ============================================================================
# Mock Data Generators
# ============================================================================

def generate_simple_vote_data(vote_type="single_choice", days_from_now=0, duration_hours=24):
    """Generate data for create_simple_vote"""
    start_time = datetime.now(timezone.utc) + timedelta(days=days_from_now)
    end_time = start_time + timedelta(hours=duration_hours)

    options_map = {
        "single_choice": {"options": ["Option A", "Option B", "Option C"]},
        "multiple_choice": {"options": ["Feature 1", "Feature 2", "Feature 3"], "maxSelections": 2},
        "ranked_order": {"options": ["Candidate 1", "Candidate 2", "Candidate 3"], "mustRankAll": True},
        "point_distribution": {"options": ["Project A", "Project B"], "totalPoints": 100},
    }

    return {
        "title": f"Test Vote: {vote_type}",
        "vote_type": vote_type,
        "start_time": start_time,
        "end_time": end_time,
        "options": options_map[vote_type],
        "created_by": f"user_{uuid4().hex[:8]}",
    }


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def mock_tvs_client():
    """Create a mock TVS client"""
    client = AsyncMock(spec=TVSClient)
    return client


@pytest.fixture
def scheduler_config():
    """Create scheduler config with low retry limits for testing"""
    config = TVSSchedulerConfig()
    config.sync_interval = 1  # 1 second for tests
    config.max_retries = 3  # Low retry count for faster tests
    return config


@pytest.fixture
def scheduler(scheduler_config, mock_tvs_client):
    """Create a TVS scheduler with mocked client"""
    return TVSScheduler(scheduler_config, mock_tvs_client)


# ============================================================================
# Task 1: Start Scheduled Votes Tests
# ============================================================================

@pytest.mark.asyncio
async def test_task_start_scheduled_votes_success(db_session: Session, scheduler, mock_tvs_client):
    """Test successfully starting a scheduled vote on TVS"""
    # Create a vote that should start (scheduled in the past)
    vote_data = generate_simple_vote_data(days_from_now=-1, duration_hours=48)
    vote = await create_simple_vote(db_session, **vote_data)

    assert vote.tvs_sync_status == 'pending'
    assert vote.lifecycle.status == VoteStatus.SCHEDULED

    # Mock TVS response
    tvs_uuid = uuid4()
    mock_tvs_client.start_vote.return_value = {
        'vote_uuid': str(tvs_uuid),
        'quality': 'Healthy'
    }

    # Run the task
    await scheduler.task_start_scheduled_votes()

    # Verify TVS client was called
    assert mock_tvs_client.start_vote.called
    call_args = mock_tvs_client.start_vote.call_args
    assert call_args.kwargs['vote_type'] == vote.vote_type
    assert call_args.kwargs['vote_options'] == vote.vote_options
    assert call_args.kwargs['duration_seconds'] > 0

    # Verify database was updated
    db_session.refresh(vote)
    assert vote.tvs_vote_uuid == tvs_uuid
    assert vote.tvs_sync_status == 'started'
    assert vote.lifecycle.status == VoteStatus.OPEN
    assert vote.lifecycle.actual_start is not None


@pytest.mark.asyncio
async def test_task_start_scheduled_votes_multiple(db_session: Session, scheduler, mock_tvs_client):
    """Test starting multiple votes in one task run"""
    # Create 3 votes that should start
    votes = []
    for i in range(3):
        vote_data = generate_simple_vote_data(days_from_now=-1, duration_hours=24)
        vote = await create_simple_vote(db_session, **vote_data)
        votes.append(vote)

    # Mock TVS responses
    mock_tvs_client.start_vote.side_effect = [
        {'vote_uuid': str(uuid4()), 'quality': 'Healthy'},
        {'vote_uuid': str(uuid4()), 'quality': 'Acceptable'},
        {'vote_uuid': str(uuid4()), 'quality': 'Healthy'},
    ]

    # Run the task
    await scheduler.task_start_scheduled_votes()

    # Verify all 3 votes were started
    assert mock_tvs_client.start_vote.call_count == 3

    # Verify all votes updated in database
    for vote in votes:
        db_session.refresh(vote)
        assert vote.tvs_sync_status == 'started'
        assert vote.tvs_vote_uuid is not None
        assert vote.lifecycle.status == VoteStatus.OPEN


@pytest.mark.asyncio
async def test_task_start_scheduled_votes_tvs_error(db_session: Session, scheduler, mock_tvs_client):
    """Test handling TVS error when starting vote"""
    vote_data = generate_simple_vote_data(days_from_now=-1, duration_hours=24)
    vote = await create_simple_vote(db_session, **vote_data)

    # Mock TVS to raise an error
    mock_tvs_client.start_vote.side_effect = Exception("TVS connection failed")

    # Run the task (should not raise exception)
    await scheduler.task_start_scheduled_votes()

    # Verify vote remains in pending state (will retry on next cycle)
    db_session.refresh(vote)
    assert vote.tvs_sync_status == 'pending'
    assert vote.lifecycle.status == VoteStatus.SCHEDULED
    assert vote.tvs_vote_uuid is None


@pytest.mark.asyncio
async def test_task_start_scheduled_votes_ignores_future_votes(db_session: Session, scheduler, mock_tvs_client):
    """Test that future votes are not started"""
    # Create vote scheduled for the future
    vote_data = generate_simple_vote_data(days_from_now=5, duration_hours=24)
    vote = await create_simple_vote(db_session, **vote_data)

    # Run the task
    await scheduler.task_start_scheduled_votes()

    # TVS should not be called
    assert not mock_tvs_client.start_vote.called

    # Vote should remain pending
    db_session.refresh(vote)
    assert vote.tvs_sync_status == 'pending'
    assert vote.tvs_vote_uuid is None


@pytest.mark.asyncio
async def test_task_start_scheduled_votes_no_pending_votes(db_session: Session, scheduler, mock_tvs_client):
    """Test task when no votes need starting"""
    # Don't create any pending votes

    # Run the task
    await scheduler.task_start_scheduled_votes()

    # TVS should not be called
    assert not mock_tvs_client.start_vote.called


# ============================================================================
# Task 2: Fetch Vote URLs Tests
# ============================================================================

@pytest.mark.asyncio
async def test_task_fetch_vote_urls_success(db_session: Session, scheduler, mock_tvs_client):
    """Test successfully fetching vote URLs from TVS"""
    # Create vote and mark as started
    vote_data = generate_simple_vote_data(days_from_now=-1, duration_hours=24)
    vote = await create_simple_vote(db_session, **vote_data)
    tvs_uuid = uuid4()
    await update_vote_tvs_started(db_session, vote.id, tvs_uuid)

    db_session.refresh(vote)
    assert vote.tvs_sync_status == 'started'
    assert vote.vote_urls is None

    # Mock TVS response with URLs
    mock_vote_urls = {
        "node1": "http://node1.example.com/vote/abc",
        "node2": "http://node2.example.com/vote/abc",
        "node3": "http://node3.example.com/vote/abc"
    }
    mock_tvs_client.get_vote_info.return_value = {
        'vote_uuid': str(tvs_uuid),
        'status': 'active',
        'vote_urls': mock_vote_urls
    }

    # Run the task
    await scheduler.task_fetch_vote_urls()

    # Verify TVS client was called
    mock_tvs_client.get_vote_info.assert_called_once_with(tvs_uuid)

    # Verify database was updated
    db_session.refresh(vote)
    assert vote.vote_urls == mock_vote_urls
    assert vote.tvs_sync_status == 'urls_received'


@pytest.mark.asyncio
async def test_task_fetch_vote_urls_not_ready_yet(db_session: Session, scheduler, mock_tvs_client):
    """Test handling when URLs are not ready yet"""
    vote_data = generate_simple_vote_data()
    vote = await create_simple_vote(db_session, **vote_data)
    tvs_uuid = uuid4()
    await update_vote_tvs_started(db_session, vote.id, tvs_uuid)

    # Mock TVS response without vote_urls (not ready yet)
    mock_tvs_client.get_vote_info.return_value = {
        'vote_uuid': str(tvs_uuid),
        'status': 'active',
        # No vote_urls field
    }

    # Run the task
    await scheduler.task_fetch_vote_urls()

    # Verify vote remains in 'started' state
    db_session.refresh(vote)
    assert vote.tvs_sync_status == 'started'
    assert vote.vote_urls is None


@pytest.mark.asyncio
async def test_task_fetch_vote_urls_tvs_returns_none(db_session: Session, scheduler, mock_tvs_client):
    """Test handling when TVS returns None (vote not found)"""
    vote_data = generate_simple_vote_data()
    vote = await create_simple_vote(db_session, **vote_data)
    tvs_uuid = uuid4()
    await update_vote_tvs_started(db_session, vote.id, tvs_uuid)

    # Mock TVS to return None (vote not found)
    mock_tvs_client.get_vote_info.return_value = None

    # Run the task
    await scheduler.task_fetch_vote_urls()

    # Verify vote remains unchanged
    db_session.refresh(vote)
    assert vote.tvs_sync_status == 'started'
    assert vote.vote_urls is None


@pytest.mark.asyncio
async def test_task_fetch_vote_urls_missing_tvs_uuid(db_session: Session, scheduler, mock_tvs_client):
    """Test handling vote with no tvs_vote_uuid"""
    vote_data = generate_simple_vote_data()
    vote = await create_simple_vote(db_session, **vote_data)

    # Manually set to 'started' without tvs_vote_uuid
    vote.tvs_sync_status = 'started'
    db_session.commit()

    # Run the task
    await scheduler.task_fetch_vote_urls()

    # TVS should not be called (no UUID to query)
    assert not mock_tvs_client.get_vote_info.called


@pytest.mark.asyncio
async def test_task_fetch_vote_urls_tvs_error(db_session: Session, scheduler, mock_tvs_client):
    """Test handling TVS error when fetching URLs"""
    vote_data = generate_simple_vote_data()
    vote = await create_simple_vote(db_session, **vote_data)
    tvs_uuid = uuid4()
    await update_vote_tvs_started(db_session, vote.id, tvs_uuid)

    # Mock TVS to raise error
    mock_tvs_client.get_vote_info.side_effect = Exception("Network error")

    # Run the task (should not raise)
    await scheduler.task_fetch_vote_urls()

    # Vote should remain in 'started' state
    db_session.refresh(vote)
    assert vote.tvs_sync_status == 'started'


@pytest.mark.asyncio
async def test_task_fetch_vote_urls_multiple_votes(db_session: Session, scheduler, mock_tvs_client):
    """Test fetching URLs for multiple votes"""
    # Create 2 votes awaiting URLs
    votes = []
    for i in range(2):
        vote_data = generate_simple_vote_data()
        vote = await create_simple_vote(db_session, **vote_data)
        await update_vote_tvs_started(db_session, vote.id, uuid4())
        votes.append(vote)

    # Mock TVS responses
    mock_tvs_client.get_vote_info.side_effect = [
        {'vote_urls': {"node1": "http://node1.example.com/vote/1"}},
        {'vote_urls': {"node1": "http://node1.example.com/vote/2"}},
    ]

    # Run the task
    await scheduler.task_fetch_vote_urls()

    # Verify both votes updated
    assert mock_tvs_client.get_vote_info.call_count == 2
    for vote in votes:
        db_session.refresh(vote)
        assert vote.tvs_sync_status == 'urls_received'
        assert vote.vote_urls is not None


# ============================================================================
# Task 3: Fetch Results Tests
# ============================================================================

@pytest.mark.asyncio
async def test_task_fetch_results_success(db_session: Session, scheduler, mock_tvs_client):
    """Test successfully fetching results from TVS"""
    # Create vote that ended and has URLs
    vote_data = generate_simple_vote_data(days_from_now=-2, duration_hours=1)
    vote = await create_simple_vote(db_session, **vote_data)
    tvs_uuid = uuid4()
    await update_vote_tvs_started(db_session, vote.id, tvs_uuid)
    await update_vote_urls(db_session, vote.id, {"node1": "http://node1.example.com/vote/abc"})

    db_session.refresh(vote)
    assert vote.tvs_sync_status == 'urls_received'

    # Mock TVS results response
    mock_results = {
        'status': 'Completed',
        'results': {
            'total_voters': 5,
            'options': {
                'Option A': 3,
                'Option B': 2
            }
        }
    }
    mock_tvs_client.get_vote_results.return_value = mock_results

    # Run the task
    await scheduler.task_fetch_results()

    # Verify TVS client was called
    mock_tvs_client.get_vote_results.assert_called_once_with(tvs_uuid)

    # Verify database was updated
    db_session.refresh(vote)
    assert vote.tvs_sync_status == 'results_fetched'
    assert vote.lifecycle.status == VoteStatus.CLOSED
    assert vote.lifecycle.actual_end is not None
    assert 'aggregated' in vote.vote_results
    assert vote.vote_results['aggregated']['total_voters'] == 5


@pytest.mark.asyncio
async def test_task_fetch_results_not_completed_yet(db_session: Session, scheduler, mock_tvs_client):
    """Test handling when vote not completed on TVS yet"""
    vote_data = generate_simple_vote_data(days_from_now=-2, duration_hours=1)
    vote = await create_simple_vote(db_session, **vote_data)
    tvs_uuid = uuid4()
    await update_vote_tvs_started(db_session, vote.id, tvs_uuid)
    await update_vote_urls(db_session, vote.id, {"node1": "http://example.com"})

    # Mock TVS to return results but status not completed
    mock_tvs_client.get_vote_results.return_value = {
        'status': 'InProgress',  # Not completed
        'results': None
    }

    # Run the task
    await scheduler.task_fetch_results()

    # Verify retry count incremented
    db_session.refresh(vote)
    assert vote.tvs_sync_status == 'urls_received'  # Still waiting
    assert vote.sync_retry_count == 1


@pytest.mark.asyncio
async def test_task_fetch_results_not_available_yet(db_session: Session, scheduler, mock_tvs_client):
    """Test handling when results not available yet (returns None)"""
    vote_data = generate_simple_vote_data(days_from_now=-2, duration_hours=1)
    vote = await create_simple_vote(db_session, **vote_data)
    tvs_uuid = uuid4()
    await update_vote_tvs_started(db_session, vote.id, tvs_uuid)
    await update_vote_urls(db_session, vote.id, {"node1": "http://example.com"})

    # Mock TVS to return None (not available)
    mock_tvs_client.get_vote_results.return_value = None

    # Run the task
    await scheduler.task_fetch_results()

    # Verify retry count incremented
    db_session.refresh(vote)
    assert vote.sync_retry_count == 1
    assert vote.tvs_sync_status == 'urls_received'


@pytest.mark.asyncio
async def test_task_fetch_results_max_retries_exceeded(db_session: Session, scheduler, mock_tvs_client):
    """Test marking vote as failed after max retries"""
    vote_data = generate_simple_vote_data(days_from_now=-2, duration_hours=1)
    vote = await create_simple_vote(db_session, **vote_data)
    tvs_uuid = uuid4()
    await update_vote_tvs_started(db_session, vote.id, tvs_uuid)
    await update_vote_urls(db_session, vote.id, {"node1": "http://example.com"})

    # Set retry count to max - 1
    vote.sync_retry_count = scheduler.config.max_retries - 1
    db_session.commit()

    # Mock TVS to return None
    mock_tvs_client.get_vote_results.return_value = None

    # Run the task
    await scheduler.task_fetch_results()

    # Verify vote marked as failed
    db_session.refresh(vote)
    assert vote.tvs_sync_status == 'failed'
    assert vote.sync_retry_count == scheduler.config.max_retries


@pytest.mark.asyncio
async def test_task_fetch_results_tvs_error_with_retry(db_session: Session, scheduler, mock_tvs_client):
    """Test handling TVS error with retry logic"""
    vote_data = generate_simple_vote_data(days_from_now=-2, duration_hours=1)
    vote = await create_simple_vote(db_session, **vote_data)
    tvs_uuid = uuid4()
    await update_vote_tvs_started(db_session, vote.id, tvs_uuid)
    await update_vote_urls(db_session, vote.id, {"node1": "http://example.com"})

    # Mock TVS to raise error
    mock_tvs_client.get_vote_results.side_effect = Exception("Network error")

    # Run the task
    await scheduler.task_fetch_results()

    # Verify retry count incremented
    db_session.refresh(vote)
    assert vote.sync_retry_count == 1
    assert vote.tvs_sync_status == 'urls_received'


@pytest.mark.asyncio
async def test_task_fetch_results_tvs_error_max_retries(db_session: Session, scheduler, mock_tvs_client):
    """Test marking as failed after max retries on error"""
    vote_data = generate_simple_vote_data(days_from_now=-2, duration_hours=1)
    vote = await create_simple_vote(db_session, **vote_data)
    tvs_uuid = uuid4()
    await update_vote_tvs_started(db_session, vote.id, tvs_uuid)
    await update_vote_urls(db_session, vote.id, {"node1": "http://example.com"})

    # Set to one before max retries
    vote.sync_retry_count = scheduler.config.max_retries - 1
    db_session.commit()

    # Mock TVS to raise error
    mock_tvs_client.get_vote_results.side_effect = Exception("Network error")

    # Run the task
    await scheduler.task_fetch_results()

    # Verify marked as failed
    db_session.refresh(vote)
    assert vote.tvs_sync_status == 'failed'


@pytest.mark.asyncio
async def test_task_fetch_results_missing_tvs_uuid(db_session: Session, scheduler, mock_tvs_client):
    """Test handling vote with no tvs_vote_uuid"""
    vote_data = generate_simple_vote_data(days_from_now=-2, duration_hours=1)
    vote = await create_simple_vote(db_session, **vote_data)

    # Manually set to urls_received without tvs_vote_uuid
    vote.tvs_sync_status = 'urls_received'
    vote.vote_urls = {"node1": "http://example.com"}
    db_session.commit()

    # Run the task
    await scheduler.task_fetch_results()

    # Vote should be marked as failed immediately
    db_session.refresh(vote)
    assert vote.tvs_sync_status == 'failed'


@pytest.mark.asyncio
async def test_task_fetch_results_ignores_future_votes(db_session: Session, scheduler, mock_tvs_client):
    """Test that votes not yet ended are not processed"""
    # Create vote that ends in the future
    vote_data = generate_simple_vote_data(days_from_now=-1, duration_hours=48)
    vote = await create_simple_vote(db_session, **vote_data)
    tvs_uuid = uuid4()
    await update_vote_tvs_started(db_session, vote.id, tvs_uuid)
    await update_vote_urls(db_session, vote.id, {"node1": "http://example.com"})

    # Run the task
    await scheduler.task_fetch_results()

    # TVS should not be called
    assert not mock_tvs_client.get_vote_results.called

    # Vote should remain in urls_received state
    db_session.refresh(vote)
    assert vote.tvs_sync_status == 'urls_received'


# ============================================================================
# Integration Tests - Complete Workflows
# ============================================================================

@pytest.mark.asyncio
async def test_complete_vote_lifecycle_through_scheduler(db_session: Session, scheduler, mock_tvs_client):
    """Test complete vote lifecycle through all scheduler tasks"""
    # Create a vote that should start immediately and end soon
    vote_data = generate_simple_vote_data(days_from_now=-1, duration_hours=1)
    vote = await create_simple_vote(db_session, **vote_data)

    # Stage 1: Start the vote
    tvs_uuid = uuid4()
    mock_tvs_client.start_vote.return_value = {
        'vote_uuid': str(tvs_uuid),
        'quality': 'Healthy'
    }

    await scheduler.task_start_scheduled_votes()

    db_session.refresh(vote)
    assert vote.tvs_sync_status == 'started'
    assert vote.tvs_vote_uuid == tvs_uuid
    assert vote.lifecycle.status == VoteStatus.OPEN

    # Stage 2: Fetch URLs
    vote_urls = {"node1": "http://node1.example.com/vote/abc"}
    mock_tvs_client.get_vote_info.return_value = {
        'vote_uuid': str(tvs_uuid),
        'vote_urls': vote_urls
    }

    await scheduler.task_fetch_vote_urls()

    db_session.refresh(vote)
    assert vote.tvs_sync_status == 'urls_received'
    assert vote.vote_urls == vote_urls

    # Stage 3: Fetch results
    mock_results = {
        'status': 'Completed',
        'results': {
            'total_voters': 10,
            'options': {'Option A': 6, 'Option B': 4}
        }
    }
    mock_tvs_client.get_vote_results.return_value = mock_results

    await scheduler.task_fetch_results()

    db_session.refresh(vote)
    assert vote.tvs_sync_status == 'results_fetched'
    assert vote.lifecycle.status == VoteStatus.CLOSED
    assert vote.vote_results['aggregated']['total_voters'] == 10


@pytest.mark.asyncio
async def test_run_cycle_executes_all_tasks(db_session: Session, scheduler, mock_tvs_client):
    """Test that run_cycle executes all three tasks"""
    # Create votes for each stage
    # Vote 1: Needs to start
    vote1_data = generate_simple_vote_data(days_from_now=-1, duration_hours=48)
    vote1 = await create_simple_vote(db_session, **vote1_data)

    # Vote 2: Needs URLs
    vote2_data = generate_simple_vote_data(days_from_now=-1, duration_hours=24)
    vote2 = await create_simple_vote(db_session, **vote2_data)
    await update_vote_tvs_started(db_session, vote2.id, uuid4())

    # Vote 3: Needs results
    vote3_data = generate_simple_vote_data(days_from_now=-2, duration_hours=1)
    vote3 = await create_simple_vote(db_session, **vote3_data)
    await update_vote_tvs_started(db_session, vote3.id, uuid4())
    await update_vote_urls(db_session, vote3.id, {"node1": "http://example.com"})

    # Mock all TVS responses
    mock_tvs_client.start_vote.return_value = {
        'vote_uuid': str(uuid4()),
        'quality': 'Healthy'
    }
    mock_tvs_client.get_vote_info.return_value = {
        'vote_urls': {"node1": "http://example.com"}
    }
    mock_tvs_client.get_vote_results.return_value = {
        'status': 'Completed',
        'results': {'total_voters': 5, 'options': {}}
    }

    # Run one complete cycle
    await scheduler.run_cycle()

    # Verify all tasks executed
    assert mock_tvs_client.start_vote.called
    assert mock_tvs_client.get_vote_info.called
    assert mock_tvs_client.get_vote_results.called


@pytest.mark.asyncio
async def test_scheduler_handles_all_vote_types(db_session: Session, scheduler, mock_tvs_client):
    """Test scheduler works with all 4 vote types"""
    vote_types = ["single_choice", "multiple_choice", "ranked_order", "point_distribution"]

    votes = []
    for vote_type in vote_types:
        vote_data = generate_simple_vote_data(vote_type, days_from_now=-1, duration_hours=24)
        vote = await create_simple_vote(db_session, **vote_data)
        votes.append(vote)

    # Mock TVS responses
    mock_tvs_client.start_vote.side_effect = [
        {'vote_uuid': str(uuid4()), 'quality': 'Healthy'}
        for _ in vote_types
    ]

    # Start all votes
    await scheduler.task_start_scheduled_votes()

    # Verify all vote types started successfully
    assert mock_tvs_client.start_vote.call_count == 4
    for vote in votes:
        db_session.refresh(vote)
        assert vote.tvs_sync_status == 'started'
        assert vote.tvs_vote_uuid is not None


@pytest.mark.asyncio
async def test_scheduler_retry_eventually_succeeds(db_session: Session, scheduler, mock_tvs_client):
    """Test that retries eventually succeed when TVS becomes available"""
    vote_data = generate_simple_vote_data(days_from_now=-2, duration_hours=1)
    vote = await create_simple_vote(db_session, **vote_data)
    tvs_uuid = uuid4()
    await update_vote_tvs_started(db_session, vote.id, tvs_uuid)
    await update_vote_urls(db_session, vote.id, {"node1": "http://example.com"})

    # First attempt: results not available
    mock_tvs_client.get_vote_results.return_value = None
    await scheduler.task_fetch_results()

    db_session.refresh(vote)
    assert vote.sync_retry_count == 1
    assert vote.tvs_sync_status == 'urls_received'

    # Second attempt: now available!
    mock_tvs_client.get_vote_results.return_value = {
        'status': 'Completed',
        'results': {'total_voters': 3, 'options': {}}
    }
    await scheduler.task_fetch_results()

    db_session.refresh(vote)
    assert vote.tvs_sync_status == 'results_fetched'
    assert vote.lifecycle.status == VoteStatus.CLOSED


# ============================================================================
# Edge Cases and Error Handling
# ============================================================================

@pytest.mark.asyncio
async def test_scheduler_continues_after_partial_failure(db_session: Session, scheduler, mock_tvs_client):
    """Test that scheduler continues processing other votes after one fails"""
    # Create 3 votes to start
    votes = []
    for i in range(3):
        vote_data = generate_simple_vote_data(days_from_now=-1, duration_hours=24)
        vote = await create_simple_vote(db_session, **vote_data)
        votes.append(vote)

    # Mock TVS: first fails, others succeed
    mock_tvs_client.start_vote.side_effect = [
        Exception("Failed for first vote"),
        {'vote_uuid': str(uuid4()), 'quality': 'Healthy'},
        {'vote_uuid': str(uuid4()), 'quality': 'Healthy'},
    ]

    # Run task
    await scheduler.task_start_scheduled_votes()

    # Verify: one vote failed (pending), two succeeded (started)
    # We can't guarantee order, so count statuses
    pending_count = 0
    started_count = 0
    for vote in votes:
        db_session.refresh(vote)
        if vote.tvs_sync_status == 'pending':
            pending_count += 1
        elif vote.tvs_sync_status == 'started':
            started_count += 1

    assert pending_count == 1  # One failed, still pending
    assert started_count == 2  # Two succeeded


@pytest.mark.asyncio
async def test_scheduler_config_values(scheduler_config):
    """Test scheduler configuration loads correctly"""
    assert scheduler_config.sync_interval > 0
    assert scheduler_config.max_retries > 0


@pytest.mark.asyncio
async def test_empty_database_runs_without_error(db_session: Session, scheduler, mock_tvs_client):
    """Test scheduler handles empty database gracefully"""
    # Run all tasks with no votes in database
    await scheduler.task_start_scheduled_votes()
    await scheduler.task_fetch_vote_urls()
    await scheduler.task_fetch_results()

    # No errors should occur, no TVS calls made
    assert not mock_tvs_client.start_vote.called
    assert not mock_tvs_client.get_vote_info.called
    assert not mock_tvs_client.get_vote_results.called
