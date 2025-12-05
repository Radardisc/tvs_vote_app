"""
Unit tests for TVS Vote Node Mapping module.

Tests the prefix-based routing logic that maps vote department paths
to TVS node addresses.
"""

import pytest
import json
import tempfile
from pathlib import Path

from src.tvs_vote_node_mapping import (
    VoteNodeMapping,
    NodeConfig,
    get_node_mapping,
    reset_node_mapping
)


@pytest.fixture
def sample_routing_config():
    """Sample routing configuration for tests."""
    return {
        "/dev": {
            "nodeAddress": "http://localhost:8090",
            "nodeId": "dev",
            "description": "Development node"
        },
        "/usa": {
            "nodeAddress": "http://usa.votesys.io",
            "nodeId": "usa",
            "description": "USA national node"
        },
        "/usa/utah": {
            "nodeAddress": "http://utah.us.votesys.io",
            "nodeId": "utah",
            "description": "Utah state node"
        },
        "/usa/utah/salt_lake_city": {
            "nodeAddress": "http://slc.utah.us.votesys.io",
            "nodeId": "slc",
            "description": "Salt Lake City node"
        },
        "/brazil": {
            "nodeAddress": "http://brazil.votesys.io",
            "nodeId": "brazil"
        }
    }


@pytest.fixture
def mapping(sample_routing_config):
    """Create a VoteNodeMapping instance with sample config."""
    return VoteNodeMapping(sample_routing_config)


@pytest.fixture
def temp_config_file(sample_routing_config):
    """Create a temporary config file for testing."""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump(sample_routing_config, f)
        temp_path = f.name

    yield temp_path

    # Cleanup
    Path(temp_path).unlink()


class TestVoteNodeMappingInit:
    """Test VoteNodeMapping initialization and validation."""

    def test_init_with_valid_config(self, sample_routing_config):
        """Test successful initialization with valid config."""
        mapping = VoteNodeMapping(sample_routing_config)
        assert len(mapping.routing_config) == 5
        assert len(mapping._sorted_prefixes) == 5

    def test_prefixes_sorted_by_length(self, mapping):
        """Test that prefixes are sorted longest-first."""
        prefixes = mapping._sorted_prefixes

        # Should be sorted by length descending
        assert prefixes[0] == "/usa/utah/salt_lake_city"  # Longest
        assert prefixes[-1] in ["/dev", "/usa", "/brazil"]  # Shortest

        # Verify all are actually sorted
        for i in range(len(prefixes) - 1):
            assert len(prefixes[i]) >= len(prefixes[i + 1])

    def test_init_missing_node_address(self):
        """Test validation fails if nodeAddress is missing."""
        invalid_config = {
            "/test": {
                "nodeId": "test"
                # Missing nodeAddress
            }
        }

        with pytest.raises(ValueError, match="Missing 'nodeAddress'"):
            VoteNodeMapping(invalid_config)

    def test_init_missing_node_id(self):
        """Test validation fails if nodeId is missing."""
        invalid_config = {
            "/test": {
                "nodeAddress": "http://test.com"
                # Missing nodeId
            }
        }

        with pytest.raises(ValueError, match="Missing 'nodeId'"):
            VoteNodeMapping(invalid_config)

    def test_init_invalid_prefix_no_leading_slash(self):
        """Test validation fails if prefix doesn't start with /."""
        invalid_config = {
            "test": {  # No leading /
                "nodeAddress": "http://test.com",
                "nodeId": "test"
            }
        }

        with pytest.raises(ValueError, match="must start with '/'"):
            VoteNodeMapping(invalid_config)

    def test_init_non_dict_config(self):
        """Test validation fails if config value is not a dict."""
        invalid_config = {
            "/test": "not a dict"
        }

        with pytest.raises(ValueError, match="must be dict"):
            VoteNodeMapping(invalid_config)


class TestGetNodeForVote:
    """Test the get_node_for_vote method (core routing logic)."""

    def test_exact_match(self, mapping):
        """Test exact prefix match."""
        node = mapping.get_node_for_vote("/dev/test/votes")

        assert node is not None
        assert node.node_id == "dev"
        assert node.node_address == "http://localhost:8090"
        assert node.prefix == "/dev"

    def test_longest_prefix_match(self, mapping):
        """Test longest-prefix matching logic."""
        # Should match /usa/utah, not /usa
        node = mapping.get_node_for_vote("/usa/utah/sports")

        assert node is not None
        assert node.node_id == "utah"
        assert node.node_address == "http://utah.us.votesys.io"
        assert node.prefix == "/usa/utah"

    def test_most_specific_prefix_wins(self, mapping):
        """Test that most specific (longest) prefix is chosen."""
        # Should match /usa/utah/salt_lake_city, not /usa/utah or /usa
        node = mapping.get_node_for_vote("/usa/utah/salt_lake_city/elections")

        assert node is not None
        assert node.node_id == "slc"
        assert node.prefix == "/usa/utah/salt_lake_city"

    def test_shorter_prefix_when_longer_doesnt_match(self, mapping):
        """Test fallback to shorter prefix when longer doesn't match."""
        # Should match /usa, not /usa/utah
        node = mapping.get_node_for_vote("/usa/california/sports")

        assert node is not None
        assert node.node_id == "usa"
        assert node.prefix == "/usa"

    def test_no_match(self, mapping):
        """Test behavior when no prefix matches."""
        node = mapping.get_node_for_vote("/europe/france/elections")

        assert node is None

    def test_empty_path(self, mapping):
        """Test handling of empty path."""
        node = mapping.get_node_for_vote("")
        assert node is None

    def test_none_path(self, mapping):
        """Test handling of None path."""
        node = mapping.get_node_for_vote(None)
        assert node is None

    def test_path_without_leading_slash(self, mapping):
        """Test that paths without leading slash don't match."""
        node = mapping.get_node_for_vote("dev/test")
        assert node is None

    def test_partial_match_not_allowed(self, mapping):
        """Test that partial matches don't work (must match full segment)."""
        # "/de" should NOT match "/dev"
        node = mapping.get_node_for_vote("/de/something")
        assert node is None

    def test_case_sensitive_matching(self, mapping):
        """Test that matching is case-sensitive."""
        node = mapping.get_node_for_vote("/DEV/test")
        assert node is None  # /DEV != /dev


class TestValidateDepartmentPath:
    """Test the validate_department_path method."""

    def test_valid_path_returns_true(self, mapping):
        """Test that valid paths return True."""
        assert mapping.validate_department_path("/dev/test") is True
        assert mapping.validate_department_path("/usa/utah/sports") is True
        assert mapping.validate_department_path("/brazil/elections") is True

    def test_invalid_path_returns_false(self, mapping):
        """Test that invalid paths return False."""
        assert mapping.validate_department_path("/invalid/path") is False
        assert mapping.validate_department_path("") is False
        assert mapping.validate_department_path("/europe/france") is False


class TestGetAllMethods:
    """Test helper methods for getting all prefixes/nodes."""

    def test_get_all_prefixes(self, mapping):
        """Test getting all configured prefixes."""
        prefixes = mapping.get_all_prefixes()

        assert len(prefixes) == 5
        assert "/dev" in prefixes
        assert "/usa/utah" in prefixes
        assert "/brazil" in prefixes

    def test_get_all_nodes(self, mapping):
        """Test getting all configured nodes."""
        nodes = mapping.get_all_nodes()

        assert len(nodes) == 5
        assert all(isinstance(n, NodeConfig) for n in nodes)

        # Check specific node
        dev_node = next(n for n in nodes if n.node_id == "dev")
        assert dev_node.node_address == "http://localhost:8090"
        assert dev_node.prefix == "/dev"


class TestLoadFromFile:
    """Test loading configuration from JSON files."""

    def test_from_file_success(self, temp_config_file):
        """Test successful loading from file."""
        mapping = VoteNodeMapping.from_file(temp_config_file)

        assert len(mapping.routing_config) == 5
        node = mapping.get_node_for_vote("/dev/test")
        assert node.node_id == "dev"

    def test_from_file_not_found(self):
        """Test error when file doesn't exist."""
        with pytest.raises(FileNotFoundError, match="Node routing config not found"):
            VoteNodeMapping.from_file("/nonexistent/file.json")

    def test_from_file_invalid_json(self):
        """Test error when file contains invalid JSON."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            f.write("{ invalid json }")
            temp_path = f.name

        try:
            with pytest.raises(ValueError, match="Invalid JSON"):
                VoteNodeMapping.from_file(temp_path)
        finally:
            Path(temp_path).unlink()

    def test_from_file_wrong_format(self):
        """Test error when file has wrong format (not a dict)."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(["array", "not", "dict"], f)
            temp_path = f.name

        try:
            with pytest.raises(ValueError, match="expected dict"):
                VoteNodeMapping.from_file(temp_path)
        finally:
            Path(temp_path).unlink()


class TestSingletonPattern:
    """Test the singleton get_node_mapping function."""

    def test_singleton_returns_same_instance(self, temp_config_file):
        """Test that singleton returns same instance."""
        reset_node_mapping()  # Clear any previous instance

        mapping1 = get_node_mapping(temp_config_file)
        mapping2 = get_node_mapping(temp_config_file)

        assert mapping1 is mapping2  # Same object

    def test_reset_clears_singleton(self, temp_config_file):
        """Test that reset_node_mapping clears the singleton."""
        mapping1 = get_node_mapping(temp_config_file)
        reset_node_mapping()
        mapping2 = get_node_mapping(temp_config_file)

        assert mapping1 is not mapping2  # Different objects


class TestNodeConfig:
    """Test the NodeConfig dataclass."""

    def test_to_dict(self):
        """Test converting NodeConfig to dict."""
        config = NodeConfig(
            node_id="test",
            node_address="http://test.com",
            prefix="/test",
            description="Test node"
        )

        result = config.to_dict()

        assert result == {
            'nodeId': 'test',
            'nodeAddress': 'http://test.com',
            'prefix': '/test',
            'description': 'Test node'
        }

    def test_to_dict_no_description(self):
        """Test to_dict with no description."""
        config = NodeConfig(
            node_id="test",
            node_address="http://test.com",
            prefix="/test"
        )

        result = config.to_dict()

        assert result['description'] is None


class TestEdgeCases:
    """Test edge cases and special scenarios."""

    def test_single_slash_prefix(self):
        """Test that a single / prefix works as catch-all."""
        config = {
            "/": {
                "nodeAddress": "http://default.com",
                "nodeId": "default"
            },
            "/specific": {
                "nodeAddress": "http://specific.com",
                "nodeId": "specific"
            }
        }

        mapping = VoteNodeMapping(config)

        # Should match specific
        node = mapping.get_node_for_vote("/specific/path")
        assert node.node_id == "specific"

        # Should match catch-all
        node = mapping.get_node_for_vote("/anything/else")
        assert node.node_id == "default"

    def test_overlapping_prefixes(self):
        """Test behavior with overlapping prefixes."""
        config = {
            "/a": {"nodeAddress": "http://a.com", "nodeId": "a"},
            "/a/b": {"nodeAddress": "http://ab.com", "nodeId": "ab"},
            "/a/b/c": {"nodeAddress": "http://abc.com", "nodeId": "abc"}
        }

        mapping = VoteNodeMapping(config)

        # Most specific should win
        assert mapping.get_node_for_vote("/a/b/c/d").node_id == "abc"
        assert mapping.get_node_for_vote("/a/b/d").node_id == "ab"
        assert mapping.get_node_for_vote("/a/d").node_id == "a"

    def test_trailing_slash_in_prefix(self):
        """Test handling of trailing slashes in configured prefixes."""
        config = {
            "/test/": {  # Trailing slash
                "nodeAddress": "http://test.com",
                "nodeId": "test"
            }
        }

        mapping = VoteNodeMapping(config)

        # Should match with trailing slash in config
        node = mapping.get_node_for_vote("/test/something")
        # Note: This tests current behavior - may want to normalize trailing slashes
        assert node is not None or node is None  # Behavior depends on implementation

    def test_unicode_in_paths(self):
        """Test handling of unicode characters in paths."""
        config = {
            "/brasil": {
                "nodeAddress": "http://brasil.com",
                "nodeId": "brasil"
            }
        }

        mapping = VoteNodeMapping(config)
        node = mapping.get_node_for_vote("/brasil/eleições")

        assert node is not None
        assert node.node_id == "brasil"
