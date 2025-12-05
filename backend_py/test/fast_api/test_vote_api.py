# tests/test_api_endpoints.py
"""
Tests for the NEW spec-compliant API (POST /votes, GET /votes, etc.)
This tests the TVS-integrated architecture, not the legacy API.
"""
from fastapi.testclient import TestClient
from datetime import datetime, timedelta, timezone
import pytest
from uuid import UUID

from db.models import Vote, VoteLifecycle, VoteStatus
from fast_api.auth import get_current_user


# Mock user for tests
def mock_user():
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
def sample_vote_data():
    """Spec-compliant vote creation data"""
    return {
        "title": "Test Vote - Single Choice",
        "type": "single_choice",
        "start_time": (datetime.now(timezone.utc) + timedelta(minutes=1)).isoformat(),
        "end_time": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
        "options": {"options": ["option1", "option2", "option3"]}
    }


def test_create_vote(client, sample_vote_data):
    """Test creating a vote using the spec-compliant API"""
    response = client.post("/api/v1/votes", json=sample_vote_data)
    assert response.status_code == 201
    data = response.json()
    assert "vote_uuid" in data
    UUID(data["vote_uuid"])  # Verify UUID format
    assert data["title"] == sample_vote_data["title"]
    assert data["type"] == sample_vote_data["type"]


def test_cancel_vote(client, sample_vote_data, db_session):
    """Test cancelling a vote using the spec-compliant API"""
    # First create a vote
    response = client.post("/api/v1/votes", json=sample_vote_data)
    vote_uuid = response.json()["vote_uuid"]

    # Then cancel it using action endpoint
    action_data = {"action": "cancel"}
    response = client.post(f"/api/v1/votes/{vote_uuid}/action", json=action_data)
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True


def test_get_votes_by_status_future(client, sample_vote_data):
    """Test getting future votes using the spec-compliant API"""
    # Create a future vote (starts tomorrow)
    future_start = datetime.now(timezone.utc) + timedelta(days=1)
    sample_vote_data["start_time"] = future_start.isoformat()
    sample_vote_data["end_time"] = (future_start + timedelta(days=1)).isoformat()

    create_response = client.post("/api/v1/votes", json=sample_vote_data)
    assert create_response.status_code == 201
    created_vote_uuid = create_response.json()["vote_uuid"]

    # Query for future votes
    list_response = client.get("/api/v1/votes?status=future")
    assert list_response.status_code == 200
    votes = list_response.json()
    assert len(votes) >= 1
    assert any(v["vote_uuid"] == created_vote_uuid for v in votes)


def test_get_votes_by_status_active(client, db_session):
    """Test getting active votes using the spec-compliant API"""
    from uuid import uuid4

    # Create an active vote directly in database (started 1 hour ago, ends in 23 hours)
    # This bypasses API validation that requires future start times
    now = datetime.now(timezone.utc)
    active_start = now - timedelta(hours=1)
    active_end = now + timedelta(hours=23)

    # Create lifecycle
    lifecycle = VoteLifecycle(
        id=uuid4(),
        scheduled_start=active_start,
        scheduled_end=active_end,
        status=VoteStatus.SCHEDULED,
        created_by="test-user",
        source="test"
    )
    db_session.add(lifecycle)
    db_session.flush()

    # Create vote
    vote = Vote(
        id=uuid4(),
        lifecycle_id=lifecycle.id,
        department_path="/test",
        title="Active Test Vote",
        schema_version="1.0",
        vote_type="single_choice",
        vote_version_id="1.0",
        vote_options={"options": ["option1", "option2"]},
        vote_results={"submissions": {}, "aggregated": {}},
        vote_metadata={}
    )
    db_session.add(vote)
    db_session.commit()

    # Query for active votes via API
    response = client.get("/api/v1/votes?status=active")
    assert response.status_code == 200
    votes = response.json()
    assert len(votes) >= 1
    # Verify our active vote is in the results
    assert any(v["vote_uuid"] == str(vote.id) for v in votes)


def test_create_vote_invalid_data(client):
    """Test validation of vote creation data"""
    invalid_data = {
        "title": "Test Vote",
        # Missing required fields: type, start_time, end_time, options
    }
    response = client.post("/api/v1/votes", json=invalid_data)
    assert response.status_code == 422  # Validation error


def test_cancel_nonexistent_vote(client):
    """Test cancelling a non-existent vote returns 404"""
    fake_uuid = str(UUID(int=0))
    action_data = {"action": "cancel"}
    response = client.post(f"/api/v1/votes/{fake_uuid}/action", json=action_data)
    assert response.status_code == 404


def test_vote_full_lifecycle(client, sample_vote_data, db_session):
    """Test complete vote lifecycle: create -> verify -> cancel"""
    # Create vote
    response = client.post("/api/v1/votes", json=sample_vote_data)
    assert response.status_code == 201
    vote_uuid = response.json()["vote_uuid"]

    # Get the vote
    response = client.get(f"/api/v1/votes/{vote_uuid}")
    assert response.status_code == 200
    vote_data = response.json()
    assert vote_data["title"] == sample_vote_data["title"]
    assert vote_data["type"] == sample_vote_data["type"]

    # Verify in database
    vote = db_session.query(Vote).filter(Vote.id == UUID(vote_uuid)).first()
    assert vote is not None
    assert vote.lifecycle.status == VoteStatus.SCHEDULED

    # Cancel vote
    action_data = {"action": "cancel"}
    response = client.post(f"/api/v1/votes/{vote_uuid}/action", json=action_data)
    assert response.status_code == 200

    # Verify cancellation
    db_session.refresh(vote.lifecycle)
    assert vote.lifecycle.status == VoteStatus.CANCELLED
