"""
TVS Vote Node Mapping

Maps vote department paths to TVS node addresses using prefix-based routing.

This module loads a routing configuration that maps group path prefixes to
specific TVS node addresses, enabling distributed vote execution across
multiple nodes.

Example routing config (node_routing.json):
{
  "/dev": {
    "nodeAddress": "http://localhost:8090",
    "nodeId": "dev",
    "description": "Development node"
  },
  "/usa/utah": {
    "nodeAddress": "http://utah.us.votesys.io",
    "nodeId": "utah",
    "description": "Utah state node"
  }
}

Usage:
    >>> mapping = VoteNodeMapping.from_file('node_routing.json')
    >>> node = mapping.get_node_for_vote('/usa/utah/sports')
    >>> print(node['nodeAddress'])
    'http://utah.us.votesys.io'
"""

import json
import logging
from pathlib import Path
from typing import Dict, Optional, List
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class NodeConfig:
    """Configuration for a TVS node."""
    node_id: str
    node_address: str
    prefix: str
    description: Optional[str] = None

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            'nodeId': self.node_id,
            'nodeAddress': self.node_address,
            'prefix': self.prefix,
            'description': self.description
        }


class VoteNodeMapping:
    """
    Maps vote department paths to TVS nodes using longest-prefix matching.

    This class loads a routing configuration file that defines which node
    should handle votes for specific group path prefixes.
    """

    def __init__(self, routing_config: Dict[str, dict]):
        """
        Initialize with routing configuration.

        Args:
            routing_config: Dict mapping prefixes to node configs
                {
                    "/prefix": {
                        "nodeAddress": "http://...",
                        "nodeId": "id",
                        "description": "..."
                    }
                }
        """
        self.routing_config = routing_config
        self._validate_config()

        # Pre-sort prefixes by length (longest first) for efficient matching
        self._sorted_prefixes = sorted(
            routing_config.keys(),
            key=len,
            reverse=True
        )

        logger.info(f"Loaded {len(self.routing_config)} node routing rules")
        for prefix in self._sorted_prefixes:
            config = routing_config[prefix]
            logger.debug(
                f"  {prefix} -> {config.get('nodeId')} "
                f"({config.get('nodeAddress')})"
            )

    def _validate_config(self):
        """Validate routing configuration format."""
        for prefix, config in self.routing_config.items():
            if not isinstance(config, dict):
                raise ValueError(f"Invalid config for prefix '{prefix}': must be dict")

            if 'nodeAddress' not in config:
                raise ValueError(f"Missing 'nodeAddress' for prefix '{prefix}'")

            if 'nodeId' not in config:
                raise ValueError(f"Missing 'nodeId' for prefix '{prefix}'")

            # Validate prefix format
            if not prefix.startswith('/'):
                raise ValueError(
                    f"Invalid prefix '{prefix}': must start with '/'"
                )

    def get_node_for_vote(self, department_path: str) -> Optional[NodeConfig]:
        """
        Get the node configuration for a vote's department path.

        Uses longest-prefix matching to find the most specific node.

        Args:
            department_path: Vote department path (e.g., "/usa/utah/sports")

        Returns:
            NodeConfig if a matching prefix is found, None otherwise

        Examples:
            >>> mapping.get_node_for_vote('/usa/utah/sports')
            NodeConfig(node_id='utah', node_address='http://utah...', prefix='/usa/utah')

            >>> mapping.get_node_for_vote('/usa/california/sports')
            NodeConfig(node_id='usa', node_address='http://usa...', prefix='/usa')
        """
        if not department_path:
            logger.warning("Empty department_path provided")
            return None

        # Find longest matching prefix
        for prefix in self._sorted_prefixes:
            if department_path.startswith(prefix):
                config = self.routing_config[prefix]

                logger.debug(
                    f"Matched '{department_path}' to prefix '{prefix}' "
                    f"-> node '{config['nodeId']}'"
                )

                return NodeConfig(
                    node_id=config['nodeId'],
                    node_address=config['nodeAddress'],
                    prefix=prefix,
                    description=config.get('description')
                )

        logger.warning(
            f"No matching prefix found for department_path: {department_path}"
        )
        return None

    def get_all_prefixes(self) -> List[str]:
        """Get all configured prefixes."""
        return list(self._sorted_prefixes)

    def get_all_nodes(self) -> List[NodeConfig]:
        """Get all configured nodes."""
        return [
            NodeConfig(
                node_id=config['nodeId'],
                node_address=config['nodeAddress'],
                prefix=prefix,
                description=config.get('description')
            )
            for prefix, config in self.routing_config.items()
        ]

    def validate_department_path(self, department_path: str) -> bool:
        """
        Check if a department path has a valid node mapping.

        Args:
            department_path: Path to validate

        Returns:
            True if path matches a configured prefix, False otherwise
        """
        return self.get_node_for_vote(department_path) is not None

    @classmethod
    def from_file(cls, config_path: str) -> 'VoteNodeMapping':
        """
        Load routing configuration from JSON file.

        Args:
            config_path: Path to routing config JSON file

        Returns:
            VoteNodeMapping instance

        Raises:
            FileNotFoundError: If config file doesn't exist
            ValueError: If config file is invalid JSON or format is wrong
        """
        path = Path(config_path)

        if not path.exists():
            raise FileNotFoundError(
                f"Node routing config not found: {config_path}\n"
                f"Create this file with prefix to node mappings."
            )

        logger.info(f"Loading node routing config from: {config_path}")

        try:
            with open(path, 'r') as f:
                config = json.load(f)
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON in {config_path}: {e}")

        if not isinstance(config, dict):
            raise ValueError(
                f"Invalid routing config format: expected dict, got {type(config)}"
            )

        return cls(config)

    @classmethod
    def from_env_file(cls, env_file: str = '.env.local') -> 'VoteNodeMapping':
        """
        Load routing configuration using path from environment variable.

        Looks for NODE_ROUTING_CONFIG_PATH in the environment file.
        Falls back to 'node_routing.json' in the backend directory.

        Args:
            env_file: Path to .env file

        Returns:
            VoteNodeMapping instance
        """
        import os
        from dotenv import load_dotenv

        # Load environment
        load_dotenv(env_file, override=True)

        # Get config path from env or use default
        config_path = os.getenv(
            'NODE_ROUTING_CONFIG_PATH',
            'node_routing.json'
        )

        return cls.from_file(config_path)


# Singleton instance
_mapping_instance: Optional[VoteNodeMapping] = None


def get_node_mapping(config_path: Optional[str] = None) -> VoteNodeMapping:
    """
    Get or create singleton VoteNodeMapping instance.

    Args:
        config_path: Path to routing config (uses default if None)

    Returns:
        VoteNodeMapping instance
    """
    global _mapping_instance

    if _mapping_instance is None:
        if config_path:
            _mapping_instance = VoteNodeMapping.from_file(config_path)
        else:
            _mapping_instance = VoteNodeMapping.from_env_file()

    return _mapping_instance


def reset_node_mapping():
    """Reset singleton instance (useful for testing)."""
    global _mapping_instance
    _mapping_instance = None
