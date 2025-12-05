"""
TVS Configuration - Manages node mapping for multi-node deployments.

This module provides configuration and utilities for routing votes to different
TVS nodes based on the first segment of the department_path (group path).

Example:
    department_path = "/brazil/sports/football"
    node_id = "brazil"
    node_url = "http://brazil.tvs.com:8090"
"""

import os
import json
from typing import Dict, Optional, List
import logging

logger = logging.getLogger(__name__)


class TVSNodeConfig:
    """Configuration for multi-node TVS deployment"""

    def __init__(self):
        """
        Initialize node configuration from environment variables or file.

        Environment variables:
            TVS_NODE_MAPPING_FILE: Path to JSON file with node mapping (preferred)
                Example file: {"brazil": "http://brazil.tvs.com:8090", ...}
            TVS_NODE_MAPPING: JSON dict mapping node_id -> node_url (alternative)
                Example: '{"brazil": "http://brazil.tvs.com:8090", "usa": "http://usa.tvs.com:8090"}'
            TVS_DEFAULT_NODE_URL: Fallback URL if node not found (default: TVS_API_URL)
            TVS_API_URL: Legacy single-node URL (used as default)
        """
        self.node_mapping: Dict[str, str] = {}

        # Option 1: Load from file (preferred)
        mapping_file = os.getenv('TVS_NODE_MAPPING_FILE')
        if mapping_file:
            try:
                with open(mapping_file, 'r') as f:
                    self.node_mapping = json.load(f)
                logger.info(f"Loaded TVS node mapping from file {mapping_file}: {list(self.node_mapping.keys())}")
            except FileNotFoundError:
                logger.error(f"TVS_NODE_MAPPING_FILE not found: {mapping_file}")
                self.node_mapping = {}
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse TVS_NODE_MAPPING_FILE {mapping_file}: {e}")
                self.node_mapping = {}
            except Exception as e:
                logger.error(f"Error loading TVS_NODE_MAPPING_FILE {mapping_file}: {e}")
                self.node_mapping = {}

        # Option 2: Load from environment variable (JSON string)
        elif os.getenv('TVS_NODE_MAPPING'):
            mapping_json = os.getenv('TVS_NODE_MAPPING')
            try:
                self.node_mapping = json.loads(mapping_json)
                logger.info(f"Loaded TVS node mapping from env var: {list(self.node_mapping.keys())}")
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse TVS_NODE_MAPPING: {e}")
                self.node_mapping = {}

        # Fallback: single node mode (backward compatibility)
        else:
            self.node_mapping = {}
            logger.info("No TVS_NODE_MAPPING_FILE or TVS_NODE_MAPPING found, using single-node mode")

        # Default node URL for fallback or single-node deployments
        self.default_node_url = os.getenv(
            'TVS_DEFAULT_NODE_URL',
            os.getenv('TVS_API_URL', 'http://localhost:8090')
        )

    def get_node_url(self, node_id: str) -> Optional[str]:
        """
        Get TVS node URL by node identifier.

        Args:
            node_id: Node identifier (e.g., 'brazil', 'usa', 'europe')

        Returns:
            Node URL if found, otherwise default_node_url
        """
        return self.node_mapping.get(node_id, self.default_node_url)

    def get_node_id_from_group(self, group_path: str) -> Optional[str]:
        """
        Extract node identifier from department path using @ separator.

        Format: <node_identifier>@<group_path>

        Args:
            group_path: Department path with @ separator (e.g., 'brazil@/sports/football')

        Returns:
            Node identifier (e.g., 'brazil' or 'united_states/utah') if valid, None otherwise

        Examples:
            >>> config.get_node_id_from_group('brazil@/sports/football')
            'brazil'
            >>> config.get_node_id_from_group('united_states/utah@/sports')
            'united_states/utah'
            >>> config.get_node_id_from_group('europe/france@/politics/election')
            'europe/france'
            >>> config.get_node_id_from_group('/old/format')  # No @ separator
            None
        """
        if not group_path:
            return None

        # Strict enforcement: must contain @ separator
        if '@' not in group_path:
            logger.error(f"Invalid department path format (missing @): {group_path}")
            return None

        # Split on @ separator
        parts = group_path.split('@', 1)
        if len(parts) != 2:
            logger.error(f"Invalid department path format: {group_path}")
            return None

        node_id = parts[0].strip()
        if not node_id:
            logger.error(f"Empty node identifier in: {group_path}")
            return None

        # If multi-node mapping exists, validate node_id is known
        if self.node_mapping:
            if node_id in self.node_mapping:
                return node_id
            else:
                logger.warning(f"Unknown node identifier: {node_id}")
                return None
        else:
            # Single-node mode: accept any node_id (will route to default)
            return node_id

    def get_group_path_only(self, department_path: str) -> Optional[str]:
        """
        Extract just the group part (after @) from department path.

        Args:
            department_path: Full department path (e.g., 'brazil@/sports/football')

        Returns:
            Group path part (e.g., '/sports/football') or None if invalid format

        Examples:
            >>> config.get_group_path_only('brazil@/sports/football')
            '/sports/football'
            >>> config.get_group_path_only('united_states/utah@/sports')
            '/sports'
        """
        if not department_path or '@' not in department_path:
            return None

        parts = department_path.split('@', 1)
        if len(parts) != 2:
            return None

        return parts[1]

    def validate_group_path(self, group_path: str) -> bool:
        """
        Validate department path format and node identifier.

        Args:
            group_path: Department path to validate (format: node@/path)

        Returns:
            True if valid, False otherwise

        Validation checks:
            1. Must contain @ separator
            2. Node part must not be empty
            3. Group part should start with / (optional but recommended)
            4. Node must exist in mapping (if multi-node mode)
        """
        if not group_path:
            return False

        # Must contain @ separator
        if '@' not in group_path:
            logger.error(f"Department path missing @ separator: {group_path}")
            return False

        parts = group_path.split('@', 1)
        if len(parts) != 2:
            return False

        node_id = parts[0].strip()
        group_part = parts[1]

        # Node identifier must not be empty
        if not node_id:
            logger.error(f"Empty node identifier in: {group_path}")
            return False

        # Optionally validate group part starts with /
        if group_part and not group_part.startswith('/'):
            logger.warning(f"Group part should start with /: {group_part}")
            # Don't fail, just warn

        # In single-node mode (no mapping), any node_id is valid
        if not self.node_mapping:
            return True

        # In multi-node mode, node must be in mapping
        if node_id not in self.node_mapping:
            logger.error(f"Unknown node identifier: {node_id}")
            return False

        return True

    def get_known_nodes(self) -> List[str]:
        """
        Get list of all known node identifiers.

        Returns:
            List of node identifiers (e.g., ['brazil', 'usa', 'europe'])
        """
        return list(self.node_mapping.keys())

    def is_multi_node_mode(self) -> bool:
        """
        Check if running in multi-node mode.

        Returns:
            True if TVS_NODE_MAPPING is configured, False for single-node mode
        """
        return len(self.node_mapping) > 0


# Singleton instance
_tvs_node_config = None


def get_tvs_node_config() -> TVSNodeConfig:
    """
    Get or create TVS node configuration singleton.

    Returns:
        TVSNodeConfig instance
    """
    global _tvs_node_config
    if _tvs_node_config is None:
        _tvs_node_config = TVSNodeConfig()
    return _tvs_node_config


def get_node_id_from_department_path(department_path: str) -> Optional[str]:
    """
    Convenience function to extract node ID from department_path.

    Args:
        department_path: Department/group path from Vote model

    Returns:
        Node identifier or None
    """
    config = get_tvs_node_config()
    return config.get_node_id_from_group(department_path)


def get_node_url_from_department_path(department_path: str) -> str:
    """
    Convenience function to get node URL from department_path.

    Args:
        department_path: Department/group path from Vote model

    Returns:
        Node URL (falls back to default if node not found)
    """
    config = get_tvs_node_config()
    node_id = config.get_node_id_from_group(department_path)

    if node_id:
        return config.get_node_url(node_id)
    else:
        return config.default_node_url
