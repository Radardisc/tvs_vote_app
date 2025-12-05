"""
Unit tests for multi-node database queries with new /x/y/z format.

Note: This test file has been updated to use the new group format
without @ symbols. Groups are now simple hierarchical paths like /x/y/z,
and node mapping is handled by backend configuration.
"""

import pytest
import os
from datetime import datetime, timedelta
from dotenv import load_dotenv

from src.db import models, queries


@pytest.fixture
async def sample_votes(db_session):
    """
    Create sample votes with new /x/y/z format.

    Note: Groups are now simple hierarchical paths.
    Node mapping is handled separately via configuration.
    """
    now = datetime.utcnow()
    votes = []

    # Create votes for different groups (no @ separator)
    vote_configs = [
        ("/brazil/sports/football", "Brazilian Football Poll"),
        ("/brazil/sports/basketball", "Brazilian Basketball Poll"),
        ("/brazil/politics/election", "Brazilian Election Poll"),
        ("/united_states/utah/sports/skiing", "Utah Skiing Poll"),
        ("/united_states/utah/food/restaurants", "Utah Restaurant Poll"),
        ("/united_states/new_york/sports/basketball", "NY Basketball Poll"),
        ("/europe/politics", "European Politics Poll"),
    ]

    for dept_path, title in vote_configs:
        vote = await queries.create_simple_vote(
            db=db_session,
            title=title,
            vote_type="single_choice",
            start_time=now,
            end_time=now + timedelta(days=7),
            options={"options": ["Option A", "Option B"]},
            department_path=dept_path
        )
        votes.append(vote)

    return votes


class TestGetVotesByGroupPrefix:
    """Test get_votes_by_group_prefix with new /x/y/z format"""

    @pytest.mark.asyncio
    async def test_get_votes_by_group_prefix_sports(self, db_session, sample_votes):
        """Test getting all sports votes by prefix"""
        votes = await queries.get_votes_by_group_prefix(db_session, "/sports")

        # Should match any path with /sports in it
        assert len(votes) == 0  # No exact /sports, only /*/sports/*

    @pytest.mark.asyncio
    async def test_get_votes_by_region_prefix(self, db_session, sample_votes):
        """Test getting votes by region prefix"""
        votes = await queries.get_votes_by_group_prefix(db_session, "/brazil")

        assert len(votes) >= 3  # 3 Brazil votes
        for vote in votes:
            assert vote.department_path.startswith("/brazil")

    @pytest.mark.asyncio
    async def test_get_votes_by_specific_group(self, db_session, sample_votes):
        """Test getting votes by specific group path"""
        votes = await queries.get_votes_by_group_prefix(db_session, "/brazil/sports/football")

        assert len(votes) == 1  # Only brazil football
        assert votes[0].department_path == "/brazil/sports/football"

    @pytest.mark.asyncio
    async def test_get_votes_by_utah_prefix(self, db_session, sample_votes):
        """Test getting all Utah votes"""
        votes = await queries.get_votes_by_group_prefix(db_session, "/united_states/utah")

        assert len(votes) == 2  # utah skiing, utah restaurants
        for vote in votes:
            assert vote.department_path.startswith("/united_states/utah")


class TestCreateVoteWithDepartmentPath:
    """Test creating votes with /x/y/z format"""

    @pytest.mark.asyncio
    async def test_create_vote_with_simple_path(self, db_session):
        """Test creating vote with simple hierarchical path"""
        now = datetime.utcnow()
        vote = await queries.create_simple_vote(
            db=db_session,
            title="Test Vote",
            vote_type="single_choice",
            start_time=now,
            end_time=now + timedelta(days=7),
            options={"options": ["A", "B"]},
            department_path="/brazil/test/path"
        )

        assert vote.department_path == "/brazil/test/path"

    @pytest.mark.asyncio
    async def test_create_vote_with_hierarchical_path(self, db_session):
        """Test creating vote with deep hierarchical path"""
        now = datetime.utcnow()
        vote = await queries.create_simple_vote(
            db=db_session,
            title="Test Vote",
            vote_type="single_choice",
            start_time=now,
            end_time=now + timedelta(days=7),
            options={"options": ["A", "B"]},
            department_path="/united_states/utah/test/path"
        )

        assert vote.department_path == "/united_states/utah/test/path"

    @pytest.mark.asyncio
    async def test_create_vote_default_department_path(self, db_session):
        """Test creating vote with default department path"""
        now = datetime.utcnow()
        vote = await queries.create_simple_vote(
            db=db_session,
            title="Test Vote",
            vote_type="single_choice",
            start_time=now,
            end_time=now + timedelta(days=7),
            options={"options": ["A", "B"]}
            # department_path not provided, should use default
        )

        assert vote.department_path == "/"  # Default value


class TestGetVotesByStatus:
    """Test get_votes_by_status with new format"""

    @pytest.mark.asyncio
    async def test_get_scheduled_votes(self, db_session, sample_votes):
        """Test filtering votes by scheduled status"""
        votes = await queries.get_votes_by_status(
            db_session,
            models.VoteStatus.SCHEDULED
        )

        assert len(votes) >= 7  # All sample votes are scheduled
        for vote in votes:
            assert vote.lifecycle.status == models.VoteStatus.SCHEDULED


class TestGetVotesByDepartment:
    """Test get_votes_by_department with new format"""

    @pytest.mark.asyncio
    async def test_get_votes_by_department_brazil(self, db_session, sample_votes):
        """Test getting votes for Brazil region"""
        # Using the legacy function if it exists, or group prefix
        votes = await queries.get_votes_by_group_prefix(db_session, "/brazil")

        assert len(votes) >= 3
        for vote in votes:
            assert "/brazil" in vote.department_path

    @pytest.mark.asyncio
    async def test_get_votes_by_specific_category(self, db_session, sample_votes):
        """Test getting votes for specific category"""
        votes = await queries.get_votes_by_group_prefix(db_session, "/brazil/sports")

        assert len(votes) == 2  # football and basketball
        for vote in votes:
            assert vote.department_path.startswith("/brazil/sports")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
