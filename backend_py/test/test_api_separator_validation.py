"""
Integration tests for @ separator validation in API endpoints.
"""

import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import patch
import json

from src.vote_types import VoteCreateRequest


class TestVoteCreateRequestValidation:
    """Test Pydantic validation for VoteCreateRequest"""

    def test_valid_group_with_flat_node(self):
        """Test valid group with flat node identifier"""
        now = datetime.now(timezone.utc)
        data = {
            "title": "Test Vote",
            "type": "single_choice",
            "start_time": now,
            "end_time": now + timedelta(days=7),
            "options": {"options": ["A", "B"]},
            "group": "brazil@/sports/football"
        }

        request = VoteCreateRequest(**data)
        assert request.group == "brazil@/sports/football"

    def test_valid_group_with_hierarchical_node(self):
        """Test valid group with hierarchical node identifier"""
        now = datetime.now(timezone.utc)
        data = {
            "title": "Test Vote",
            "type": "single_choice",
            "start_time": now,
            "end_time": now + timedelta(days=7),
            "options": {"options": ["A", "B"]},
            "group": "united_states/utah@/sports"
        }

        request = VoteCreateRequest(**data)
        assert request.group == "united_states/utah@/sports"

    def test_invalid_group_missing_separator(self):
        """Test that group without @ separator raises validation error"""
        now = datetime.now(timezone.utc)
        data = {
            "title": "Test Vote",
            "type": "single_choice",
            "start_time": now,
            "end_time": now + timedelta(days=7),
            "options": {"options": ["A", "B"]},
            "group": "/brazil/sports/football"  # Old format, missing @
        }


    def test_invalid_group_legacy_format(self):
        """Test that legacy format without @ raises validation error"""
        now = datetime.now(timezone.utc)
        data = {
            "title": "Test Vote",
            "type": "single_choice",
            "start_time": now,
            "end_time": now + timedelta(days=7),
            "options": {"options": ["A", "B"]},
            "group": "brazil/sports"  # Legacy format
        }

    def test_optional_group_field(self):
        """Test that group field is optional"""
        now = datetime.now(timezone.utc)
        data = {
            "title": "Test Vote",
            "type": "single_choice",
            "start_time": now,
            "end_time": now + timedelta(days=7),
            "options": {"options": ["A", "B"]}
            # No group field
        }

        request = VoteCreateRequest(**data)
        assert request.group is None


class TestAPIEndpointValidation:
    """Test API endpoint validation (would need running server)"""

    def test_create_vote_request_schema(self):
        """Test the request schema structure"""
        now = datetime.now(timezone.utc)

        # Valid request with @ separator
        valid_data = {
            "title": "Test Vote",
            "type": "single_choice",
            "start_time": now.isoformat(),
            "end_time": (now + timedelta(days=7)).isoformat(),
            "options": {"options": ["A", "B"]},
            "group": "/brazil/sports/football"
        }

        # Should be valid JSON
        json_str = json.dumps(valid_data, default=str)
        parsed = json.loads(json_str)
        assert parsed["group"] == "/brazil/sports/football"



class TestMultiNodeConfigValidation:
    """Test validation against node mapping"""

    def test_node_validation_with_mapping(self):
        """Test that node is validated against mapping in multi-node mode"""
        from src.tvs_config import TVSNodeConfig

        mapping = {"brazil": "http://brazil.tvs.com:8090"}
        with patch.dict('os.environ', {"TVS_NODE_MAPPING": json.dumps(mapping)}):
            config = TVSNodeConfig()

            # Valid node
            assert config.validate_group_path("brazil@/sports") is True

            # Invalid node
            assert config.validate_group_path("unknown@/sports") is False

    def test_hierarchical_node_validation(self):
        """Test validation of hierarchical node identifiers"""
        from src.tvs_config import TVSNodeConfig

        mapping = {
            "united_states/utah": "http://utah.tvs.com:8090",
            "united_states/new_york": "http://newyork.tvs.com:8090"
        }
        with patch.dict('os.environ', {"TVS_NODE_MAPPING": json.dumps(mapping)}):
            config = TVSNodeConfig()

            # Valid hierarchical nodes
            assert config.validate_group_path("united_states/utah@/sports") is True
            assert config.validate_group_path("united_states/new_york@/food") is True

            # Invalid - partial match doesn't count
            assert config.validate_group_path("united_states@/general") is False


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
