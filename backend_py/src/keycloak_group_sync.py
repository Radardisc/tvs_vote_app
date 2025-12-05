"""
Keycloak Group Sync Library

Provides functionality to monitor config files and sync groups to Keycloak
when configuration changes are detected.

This module is used by the keycloak_sync_scheduler to automatically
keep Keycloak groups in sync with config file definitions.
"""

import json
import logging
from pathlib import Path
from typing import Dict, Set, List, Optional
from datetime import datetime

from src.kc_admin import KeycloakAdminClient

logger = logging.getLogger(__name__)


class ConfigFileMonitor:
    """
    Monitors config files for changes based on modification timestamps.

    Tracks the last modification time of each config file and detects
    when files have been added, modified, or removed.
    """

    def __init__(self, config_dir: Path):
        """
        Initialize the config file monitor.

        Args:
            config_dir: Path to directory containing config files
        """
        self.config_dir = Path(config_dir)
        self.file_timestamps: Dict[str, float] = {}

    def scan_files(self) -> Dict[str, float]:
        """
        Scan config directory and return current file timestamps.

        Returns:
            Dict mapping filename to modification timestamp
        """
        current_files = {}

        if not self.config_dir.exists():
            logger.warning(f"Config directory not found: {self.config_dir}")
            return current_files

        # Find all JSON files (excluding examples)
        for config_file in self.config_dir.glob("*.json"):
            if 'example' in config_file.name.lower():
                continue

            try:
                mtime = config_file.stat().st_mtime
                current_files[config_file.name] = mtime
            except Exception as e:
                logger.error(f"Error reading file {config_file.name}: {e}")

        return current_files

    def get_changed_files(self) -> List[str]:
        """
        Get list of files that have been added or modified since last scan.

        Returns:
            List of filenames that have changed
        """
        current_files = self.scan_files()
        changed = []

        for filename, mtime in current_files.items():
            # New file or modified file
            if filename not in self.file_timestamps or self.file_timestamps[filename] != mtime:
                changed.append(filename)
                logger.info(f"Detected change in config file: {filename}")

        # Update stored timestamps
        self.file_timestamps = current_files

        return changed

    def is_first_run(self) -> bool:
        """Check if this is the first time scanning files."""
        return len(self.file_timestamps) == 0

    def get_all_files(self) -> List[str]:
        """Get list of all current config files."""
        return list(self.scan_files().keys())


class GroupExtractor:
    """
    Extracts group definitions from config files.

    Reads JSON config files and extracts group paths from the
    'defaultGroups' field in the region section.
    """

    @staticmethod
    def load_config_file(config_path: Path) -> Optional[Dict]:
        """
        Load a single config file.

        Args:
            config_path: Path to config JSON file

        Returns:
            Parsed config dict or None if load failed
        """
        try:
            with open(config_path, 'r') as f:
                return json.load(f)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse {config_path.name}: {e}")
            return None
        except Exception as e:
            logger.error(f"Failed to load {config_path.name}: {e}")
            return None

    @staticmethod
    def extract_groups_from_config(config: Dict, filename: str) -> Set[str]:
        """
        Extract group paths from a single config.

        Args:
            config: Parsed config dictionary
            filename: Name of config file (for logging)

        Returns:
            Set of group paths found in config
        """
        groups = set()

        # Extract defaultGroups from region section
        region = config.get('region', {})
        default_groups = region.get('defaultGroups', [])

        if not default_groups:
            logger.debug(f"No defaultGroups found in {filename}")
            return groups

        # Extract group values
        for group in default_groups:
            if isinstance(group, dict) and 'value' in group:
                groups.add(group['value'])
            elif isinstance(group, str):
                groups.add(group)

        return groups

    @classmethod
    def extract_groups_from_files(cls, config_dir: Path, filenames: List[str]) -> Set[str]:
        """
        Extract all groups from specified config files.

        Args:
            config_dir: Directory containing config files
            filenames: List of config filenames to process

        Returns:
            Set of all unique group paths
        """
        all_groups = set()

        for filename in filenames:
            config_path = config_dir / filename
            config = cls.load_config_file(config_path)

            if config:
                groups = cls.extract_groups_from_config(config, filename)
                all_groups.update(groups)
                logger.debug(f"Extracted {len(groups)} groups from {filename}")

        return all_groups


class KeycloakGroupSyncer:
    """
    Syncs group definitions to Keycloak.

    Ensures that all groups defined in config files exist in Keycloak,
    creating them if necessary.
    """

    def __init__(self, admin_client: KeycloakAdminClient):
        """
        Initialize the syncer.

        Args:
            admin_client: Authenticated Keycloak admin client
        """
        self.admin_client = admin_client

    @staticmethod
    def normalize_group_path(group_path: str) -> str:
        """
        Normalize group path to Keycloak format (with single leading /).

        Args:
            group_path: Group path from config

        Returns:
            Normalized group path with single leading slash
        """
        path = group_path.strip()

        if not path:
            raise ValueError("Group path cannot be empty")

        # Remove leading slashes, then add exactly one
        path = path.lstrip('/')
        return f"/{path}"

    def sync_groups(self, group_paths: Set[str]) -> Dict[str, List[str]]:
        """
        Sync groups to Keycloak, creating any that don't exist.

        Args:
            group_paths: Set of group paths to ensure exist

        Returns:
            Dict with 'created', 'existing', and 'failed' lists
        """
        results = {
            'created': [],
            'existing': [],
            'failed': []
        }

        for group_path in sorted(group_paths):
            normalized_path = self.normalize_group_path(group_path)

            try:
                logger.debug(f"Ensuring group exists: {normalized_path}")
                group_id = self.admin_client._find_or_create_group(normalized_path)

                if group_id:
                    logger.info(f"✓ Group ready: {normalized_path}")
                    results['created'].append(normalized_path)
                else:
                    logger.warning(f"Failed to get group ID for: {normalized_path}")
                    results['failed'].append(normalized_path)

            except Exception as e:
                logger.error(f"✗ Failed to sync group {normalized_path}: {e}")
                results['failed'].append(normalized_path)

        return results


class ConfigGroupSyncManager:
    """
    High-level manager that coordinates file monitoring and Keycloak sync.

    This is the main entry point for the scheduler. It monitors config files
    and syncs groups to Keycloak when changes are detected.
    """

    def __init__(self, config_dir: Path, admin_client: KeycloakAdminClient):
        """
        Initialize the sync manager.

        Args:
            config_dir: Path to config directory
            admin_client: Keycloak admin client
        """
        self.monitor = ConfigFileMonitor(config_dir)
        self.extractor = GroupExtractor()
        self.syncer = KeycloakGroupSyncer(admin_client)
        self.config_dir = config_dir

    def sync_all_groups(self) -> Dict[str, any]:
        """
        Sync all groups from all config files.

        Returns:
            Dict with sync results and metadata
        """
        # Get all current files
        all_files = self.monitor.get_all_files()

        if not all_files:
            logger.warning("No config files found")
            return {'files_processed': 0, 'groups_synced': 0}

        # Extract all groups
        all_groups = self.extractor.extract_groups_from_files(self.config_dir, all_files)

        if not all_groups:
            logger.warning("No groups found in config files")
            return {'files_processed': len(all_files), 'groups_synced': 0}

        logger.info(f"Found {len(all_groups)} unique groups across {len(all_files)} files")

        # Sync to Keycloak
        results = self.syncer.sync_groups(all_groups)

        return {
            'files_processed': len(all_files),
            'groups_found': len(all_groups),
            'sync_results': results,
            'timestamp': datetime.now().isoformat()
        }

    def sync_if_changed(self) -> Optional[Dict[str, any]]:
        """
        Check for file changes and sync only if changes detected.

        On first run, syncs all groups.
        On subsequent runs, only syncs if files have changed.

        Returns:
            Sync results dict if sync occurred, None if no changes
        """
        is_first_run = self.monitor.is_first_run()
        changed_files = self.monitor.get_changed_files()

        if is_first_run:
            logger.info("First run: syncing all groups to Keycloak")
            return self.sync_all_groups()

        if not changed_files:
            logger.debug("No config file changes detected, skipping sync")
            return None

        logger.info(f"Config files changed: {', '.join(changed_files)}")
        logger.info("Syncing all groups to Keycloak")
        return self.sync_all_groups()
