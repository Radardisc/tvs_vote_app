"""
Tests for authorization rules in spec_vote_api.py

This test file validates:
- Create vote requires configurable minimum power level
- Delete vote requires ownership OR admin power level
- Delete active vote converts to cancel
- Preempt vote requires elevated power level
- Cancel vote requires ownership OR admin power level

Note: Uses TestContext singleton from conftest.py which loads .env.test
"""
import os
import pytest
from fastapi.testclient import TestClient
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from db.models import Vote, VoteLifecycle, VoteStatus
from fast_api.auth import get_current_user

# Mock users with different power levels
MOCK_USERS = {
    "regular_user": {
        "user_id": "user-123",
        "username": "regular_user",
        "email": "user@example.com",
        "power_level": 1,
        "is_admin": False,
        "all_roles": ["user", "vote-creator"]
    },
    "power_user": {
        "user_id": "user-456",
        "username": "power_user",
        "email": "power@example.com",
        "power_level": 10,
        "is_admin": False,
        "all_roles": ["user", "vote-creator"]
    },
    "manager": {
        "user_id": "user-789",
        "username": "manager",
        "email": "manager@example.com",
        "power_level": 50,
        "is_admin": False,
        "all_roles": ["manager", "vote-creator"]
    },
    "admin": {
        "user_id": "user-admin",
        "username": "admin",
        "email": "admin@example.com",
        "power_level": 100,
        "is_admin": True,
        "all_roles": ["admin", "vote-creator"]
    }
}


@pytest.fixture
def client(test_context):
    """Create a test client using the singleton context"""
    app = test_context.get_app()
    test_client = TestClient(app)
    # Make the app accessible so tests can set dependency_overrides
    test_client.app = app
    yield test_client
    # Clear any dependency overrides after test
    app.dependency_overrides.clear()


@pytest.fixture
def sample_vote_data():
    """Sample vote creation data"""
    return {
        "title": "Test Vote",
        "type": "single_choice",
        "start_time": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
        "end_time": (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat(),
        "options": {"options": ["option1", "option2", "option3"]}
    }


@pytest.fixture
def active_vote(db_session):
    """
    Create an active vote directly in the database.

    The API requires start_time to be in the future, so we create
    active votes directly in the DB for testing purposes.
    """
    now = datetime.now(timezone.utc)
    active_start = now - timedelta(hours=1)
    active_end = now + timedelta(hours=1)

    # Create lifecycle with user_id matching the mock user
    lifecycle = VoteLifecycle(
        id=uuid4(),
        scheduled_start=active_start,
        scheduled_end=active_end,
        status=VoteStatus.SCHEDULED,
        created_by=MOCK_USERS["regular_user"]["user_id"],  # Use actual user_id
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
        vote_options={"options": ["option1", "option2", "option3"]},
        vote_results={"submissions": {}, "aggregated": {}},
        vote_metadata={}
    )
    db_session.add(vote)
    db_session.commit()

    return vote


def mock_user(user_key: str):
    """Create a dependency override for authentication"""
    async def override_get_current_user():
        return MOCK_USERS[user_key]
    return override_get_current_user


# ============================================================================
# CREATE VOTE AUTHORIZATION TESTS
# ============================================================================

def test_create_vote_with_sufficient_power(client, sample_vote_data):
    """Regular user with power level 1 can create vote (default minimum is 1)"""
    client.app.dependency_overrides[get_current_user] = mock_user("regular_user")

    try:
        response = client.post("/api/v1/votes", json=sample_vote_data)
        assert response.status_code == 201
        data = response.json()
        assert "vote_uuid" in data
    finally:
        client.app.dependency_overrides.clear()


def test_create_vote_with_insufficient_power(client, sample_vote_data, monkeypatch):
    """User with insufficient power level cannot create vote"""
    # Set minimum power level to 10
    monkeypatch.setenv("VOTE_CREATE_MIN_POWER_LEVEL", "10")

    # Using client.app instead
    client.app.dependency_overrides[get_current_user] = mock_user("regular_user")  # power level 1

    try:
        response = client.post("/api/v1/votes", json=sample_vote_data)
        if response.status_code != 403:
            print(f"Expected 403, got {response.status_code}: {response.json()}")
        assert response.status_code == 403
        assert "Insufficient privileges" in response.json()["detail"]
    finally:
        client.app.dependency_overrides.clear()
        monkeypatch.delenv("VOTE_CREATE_MIN_POWER_LEVEL", raising=False)


def test_create_vote_manager_can_always_create(client, sample_vote_data, monkeypatch):
    """Manager with power level 50 can create vote even with higher requirements"""
    # Set minimum power level to 10
    monkeypatch.setenv("VOTE_CREATE_MIN_POWER_LEVEL", "10")

    # Using client.app instead
    client.app.dependency_overrides[get_current_user] = mock_user("manager")  # power level 50

    try:
        response = client.post("/api/v1/votes", json=sample_vote_data)
        assert response.status_code == 201
    finally:
        client.app.dependency_overrides.clear()
        monkeypatch.delenv("VOTE_CREATE_MIN_POWER_LEVEL", raising=False)


# ============================================================================
# DELETE VOTE AUTHORIZATION TESTS
# ============================================================================

def test_delete_vote_by_creator(client, sample_vote_data, db_session):
    """User can delete their own vote"""
    # Using client.app instead
    client.app.dependency_overrides[get_current_user] = mock_user("regular_user")

    try:
        # Create vote as regular_user
        response = client.post("/api/v1/votes", json=sample_vote_data)
        assert response.status_code == 201
        vote_uuid = response.json()["vote_uuid"]

        # Delete vote as same user
        action_data = {"action": "delete"}
        response = client.post(f"/api/v1/votes/{vote_uuid}/action", json=action_data)
        if response.status_code != 200:
            print(f"Error response: {response.json()}")
        assert response.status_code == 200
        assert response.json()["success"] is True
        assert "deleted successfully" in response.json()["message"]

        # Verify vote is deleted
        vote = db_session.query(Vote).filter(Vote.id == UUID(vote_uuid)).first()
        assert vote is None
    finally:
        client.app.dependency_overrides.clear()


def test_delete_vote_by_non_creator_fails(client, sample_vote_data):
    """User cannot delete another user's vote without admin privileges"""
    # Using client.app instead

    try:
        # Create vote as regular_user
        client.app.dependency_overrides[get_current_user] = mock_user("regular_user")
        response = client.post("/api/v1/votes", json=sample_vote_data)
        assert response.status_code == 201
        vote_uuid = response.json()["vote_uuid"]

        # Try to delete as different user (power_user, not admin)
        client.app.dependency_overrides[get_current_user] = mock_user("power_user")
        action_data = {"action": "delete"}
        response = client.post(f"/api/v1/votes/{vote_uuid}/action", json=action_data)
        assert response.status_code == 403
        detail = response.json()["detail"]
        assert "delete your own votes" in detail["details"]["message"]
    finally:
        client.app.dependency_overrides.clear()


def test_delete_vote_by_admin(client, sample_vote_data, db_session):
    """Admin can delete any vote"""
    # Using client.app instead

    try:
        # Create vote as regular_user
        client.app.dependency_overrides[get_current_user] = mock_user("regular_user")
        response = client.post("/api/v1/votes", json=sample_vote_data)
        assert response.status_code == 201
        vote_uuid = response.json()["vote_uuid"]

        # Delete as admin (different user)
        client.app.dependency_overrides[get_current_user] = mock_user("manager")  # power level 50
        action_data = {"action": "delete"}
        response = client.post(f"/api/v1/votes/{vote_uuid}/action", json=action_data)
        assert response.status_code == 200
        assert response.json()["success"] is True

        # Verify vote is deleted
        vote = db_session.query(Vote).filter(Vote.id == UUID(vote_uuid)).first()
        assert vote is None
    finally:
        client.app.dependency_overrides.clear()


def test_delete_active_vote_converts_to_cancel(client, active_vote, db_session):
    """Deleting an active vote converts to cancel instead"""
    client.app.dependency_overrides[get_current_user] = mock_user("regular_user")

    try:
        vote_uuid = str(active_vote.id)

        # Try to delete active vote
        action_data = {"action": "delete"}
        response = client.post(f"/api/v1/votes/{vote_uuid}/action", json=action_data)
        assert response.status_code == 200
        assert "cancelled" in response.json()["message"].lower()
        assert "delete converted to cancel" in response.json()["message"]

        # Verify vote is cancelled, not deleted
        db_session.expire_all()
        vote = db_session.query(Vote).filter(Vote.id == UUID(vote_uuid)).first()
        assert vote is not None
        assert vote.lifecycle.status == VoteStatus.CANCELLED
    finally:
        client.app.dependency_overrides.clear()


# ============================================================================
# CANCEL VOTE AUTHORIZATION TESTS
# ============================================================================

def test_cancel_vote_by_creator(client, sample_vote_data, db_session):
    """User can cancel their own vote"""
    # Using client.app instead
    client.app.dependency_overrides[get_current_user] = mock_user("regular_user")

    try:
        # Create and cancel vote
        response = client.post("/api/v1/votes", json=sample_vote_data)
        vote_uuid = response.json()["vote_uuid"]

        action_data = {"action": "cancel"}
        response = client.post(f"/api/v1/votes/{vote_uuid}/action", json=action_data)
        assert response.status_code == 200
        assert response.json()["success"] is True

        # Verify cancellation
        vote = db_session.query(Vote).filter(Vote.id == UUID(vote_uuid)).first()
        assert vote.lifecycle.status == VoteStatus.CANCELLED
    finally:
        client.app.dependency_overrides.clear()


def test_cancel_vote_by_non_creator_fails(client, sample_vote_data):
    """User cannot cancel another user's vote without admin privileges"""
    # Using client.app instead

    try:
        # Create vote as regular_user
        client.app.dependency_overrides[get_current_user] = mock_user("regular_user")
        response = client.post("/api/v1/votes", json=sample_vote_data)
        vote_uuid = response.json()["vote_uuid"]

        # Try to cancel as different user
        client.app.dependency_overrides[get_current_user] = mock_user("power_user")
        action_data = {"action": "cancel"}
        response = client.post(f"/api/v1/votes/{vote_uuid}/action", json=action_data)
        assert response.status_code == 403
        detail = response.json()["detail"]
        assert "cancel your own votes" in detail["details"]["message"]
    finally:
        client.app.dependency_overrides.clear()


def test_cancel_vote_by_admin(client, sample_vote_data, db_session):
    """Admin can cancel any vote"""
    # Using client.app instead

    try:
        # Create vote as regular_user
        client.app.dependency_overrides[get_current_user] = mock_user("regular_user")
        response = client.post("/api/v1/votes", json=sample_vote_data)
        vote_uuid = response.json()["vote_uuid"]

        # Cancel as admin
        client.app.dependency_overrides[get_current_user] = mock_user("manager")
        action_data = {"action": "cancel"}
        response = client.post(f"/api/v1/votes/{vote_uuid}/action", json=action_data)
        assert response.status_code == 200

        # Verify cancellation
        vote = db_session.query(Vote).filter(Vote.id == UUID(vote_uuid)).first()
        assert vote.lifecycle.status == VoteStatus.CANCELLED
    finally:
        client.app.dependency_overrides.clear()


# ============================================================================
# PREEMPT VOTE AUTHORIZATION TESTS
# ============================================================================

def test_preempt_vote_with_insufficient_power(client, active_vote):
    """Regular user cannot preempt vote"""
    client.app.dependency_overrides[get_current_user] = mock_user("regular_user")  # power level 1

    try:
        vote_uuid = str(active_vote.id)

        # Try to preempt
        action_data = {"action": "preempt"}
        response = client.post(f"/api/v1/votes/{vote_uuid}/action", json=action_data)
        assert response.status_code == 403
        detail = response.json()["detail"]
        assert "Insufficient privileges to preempt" in detail["error"]
    finally:
        client.app.dependency_overrides.clear()


def test_preempt_vote_with_sufficient_power(client, active_vote, db_session):
    """Manager with power level 50 can preempt vote"""
    try:
        vote_uuid = str(active_vote.id)

        # Preempt as manager
        client.app.dependency_overrides[get_current_user] = mock_user("manager")  # power level 50
        action_data = {"action": "preempt"}
        response = client.post(f"/api/v1/votes/{vote_uuid}/action", json=action_data)
        assert response.status_code == 200
        assert response.json()["success"] is True
        assert "preempted" in response.json()["message"].lower()
    finally:
        client.app.dependency_overrides.clear()


def test_preempt_vote_custom_power_level(client, active_vote, monkeypatch):
    """Custom preempt power level requirement works"""
    # Set preempt minimum to 100
    monkeypatch.setenv("VOTE_PREEMPT_MIN_POWER_LEVEL", "100")

    try:
        vote_uuid = str(active_vote.id)

        # Manager (power 50) cannot preempt
        client.app.dependency_overrides[get_current_user] = mock_user("manager")
        action_data = {"action": "preempt"}
        response = client.post(f"/api/v1/votes/{vote_uuid}/action", json=action_data)
        assert response.status_code == 403

        # Admin (power 100) can preempt
        client.app.dependency_overrides[get_current_user] = mock_user("admin")
        response = client.post(f"/api/v1/votes/{vote_uuid}/action", json=action_data)
        assert response.status_code == 200
    finally:
        client.app.dependency_overrides.clear()
        monkeypatch.delenv("VOTE_PREEMPT_MIN_POWER_LEVEL", raising=False)


# ============================================================================
# EDGE CASES
# ============================================================================

def test_action_on_nonexistent_vote(client):
    """Acting on non-existent vote returns 404"""
    # Using client.app instead
    client.app.dependency_overrides[get_current_user] = mock_user("admin")

    try:
        fake_uuid = str(UUID(int=0))
        action_data = {"action": "cancel"}
        response = client.post(f"/api/v1/votes/{fake_uuid}/action", json=action_data)
        assert response.status_code == 404
        assert "Vote not found" in response.json()["detail"]["error"]
    finally:
        client.app.dependency_overrides.clear()


def test_invalid_action(client, sample_vote_data):
    """Invalid action returns 422 (Pydantic validation error)"""
    # Using client.app instead
    client.app.dependency_overrides[get_current_user] = mock_user("admin")

    try:
        response = client.post("/api/v1/votes", json=sample_vote_data)
        vote_uuid = response.json()["vote_uuid"]

        action_data = {"action": "invalid_action"}
        response = client.post(f"/api/v1/votes/{vote_uuid}/action", json=action_data)
        # Pydantic validation happens before endpoint code, returns 422
        assert response.status_code == 422
        assert "detail" in response.json()
    finally:
        client.app.dependency_overrides.clear()
