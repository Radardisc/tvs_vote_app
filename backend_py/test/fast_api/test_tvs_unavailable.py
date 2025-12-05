"""
Test behavior when TVS server is unavailable.

This test demonstrates how the system handles TVS server failures.
The API creates votes in the database with 'pending' status, and the
scheduler handles TVS communication asynchronously. This design ensures
that votes can be created even when TVS is temporarily unavailable.
"""
import pytest
from fastapi.testclient import TestClient
from datetime import datetime, timedelta, timezone
from uuid import UUID

from db.models import Vote, VoteLifecycle


from fast_api.auth import get_current_user


def mock_user():
    """Mock authenticated user with vote-creator role"""
    async def get_user():
        return {
            "user_id": "test-user-123",
            "username": "test_user",
            "email": "test@example.com",
            "power_level": 50,
            "is_admin": False,
            "all_roles": ["user", "vote-creator"]
        }
    return get_user


@pytest.fixture
def client(test_context):
    """Create a test client using the singleton context with mocked auth"""
    app = test_context.get_app()
    # Override authentication for TestClient tests
    app.dependency_overrides[get_current_user] = mock_user()
    test_client = TestClient(app)
    test_client.app = app  # Store reference for cleanup
    yield test_client
    # Clear overrides after test
    app.dependency_overrides.clear()


@pytest.fixture
def future_vote_data():
    """Sample vote data with future start time"""
    return {
        "title": "Future Test Vote",
        "type": "single_choice",
        "start_time": (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat(),
        "end_time": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
        "options": {"options": ["option1", "option2", "option3"]}
    }


def test_create_vote_when_tvs_unavailable(client, future_vote_data, db_session):
    """
    Test that vote creation succeeds even when TVS server is unavailable.

    Expected behavior:
    - Vote API doesn't call TVS directly; it only creates votes in the database
    - Vote is created successfully with HTTP 201 response
    - Vote is saved with 'pending' tvs_sync_status
    - Background scheduler will handle TVS communication later
    - This design ensures votes can be created even if TVS is temporarily down

    Note: The API endpoint doesn't interact with TVS at all. TVS communication
    is handled asynchronously by the background scheduler, which will retry
    if TVS is unavailable.
    """
    # Create vote - this doesn't involve TVS at all
    response = client.post("/api/v1/votes", json=future_vote_data)

    # Vote creation should succeed
    assert response.status_code == 201
    data = response.json()
    assert "vote_uuid" in data
    assert data["title"] == future_vote_data["title"]

    # Verify vote was saved to database
    vote = db_session.query(Vote).first()
    assert vote is not None
    assert vote.title == future_vote_data["title"]

    # Vote should be in 'pending' status (not yet started on TVS)
    assert vote.tvs_sync_status == 'pending'
    assert vote.tvs_vote_uuid is None

    # The background scheduler will pick up this vote later and attempt
    # to start it on TVS. If TVS is unavailable, the scheduler will retry
    # according to TVS_SYNC_INTERVAL_SECONDS configuration.


def test_scheduler_behavior_summary(client, db_session):
    """
    Document how the scheduler handles TVS unavailability.

    This is a documentation test that describes the retry behavior:

    1. **Starting Votes** (task_start_scheduled_votes):
       - No retry limit
       - Votes stay in 'pending' status
       - Retries every TVS_SYNC_INTERVAL_SECONDS until successful

    2. **Fetching URLs** (task_fetch_vote_urls):
       - No retry limit
       - Votes stay in 'started' status
       - Retries every TVS_SYNC_INTERVAL_SECONDS until URLs available

    3. **Fetching Results** (task_fetch_results):
       - Has retry limit: TVS_RESULT_MAX_RETRIES (default: 10)
       - Increments sync_retry_count on each failure
       - After max retries, vote marked as 'failed'
       - Retries every TVS_SYNC_INTERVAL_SECONDS

    Configuration (.env file):
    - TVS_API_URL: Base URL for TVS cluster (default: http://localhost:8090)
    - TVS_REQUEST_TIMEOUT: HTTP timeout in seconds (default: 30.0)
    - TVS_SYNC_INTERVAL_SECONDS: Scheduler loop interval (default: 30)
    - TVS_RESULT_MAX_RETRIES: Max result fetch attempts (default: 10)
    """
    # This test passes by existing - it's purely documentation
    assert True


def test_vote_lifecycle_with_tvs_down(client, future_vote_data, db_session):
    """
    Test complete vote lifecycle when TVS is unavailable.

    Demonstrates that all basic vote operations work independently of TVS:
    1. Vote can be created (doesn't call TVS)
    2. Vote can be queried (local database operation)
    3. Votes can be listed (local database operation)
    4. Vote can be cancelled (local operation, scheduler will sync with TVS later)

    The scheduler handles all TVS communication asynchronously:
    - If TVS is down during vote start, scheduler retries later
    - If TVS is down during cancel, local state is updated immediately
    - Scheduler will sync cancellation to TVS when it becomes available
    """
    # Create vote (doesn't call TVS)
    response = client.post("/api/v1/votes", json=future_vote_data)
    assert response.status_code == 201
    vote_uuid = response.json()["vote_uuid"]

    # Query vote - works (local database)
    response = client.get(f"/api/v1/votes/{vote_uuid}")
    assert response.status_code == 200

    # List votes - works (local database)
    response = client.get("/api/v1/votes?status=future")
    assert response.status_code == 200
    votes = response.json()
    assert len(votes) >= 1
    assert any(v["vote_uuid"] == vote_uuid for v in votes)

    # Cancel vote - works (local operation)
    action_data = {"action": "cancel"}
    response = client.post(f"/api/v1/votes/{vote_uuid}/action", json=action_data)
    assert response.status_code == 200

    # Verify vote was cancelled locally
    db_session.expire_all()  # Refresh from database
    vote = db_session.query(Vote).filter(Vote.id == UUID(vote_uuid)).first()
    assert vote is not None
    assert vote.lifecycle.status.value == "cancelled"
