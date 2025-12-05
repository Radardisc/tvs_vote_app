# tests/test_db_queries.py
from dotenv import load_dotenv
import pytest
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from db.initialize import database_exists
from db.database import get_session_local
from db.models import Vote, VoteLifecycle, VoteStatus
from db.queries import (
    create_vote_with_lifecycle,
    cancel_vote,
    get_votes_for_departments_with_status,
    get_votes_by_creator,
    get_votes_scheduled_for_month
)
from sqlalchemy.orm import Session

# Example department path that we'll vary slightly in tests
BASE_DEPT = "a.b.c:x/y/z"


# Load test environment
@pytest.fixture(scope="session", autouse=True)
def load_env():
    load_dotenv(".env.test")  # Use a separate test environment file
    # Initialize database if needed
    assert(database_exists())


@pytest.fixture
def db_session():
    session = get_session_local()
    try:
        yield session
        session.rollback()
    finally:
        session.close()

@pytest.fixture
def sample_vote_data():
    return {
        "department_path": BASE_DEPT,
        "scheduled_start": datetime.now(timezone.utc),
        "scheduled_end": datetime.now(timezone.utc) + timedelta(days=1),
        "title": "test_vote",
        "created_by": "test_user",
        "source": "test",
        "schema_version": "1.0.0",
        "vote_type": "single_choice",
        "vote_version_id": "1",
        "vote_options": {"options": ["option1", "option2"]}
    }

@pytest.mark.asyncio
async def test_create_vote_with_lifecycle(db_session: Session, sample_vote_data):
    lifecycle = await create_vote_with_lifecycle(db_session, **sample_vote_data)

    assert lifecycle is not None
    assert lifecycle.vote.department_path == BASE_DEPT
    assert lifecycle.status == VoteStatus.SCHEDULED
    assert lifecycle.vote is not None
    assert lifecycle.vote.vote_options == sample_vote_data["vote_options"]

@pytest.mark.asyncio
async def test_cancel_vote(db_session: Session, sample_vote_data):
    # Create a vote first
    lifecycle = await create_vote_with_lifecycle(db_session, **sample_vote_data)
    
    # Cancel it
    cancelled = await cancel_vote(db_session, lifecycle.id, "test_cancellation")
    
    assert cancelled is not None
    assert cancelled.status == VoteStatus.CANCELLED
    assert cancelled.cancelled_at is not None
    assert cancelled.cancellation_source == "test_cancellation"

@pytest.mark.asyncio
async def test_get_votes_for_departments_with_status(db_session: Session, sample_vote_data):
    # Create three votes with different paths
    paths = [
        BASE_DEPT,
        "a.b.c:x/y/other",
        "a.b.c:x/different/z"
    ]
    
    for path in paths:
        sample_vote_data["department_path"] = path
        await create_vote_with_lifecycle(db_session, **sample_vote_data)
    
    # Query for all votes
    results = await get_votes_for_departments_with_status(
        db_session,
        department_paths=paths,
        statuses=[VoteStatus.SCHEDULED]
    )

    assert len(results) == 3
    assert all(r.status == VoteStatus.SCHEDULED for r in results)
    assert set(r.vote.department_path for r in results) == set(paths)


@pytest.mark.asyncio
async def test_get_votes_by_creator(db_session: Session, sample_vote_data):
    # Create votes with different creators
    creators = ["user1", "user2", "user1"]
    
    for creator in creators:
        sample_vote_data["created_by"] = creator
        await create_vote_with_lifecycle(db_session, **sample_vote_data)
    
    # Query for user1's votes
    results = await get_votes_by_creator(db_session, "user1")
    
    assert len(results) == 2
    assert all(r.created_by == "user1" for r in results)


@pytest.mark.asyncio
async def test_get_votes_scheduled_for_month(db_session: Session, sample_vote_data):
    # Create votes in different months
    dates = [
        datetime.now(timezone.utc),
        datetime.now(timezone.utc) + timedelta(days=32),  # Next month
        datetime.now(timezone.utc) + timedelta(days=2)   # This month
    ]
    
    for start_date in dates:
        sample_vote_data["scheduled_start"] = start_date
        sample_vote_data["scheduled_end"] = start_date + timedelta(days=1)
        await create_vote_with_lifecycle(db_session, **sample_vote_data)
    
    current_month = datetime.now(timezone.utc).month
    current_year = datetime.now(timezone.utc).year
    
    results = await get_votes_scheduled_for_month(db_session, current_year, current_month)
    
    assert len(results) == 2  # Should only get this month's votes
    assert all(r.scheduled_start.month == current_month for r in results)

@pytest.fixture(autouse=True)
def cleanup_database(db_session: Session):
    yield
    # Cleanup after each test
    db_session.query(Vote).delete()
    db_session.query(VoteLifecycle).delete()
    db_session.commit()