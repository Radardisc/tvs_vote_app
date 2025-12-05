"""
Comprehensive CRUD tests for database operations.
Tests all create, read, update, and delete operations with mock data.
"""

import pytest
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from sqlalchemy.orm import Session

from db.models import Vote, VoteLifecycle, VoteStatus
from db.queries import (
    # Create operations
    create_vote_with_lifecycle,
    create_simple_vote,

    # Read operations
    get_vote_by_id,
    get_lifecycle_by_id,
    get_vote_by_uuid,
    get_votes_by_time_status,
    get_votes_for_departments_with_status,
    get_votes_by_creator,
    get_votes_scheduled_for_month,

    # TVS Sync read operations
    get_votes_pending_start,
    get_votes_awaiting_urls,
    get_votes_awaiting_results,

    # Update operations
    update_vote_results,
    submit_vote,
    finalize_vote_results,
    update_vote_tvs_started,
    update_vote_urls,
    update_vote_tvs_results,
    increment_vote_retry_count,
    mark_vote_sync_failed,

    # Delete/Cancel operations
    cancel_vote,
    preempt_vote,
    delete_vote,
)


# ============================================================================
# Mock Data Generators
# ============================================================================

def generate_single_choice_options():
    """Generate mock single_choice vote options"""
    return {
        "options": ["Option A", "Option B", "Option C", "Option D"]
    }


def generate_multiple_choice_options():
    """Generate mock multiple_choice vote options"""
    return {
        "options": ["Feature 1", "Feature 2", "Feature 3", "Feature 4", "Feature 5"],
        "maxSelections": 3
    }


def generate_ranked_order_options():
    """Generate mock ranked_order vote options"""
    return {
        "options": ["Candidate 1", "Candidate 2", "Candidate 3"],
        "mustRankAll": True
    }


def generate_point_distribution_options():
    """Generate mock point_distribution vote options"""
    return {
        "options": ["Project A", "Project B", "Project C", "Project D"],
        "totalPoints": 100,
        "maxPointsPerOption": 50
    }


def generate_vote_submission(vote_type: str):
    """Generate mock vote submission data based on vote type"""
    if vote_type == "single_choice":
        return {"selection": "Option A"}
    elif vote_type == "multiple_choice":
        return {"selections": ["Feature 1", "Feature 3"]}
    elif vote_type == "ranked_order":
        return {"rankings": ["Candidate 2", "Candidate 1", "Candidate 3"]}
    elif vote_type == "point_distribution":
        return {"allocations": {"Project A": 40, "Project B": 30, "Project C": 20, "Project D": 10}}
    else:
        raise ValueError(f"Unknown vote type: {vote_type}")


def generate_basic_vote_data(vote_type="single_choice", days_from_now=0, duration_hours=24):
    """Generate basic vote data with configurable timing"""
    start_time = datetime.now(timezone.utc) + timedelta(days=days_from_now)
    end_time = start_time + timedelta(hours=duration_hours)

    options_map = {
        "single_choice": generate_single_choice_options(),
        "multiple_choice": generate_multiple_choice_options(),
        "ranked_order": generate_ranked_order_options(),
        "point_distribution": generate_point_distribution_options(),
    }

    return {
        "department_path": f"/engineering/team-{uuid4().hex[:6]}",
        "scheduled_start": start_time,
        "scheduled_end": end_time,
        "created_by": f"user_{uuid4().hex[:8]}",
        "source": "test",
        "title": f"Test Vote: {vote_type.replace('_', ' ').title()}",
        "schema_version": "1.0.0",
        "vote_type": vote_type,
        "vote_version_id": "1.0",
        "vote_options": options_map[vote_type],
        "external_id": uuid4(),
    }


def generate_simple_vote_data(vote_type="single_choice", days_from_now=0, duration_hours=24):
    """Generate data for create_simple_vote (simplified API)"""
    start_time = datetime.now(timezone.utc) + timedelta(days=days_from_now)
    end_time = start_time + timedelta(hours=duration_hours)

    options_map = {
        "single_choice": generate_single_choice_options(),
        "multiple_choice": generate_multiple_choice_options(),
        "ranked_order": generate_ranked_order_options(),
        "point_distribution": generate_point_distribution_options(),
    }

    return {
        "title": f"Test Vote: {vote_type.replace('_', ' ').title()}",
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
def sample_vote_options():
    """Provides various vote options for testing"""
    return {
        "single_choice": generate_single_choice_options(),
        "multiple_choice": generate_multiple_choice_options(),
        "ranked_order": generate_ranked_order_options(),
        "point_distribution": generate_point_distribution_options(),
    }


# ============================================================================
# CREATE Tests
# ============================================================================

@pytest.mark.asyncio
async def test_create_vote_with_lifecycle_single_choice(db_session: Session):
    """Test creating a single_choice vote with lifecycle"""
    vote_data = generate_basic_vote_data("single_choice")

    lifecycle = await create_vote_with_lifecycle(db_session, **vote_data)

    assert lifecycle is not None
    assert lifecycle.id is not None
    assert lifecycle.status == VoteStatus.SCHEDULED
    assert lifecycle.created_by == vote_data["created_by"]

    # Check vote relationship
    assert lifecycle.vote is not None
    assert lifecycle.vote.department_path == vote_data["department_path"]
    assert lifecycle.vote.vote_type == "single_choice"
    assert lifecycle.vote.vote_options == vote_data["vote_options"]
    assert lifecycle.vote.external_id == vote_data["external_id"]


@pytest.mark.asyncio
async def test_create_all_vote_types(db_session: Session):
    """Test creating all 4 vote types"""
    vote_types = ["single_choice", "multiple_choice", "ranked_order", "point_distribution"]

    created_votes = []
    for vote_type in vote_types:
        vote_data = generate_basic_vote_data(vote_type)
        lifecycle = await create_vote_with_lifecycle(db_session, **vote_data)
        created_votes.append(lifecycle)

    assert len(created_votes) == 4
    assert all(v.vote is not None for v in created_votes)
    assert [v.vote.vote_type for v in created_votes] == vote_types


@pytest.mark.asyncio
async def test_create_simple_vote(db_session: Session):
    """Test creating vote using simplified API"""
    vote_data = generate_simple_vote_data("multiple_choice")

    vote = await create_simple_vote(db_session, **vote_data)

    assert vote is not None
    assert vote.id is not None
    assert vote.title == vote_data["title"]
    assert vote.vote_type == "multiple_choice"
    assert vote.lifecycle is not None
    assert vote.lifecycle.status == VoteStatus.SCHEDULED


@pytest.mark.asyncio
async def test_create_vote_with_metadata(db_session: Session):
    """Test creating vote with metadata field"""
    vote_data = generate_basic_vote_data("single_choice")
    vote_data["vote_metadata"] = {
        "description": "Test vote description",
        "tags": ["important", "urgent"],
        "custom_field": "custom_value"
    }

    lifecycle = await create_vote_with_lifecycle(db_session, **vote_data)

    assert lifecycle.vote.vote_metadata is not None
    assert lifecycle.vote.vote_metadata["description"] == "Test vote description"
    assert "important" in lifecycle.vote.vote_metadata["tags"]


# ============================================================================
# READ Tests - Basic Queries
# ============================================================================

@pytest.mark.asyncio
async def test_get_vote_by_id(db_session: Session):
    """Test retrieving vote by its ID"""
    vote_data = generate_basic_vote_data()
    lifecycle = await create_vote_with_lifecycle(db_session, **vote_data)
    vote_id = lifecycle.vote.id

    retrieved_vote = await get_vote_by_id(db_session, vote_id)

    assert retrieved_vote is not None
    assert retrieved_vote.id == vote_id
    assert retrieved_vote.vote_type == vote_data["vote_type"]


@pytest.mark.asyncio
async def test_get_vote_by_uuid(db_session: Session):
    """Test retrieving vote by UUID (same as get_vote_by_id)"""
    vote_data = generate_simple_vote_data()
    vote = await create_simple_vote(db_session, **vote_data)

    retrieved_vote = await get_vote_by_uuid(db_session, vote.id)

    assert retrieved_vote is not None
    assert retrieved_vote.id == vote.id
    assert retrieved_vote.title == vote_data["title"]


@pytest.mark.asyncio
async def test_get_lifecycle_by_id(db_session: Session):
    """Test retrieving lifecycle by its ID"""
    vote_data = generate_basic_vote_data()
    lifecycle = await create_vote_with_lifecycle(db_session, **vote_data)
    lifecycle_id = lifecycle.id

    retrieved_lifecycle = await get_lifecycle_by_id(db_session, lifecycle_id)

    assert retrieved_lifecycle is not None
    assert retrieved_lifecycle.id == lifecycle_id
    assert retrieved_lifecycle.vote.department_path == vote_data["department_path"]


@pytest.mark.asyncio
async def test_get_nonexistent_vote(db_session: Session):
    """Test querying for non-existent vote returns None"""
    fake_uuid = uuid4()

    result = await get_vote_by_id(db_session, fake_uuid)

    assert result is None


# ============================================================================
# READ Tests - Time-Based Status Queries
# ============================================================================

@pytest.mark.asyncio
async def test_get_active_votes(db_session: Session):
    """Test querying votes that are currently active"""
    # Create past, active, and future votes
    past_vote = generate_simple_vote_data(days_from_now=-2, duration_hours=1)
    active_vote = generate_simple_vote_data(days_from_now=-1, duration_hours=48)  # Started yesterday, ends tomorrow
    future_vote = generate_simple_vote_data(days_from_now=1, duration_hours=24)

    await create_simple_vote(db_session, **past_vote)
    await create_simple_vote(db_session, **active_vote)
    await create_simple_vote(db_session, **future_vote)

    results = await get_votes_by_time_status(db_session, "active")

    assert len(results) == 1
    assert results[0].title == active_vote["title"]


@pytest.mark.asyncio
async def test_get_future_votes(db_session: Session):
    """Test querying votes scheduled for the future"""
    # Create votes at different times
    past_vote = generate_simple_vote_data(days_from_now=-2, duration_hours=1)
    future_vote1 = generate_simple_vote_data(days_from_now=1, duration_hours=24)
    future_vote2 = generate_simple_vote_data(days_from_now=5, duration_hours=24)

    await create_simple_vote(db_session, **past_vote)
    await create_simple_vote(db_session, **future_vote1)
    await create_simple_vote(db_session, **future_vote2)

    results = await get_votes_by_time_status(db_session, "future")

    assert len(results) == 2


@pytest.mark.asyncio
async def test_get_past_votes(db_session: Session):
    """Test querying votes that have ended"""
    # Create past votes
    past_vote1 = generate_simple_vote_data(days_from_now=-5, duration_hours=1)
    past_vote2 = generate_simple_vote_data(days_from_now=-2, duration_hours=1)
    future_vote = generate_simple_vote_data(days_from_now=1, duration_hours=24)

    await create_simple_vote(db_session, **past_vote1)
    await create_simple_vote(db_session, **past_vote2)
    await create_simple_vote(db_session, **future_vote)

    results = await get_votes_by_time_status(db_session, "past")

    assert len(results) == 2


# ============================================================================
# READ Tests - Department and Creator Queries
# ============================================================================

@pytest.mark.asyncio
async def test_get_votes_by_department(db_session: Session):
    """Test querying votes by department paths"""
    dept1 = "/engineering/backend"
    dept2 = "/engineering/frontend"
    dept3 = "/marketing"

    # Create votes in different departments
    for dept in [dept1, dept1, dept2, dept3]:
        vote_data = generate_basic_vote_data()
        vote_data["department_path"] = dept
        await create_vote_with_lifecycle(db_session, **vote_data)

    results = await get_votes_for_departments_with_status(
        db_session,
        department_paths=[dept1, dept2],
        statuses=[VoteStatus.SCHEDULED]
    )

    assert len(results) == 3
    assert all(r.vote.department_path in [dept1, dept2] for r in results)


@pytest.mark.asyncio
async def test_get_votes_by_creator(db_session: Session):
    """Test querying votes by creator"""
    creator1 = "alice@example.com"
    creator2 = "bob@example.com"

    # Create votes by different creators
    for creator in [creator1, creator1, creator1, creator2]:
        vote_data = generate_basic_vote_data()
        vote_data["created_by"] = creator
        await create_vote_with_lifecycle(db_session, **vote_data)

    results = await get_votes_by_creator(db_session, creator1)

    assert len(results) == 3
    assert all(r.created_by == creator1 for r in results)


@pytest.mark.asyncio
async def test_get_votes_scheduled_for_month(db_session: Session):
    """Test querying votes scheduled in a specific month"""
    # Create votes in current month and next month
    current_month_vote1 = generate_basic_vote_data(days_from_now=0)
    current_month_vote2 = generate_basic_vote_data(days_from_now=5)
    next_month_vote = generate_basic_vote_data(days_from_now=35)

    await create_vote_with_lifecycle(db_session, **current_month_vote1)
    await create_vote_with_lifecycle(db_session, **current_month_vote2)
    await create_vote_with_lifecycle(db_session, **next_month_vote)

    now = datetime.now(timezone.utc)
    results = await get_votes_scheduled_for_month(db_session, now.year, now.month)

    # Should get at least 2 votes (could be more from other tests)
    assert len(results) >= 2
    assert all(r.scheduled_start.month == now.month for r in results)


# ============================================================================
# READ Tests - TVS Synchronization Queries
# ============================================================================

@pytest.mark.asyncio
async def test_get_votes_pending_start(db_session: Session):
    """Test querying votes that need to be started on TVS"""
    # Create vote that should start now
    vote_data = generate_basic_vote_data(days_from_now=-1, duration_hours=48)  # Started yesterday
    lifecycle = await create_vote_with_lifecycle(db_session, **vote_data)

    # Verify it has pending status
    assert lifecycle.vote.tvs_sync_status == 'pending'

    results = await get_votes_pending_start(db_session)

    assert len(results) >= 1
    assert any(v.id == lifecycle.vote.id for v in results)


@pytest.mark.asyncio
async def test_get_votes_awaiting_urls(db_session: Session):
    """Test querying votes waiting for URLs from TVS"""
    vote_data = generate_basic_vote_data()
    lifecycle = await create_vote_with_lifecycle(db_session, **vote_data)

    # Update vote to 'started' status (no URLs yet)
    vote = lifecycle.vote
    vote.tvs_sync_status = 'started'
    vote.tvs_vote_uuid = uuid4()
    db_session.commit()

    results = await get_votes_awaiting_urls(db_session)

    assert len(results) >= 1
    assert any(v.id == vote.id for v in results)


@pytest.mark.asyncio
async def test_get_votes_awaiting_results(db_session: Session):
    """Test querying votes waiting for results from TVS"""
    # Create vote that ended in the past
    vote_data = generate_basic_vote_data(days_from_now=-2, duration_hours=1)
    lifecycle = await create_vote_with_lifecycle(db_session, **vote_data)

    # Update vote to 'urls_received' status
    vote = lifecycle.vote
    vote.tvs_sync_status = 'urls_received'
    vote.tvs_vote_uuid = uuid4()
    vote.vote_urls = {"node1": "http://node1.example.com/vote/123"}
    db_session.commit()

    results = await get_votes_awaiting_results(db_session)

    assert len(results) >= 1
    assert any(v.id == vote.id for v in results)


# ============================================================================
# UPDATE Tests - Vote Results
# ============================================================================

@pytest.mark.asyncio
async def test_update_vote_results(db_session: Session):
    """Test updating vote results"""
    vote_data = generate_basic_vote_data()
    lifecycle = await create_vote_with_lifecycle(db_session, **vote_data)
    vote_id = lifecycle.vote.id

    results_data = {
        "submissions": {
            "user1": {"selection": "Option A"},
            "user2": {"selection": "Option B"}
        }
    }

    updated_vote = await update_vote_results(db_session, vote_id, results_data)

    assert updated_vote is not None
    assert updated_vote.vote_results == results_data
    assert "user1" in updated_vote.vote_results["submissions"]


@pytest.mark.asyncio
async def test_submit_vote(db_session: Session):
    """Test submitting a vote"""
    vote_data = generate_simple_vote_data("single_choice")
    vote = await create_simple_vote(db_session, **vote_data)

    user_id = "user123"
    submission_data = {"selection": "Option A"}

    success, error = await submit_vote(db_session, vote.id, user_id, submission_data)

    assert success is True
    assert error is None

    # Verify vote was recorded
    updated_vote = await get_vote_by_uuid(db_session, vote.id)
    assert updated_vote.vote_results is not None
    assert "submissions" in updated_vote.vote_results
    assert user_id in updated_vote.vote_results["submissions"]


@pytest.mark.asyncio
async def test_submit_vote_duplicate_prevention(db_session: Session):
    """Test that users cannot vote twice"""
    vote_data = generate_simple_vote_data("single_choice")
    vote = await create_simple_vote(db_session, **vote_data)

    user_id = "user123"
    submission_data = {"selection": "Option A"}

    # First submission should succeed
    success1, _ = await submit_vote(db_session, vote.id, user_id, submission_data)
    assert success1 is True

    # Second submission should fail
    success2, error = await submit_vote(db_session, vote.id, user_id, submission_data)
    assert success2 is False
    assert "already voted" in error.lower()


# ============================================================================
# UPDATE Tests - TVS Synchronization
# ============================================================================

@pytest.mark.asyncio
async def test_update_vote_tvs_started(db_session: Session):
    """Test updating vote after TVS start"""
    vote_data = generate_basic_vote_data()
    lifecycle = await create_vote_with_lifecycle(db_session, **vote_data)
    vote_id = lifecycle.vote.id
    tvs_uuid = uuid4()

    updated_vote = await update_vote_tvs_started(db_session, vote_id, tvs_uuid)

    assert updated_vote is not None
    assert updated_vote.tvs_vote_uuid == tvs_uuid
    assert updated_vote.tvs_sync_status == 'started'
    assert updated_vote.last_sync_attempt is not None
    assert updated_vote.lifecycle.status == VoteStatus.OPEN
    assert updated_vote.lifecycle.actual_start is not None


@pytest.mark.asyncio
async def test_update_vote_urls(db_session: Session):
    """Test updating vote with URLs from TVS"""
    vote_data = generate_basic_vote_data()
    lifecycle = await create_vote_with_lifecycle(db_session, **vote_data)
    vote_id = lifecycle.vote.id

    # First update to 'started' status
    await update_vote_tvs_started(db_session, vote_id, uuid4())

    # Then add URLs
    urls = {
        "node1": "http://node1.example.com/vote/abc",
        "node2": "http://node2.example.com/vote/abc",
        "node3": "http://node3.example.com/vote/abc"
    }

    updated_vote = await update_vote_urls(db_session, vote_id, urls)

    assert updated_vote is not None
    assert updated_vote.vote_urls == urls
    assert updated_vote.tvs_sync_status == 'urls_received'


@pytest.mark.asyncio
async def test_update_vote_tvs_results(db_session: Session):
    """Test updating vote with final results from TVS"""
    vote_data = generate_basic_vote_data(days_from_now=-1, duration_hours=1)  # Past vote
    lifecycle = await create_vote_with_lifecycle(db_session, **vote_data)
    vote_id = lifecycle.vote.id

    # Progress through TVS states
    await update_vote_tvs_started(db_session, vote_id, uuid4())
    await update_vote_urls(db_session, vote_id, {"node1": "http://example.com"})

    # Add final results
    results = {
        "results": {
            "total_voters": 10,
            "options": {
                "Option A": 6,
                "Option B": 4
            }
        }
    }

    updated_vote = await update_vote_tvs_results(db_session, vote_id, results)

    assert updated_vote is not None
    assert updated_vote.tvs_sync_status == 'results_fetched'
    assert updated_vote.vote_results is not None
    assert "aggregated" in updated_vote.vote_results
    assert updated_vote.lifecycle.status == VoteStatus.CLOSED
    assert updated_vote.lifecycle.actual_end is not None


@pytest.mark.asyncio
async def test_increment_vote_retry_count(db_session: Session):
    """Test incrementing retry count for failed sync attempts"""
    vote_data = generate_basic_vote_data()
    lifecycle = await create_vote_with_lifecycle(db_session, **vote_data)
    vote_id = lifecycle.vote.id

    # Initial retry count should be 0
    assert lifecycle.vote.sync_retry_count == 0

    # Increment retry count
    updated_vote = await increment_vote_retry_count(db_session, vote_id)
    assert updated_vote.sync_retry_count == 1

    # Increment again
    updated_vote = await increment_vote_retry_count(db_session, vote_id)
    assert updated_vote.sync_retry_count == 2


@pytest.mark.asyncio
async def test_mark_vote_sync_failed(db_session: Session):
    """Test marking vote as failed after max retries"""
    vote_data = generate_basic_vote_data()
    lifecycle = await create_vote_with_lifecycle(db_session, **vote_data)
    vote_id = lifecycle.vote.id

    updated_vote = await mark_vote_sync_failed(db_session, vote_id)

    assert updated_vote is not None
    assert updated_vote.tvs_sync_status == 'failed'
    assert updated_vote.last_sync_attempt is not None


# ============================================================================
# DELETE/CANCEL Tests
# ============================================================================

@pytest.mark.asyncio
async def test_cancel_scheduled_vote(db_session: Session):
    """Test cancelling a scheduled vote"""
    vote_data = generate_basic_vote_data(days_from_now=1)
    lifecycle = await create_vote_with_lifecycle(db_session, **vote_data)

    cancelled = await cancel_vote(db_session, lifecycle.id, "admin_cancellation")

    assert cancelled is not None
    assert cancelled.status == VoteStatus.CANCELLED
    assert cancelled.cancelled_at is not None
    assert cancelled.cancellation_source == "admin_cancellation"


@pytest.mark.asyncio
async def test_cancel_open_vote(db_session: Session):
    """Test cancelling an open/active vote"""
    vote_data = generate_basic_vote_data(days_from_now=-1, duration_hours=48)
    lifecycle = await create_vote_with_lifecycle(db_session, **vote_data)

    # Set to OPEN status
    lifecycle.status = VoteStatus.OPEN
    db_session.commit()

    cancelled = await cancel_vote(db_session, lifecycle.id, "emergency_stop")

    assert cancelled is not None
    assert cancelled.status == VoteStatus.CANCELLED


@pytest.mark.asyncio
async def test_cannot_cancel_closed_vote(db_session: Session):
    """Test that closed votes cannot be cancelled"""
    vote_data = generate_basic_vote_data(days_from_now=-2, duration_hours=1)
    lifecycle = await create_vote_with_lifecycle(db_session, **vote_data)

    # Set to CLOSED status
    lifecycle.status = VoteStatus.CLOSED
    db_session.commit()

    result = await cancel_vote(db_session, lifecycle.id, "too_late")

    assert result is None  # Cannot cancel closed vote


@pytest.mark.asyncio
async def test_preempt_vote(db_session: Session):
    """Test preempting (ending early) a vote"""
    vote_data = generate_simple_vote_data(days_from_now=-1, duration_hours=48)  # Started, not ended
    vote = await create_simple_vote(db_session, **vote_data)

    # Set to OPEN status
    vote.lifecycle.status = VoteStatus.OPEN
    db_session.commit()

    preempted = await preempt_vote(db_session, vote.id)

    assert preempted is not None
    assert preempted.lifecycle.status == VoteStatus.CLOSED
    assert preempted.lifecycle.actual_end is not None


@pytest.mark.asyncio
async def test_delete_future_vote(db_session: Session):
    """Test deleting a vote that hasn't started yet"""
    vote_data = generate_simple_vote_data(days_from_now=5)
    vote = await create_simple_vote(db_session, **vote_data)
    vote_id = vote.id

    success = await delete_vote(db_session, vote_id)

    assert success is True

    # Verify vote is deleted
    deleted_vote = await get_vote_by_uuid(db_session, vote_id)
    assert deleted_vote is None


@pytest.mark.asyncio
async def test_cannot_delete_past_vote(db_session: Session):
    """Test that past votes cannot be deleted"""
    vote_data = generate_simple_vote_data(days_from_now=-2, duration_hours=1)
    vote = await create_simple_vote(db_session, **vote_data)

    success = await delete_vote(db_session, vote.id)

    assert success is False

    # Verify vote still exists
    existing_vote = await get_vote_by_uuid(db_session, vote.id)
    assert existing_vote is not None


@pytest.mark.asyncio
async def test_cannot_delete_active_vote(db_session: Session):
    """Test that active votes cannot be deleted"""
    vote_data = generate_simple_vote_data(days_from_now=-1, duration_hours=48)
    vote = await create_simple_vote(db_session, **vote_data)

    success = await delete_vote(db_session, vote.id)

    assert success is False


# ============================================================================
# Complex Integration Tests
# ============================================================================

@pytest.mark.asyncio
async def test_full_vote_lifecycle(db_session: Session):
    """Test complete vote lifecycle from creation to results"""
    # 1. Create vote
    vote_data = generate_simple_vote_data("single_choice", days_from_now=-1, duration_hours=2)
    vote = await create_simple_vote(db_session, **vote_data)

    assert vote.tvs_sync_status == 'pending'
    assert vote.lifecycle.status == VoteStatus.SCHEDULED

    # 2. Start vote on TVS
    tvs_uuid = uuid4()
    vote = await update_vote_tvs_started(db_session, vote.id, tvs_uuid)
    assert vote.tvs_sync_status == 'started'
    assert vote.lifecycle.status == VoteStatus.OPEN

    # 3. Receive URLs
    urls = {"node1": "http://node1.example.com/vote/123"}
    vote = await update_vote_urls(db_session, vote.id, urls)
    assert vote.tvs_sync_status == 'urls_received'

    # 4. Submit some votes
    await submit_vote(db_session, vote.id, "user1", {"selection": "Option A"})
    await submit_vote(db_session, vote.id, "user2", {"selection": "Option B"})
    await submit_vote(db_session, vote.id, "user3", {"selection": "Option A"})

    # 5. Fetch final results
    results = {
        "results": {
            "total_voters": 3,
            "options": {"Option A": 2, "Option B": 1}
        }
    }
    vote = await update_vote_tvs_results(db_session, vote.id, results)

    assert vote.tvs_sync_status == 'results_fetched'
    assert vote.lifecycle.status == VoteStatus.CLOSED
    assert vote.vote_results["aggregated"]["total_voters"] == 3


@pytest.mark.asyncio
async def test_tvs_sync_retry_logic(db_session: Session):
    """Test retry logic for failed TVS sync attempts"""
    vote_data = generate_basic_vote_data(days_from_now=-1, duration_hours=1)
    lifecycle = await create_vote_with_lifecycle(db_session, **vote_data)
    vote_id = lifecycle.vote.id

    # Simulate failed attempts
    max_retries = 5
    for i in range(max_retries):
        vote = await increment_vote_retry_count(db_session, vote_id)
        assert vote.sync_retry_count == i + 1

    # After max retries, mark as failed
    vote = await mark_vote_sync_failed(db_session, vote_id)
    assert vote.tvs_sync_status == 'failed'
    assert vote.sync_retry_count == max_retries


@pytest.mark.asyncio
async def test_multiple_users_voting(db_session: Session):
    """Test multiple users submitting votes"""
    vote_data = generate_simple_vote_data("multiple_choice")
    vote = await create_simple_vote(db_session, **vote_data)

    # Multiple users vote
    users_and_submissions = [
        ("user1", {"selections": ["Feature 1", "Feature 2"]}),
        ("user2", {"selections": ["Feature 2", "Feature 3", "Feature 4"]}),
        ("user3", {"selections": ["Feature 1"]}),
        ("user4", {"selections": ["Feature 5", "Feature 3"]}),
    ]

    for user_id, submission in users_and_submissions:
        success, error = await submit_vote(db_session, vote.id, user_id, submission)
        assert success is True

    # Verify all submissions recorded
    updated_vote = await get_vote_by_uuid(db_session, vote.id)
    assert len(updated_vote.vote_results["submissions"]) == 4
    assert all(user in updated_vote.vote_results["submissions"] for user, _ in users_and_submissions)
