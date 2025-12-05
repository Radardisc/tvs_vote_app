#!/usr/bin/env python3
"""
Sync Groups to Keycloak

This script reads all config files and ensures that all groups defined in
the 'defaultGroups' field are created in Keycloak.

Usage:
    python bin/sync_groups_to_keycloak.py [--env .env.local] [--dry-run]

Options:
    --env PATH      Path to environment file (default: .env.local)
    --dry-run       Show what would be created without actually creating
"""

import os
import sys
import json
import argparse
import logging
from pathlib import Path
from typing import List, Dict, Set

# Add parent directory to path so we can import src modules
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.kc_admin import KeycloakAdminClient

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def load_config_files(config_dir: Path) -> List[Dict]:
    """
    Load all config JSON files from the config directory.

    Args:
        config_dir: Path to config directory

    Returns:
        List of config dictionaries
    """
    configs = []

    if not config_dir.exists():
        logger.error(f"Config directory not found: {config_dir}")
        return configs

    # Find all JSON files in config directory
    for config_file in config_dir.glob("*.json"):
        # Skip example files
        if 'example' in config_file.name.lower():
            logger.info(f"Skipping example file: {config_file.name}")
            continue

        try:
            with open(config_file, 'r') as f:
                config = json.load(f)
                configs.append({
                    'file': config_file.name,
                    'config': config
                })
                logger.info(f"Loaded config: {config_file.name}")
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse {config_file.name}: {e}")
        except Exception as e:
            logger.error(f"Failed to load {config_file.name}: {e}")

    return configs


def extract_groups_from_configs(configs: List[Dict]) -> Set[str]:
    """
    Extract all unique group paths from config files.

    Args:
        configs: List of config dictionaries

    Returns:
        Set of group paths (e.g., "dev@/test/votes")
    """
    all_groups = set()

    for config_data in configs:
        config = config_data['config']
        config_file = config_data['file']

        # Extract defaultGroups from region section
        region = config.get('region', {})
        default_groups = region.get('defaultGroups', [])

        if not default_groups:
            logger.warning(f"No defaultGroups found in {config_file}")
            continue

        # Extract group values
        for group in default_groups:
            if isinstance(group, dict) and 'value' in group:
                group_path = group['value']
                all_groups.add(group_path)
                logger.debug(f"Found group in {config_file}: {group_path}")
            elif isinstance(group, str):
                # Support simple string format too
                all_groups.add(group)
                logger.debug(f"Found group in {config_file}: {group}")

    return all_groups


def normalize_group_path(group_path: str) -> str:
    """
    Normalize group path to Keycloak format (with single leading /).

    Config files should have: "/dev@/test/votes"
    Keycloak expects: "/dev@/test/votes"

    Args:
        group_path: Group path from config

    Returns:
        Normalized group path with single leading slash
    """
    # Strip whitespace
    path = group_path.strip()

    if not path:
        raise ValueError("Group path cannot be empty")

    # Remove any leading slashes, then add exactly one
    path = path.lstrip('/')

    # Ensure single leading slash
    normalized = f"/{path}"

    logger.debug(f"Normalized '{group_path}' -> '{normalized}'")
    return normalized


def sync_groups_to_keycloak(
    admin_client: KeycloakAdminClient,
    group_paths: Set[str],
    dry_run: bool = False
) -> Dict[str, List[str]]:
    """
    Sync groups to Keycloak, creating any that don't exist.

    Args:
        admin_client: Keycloak admin client
        group_paths: Set of group paths to ensure exist
        dry_run: If True, don't actually create groups

    Returns:
        Dict with 'created', 'existing', and 'failed' lists
    """
    results = {
        'created': [],
        'existing': [],
        'failed': []
    }

    for group_path in sorted(group_paths):
        normalized_path = normalize_group_path(group_path)

        try:
            if dry_run:
                logger.info(f"[DRY RUN] Would ensure group exists: {normalized_path}")
                results['existing'].append(normalized_path)
            else:
                # This will find or create the group
                logger.info(f"Ensuring group exists: {normalized_path}")
                group_id = admin_client._find_or_create_group(normalized_path)

                if group_id:
                    # Check if it was just created or already existed
                    # (we could track this better, but for now assume success)
                    logger.info(f"✓ Group ready: {normalized_path} (ID: {group_id})")
                    results['created'].append(normalized_path)
                else:
                    logger.warning(f"Failed to get group ID for: {normalized_path}")
                    results['failed'].append(normalized_path)

        except Exception as e:
            logger.error(f"✗ Failed to create group {normalized_path}: {e}")
            results['failed'].append(normalized_path)

    return results


def main():
    """Main script entry point."""
    parser = argparse.ArgumentParser(
        description='Sync groups from config files to Keycloak'
    )
    parser.add_argument(
        '--env',
        default='.env.local',
        help='Path to environment file (default: .env.local)'
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Show what would be created without actually creating'
    )
    parser.add_argument(
        '--verbose',
        '-v',
        action='store_true',
        help='Enable verbose logging'
    )

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # Resolve paths
    script_dir = Path(__file__).parent
    backend_dir = script_dir.parent
    config_dir = backend_dir / 'config'
    env_file = backend_dir / args.env

    logger.info("=" * 60)
    logger.info("Group Sync to Keycloak")
    logger.info("=" * 60)
    logger.info(f"Config directory: {config_dir}")
    logger.info(f"Environment file: {env_file}")
    logger.info(f"Dry run: {args.dry_run}")
    logger.info("")

    # Check environment file exists
    if not env_file.exists():
        logger.error(f"Environment file not found: {env_file}")
        logger.error("Please create it or specify --env with correct path")
        sys.exit(1)

    # Load all config files
    logger.info("Loading config files...")
    configs = load_config_files(config_dir)

    if not configs:
        logger.error("No config files found!")
        sys.exit(1)

    logger.info(f"Loaded {len(configs)} config file(s)")
    logger.info("")

    # Extract all group paths
    logger.info("Extracting group paths...")
    group_paths = extract_groups_from_configs(configs)

    if not group_paths:
        logger.warning("No groups found in config files!")
        sys.exit(0)

    logger.info(f"Found {len(group_paths)} unique group(s):")
    for group_path in sorted(group_paths):
        logger.info(f"  - {group_path}")
    logger.info("")

    # Initialize Keycloak admin client
    logger.info("Connecting to Keycloak...")
    try:
        admin_client = KeycloakAdminClient.from_env(str(env_file))
        logger.info("✓ Connected to Keycloak")
        logger.info("")
    except Exception as e:
        logger.error(f"Failed to connect to Keycloak: {e}")
        logger.error("Make sure service account is configured with proper roles:")
        logger.error("  - manage-users (realm-management)")
        logger.error("  - view-users (realm-management)")
        logger.error("  - manage-account (account)")
        sys.exit(1)

    # Sync groups
    logger.info("Syncing groups to Keycloak...")
    logger.info("")

    results = sync_groups_to_keycloak(admin_client, group_paths, dry_run=args.dry_run)

    # Print summary
    logger.info("")
    logger.info("=" * 60)
    logger.info("Summary")
    logger.info("=" * 60)

    if args.dry_run:
        logger.info(f"Groups that would be processed: {len(results['existing'])}")
    else:
        logger.info(f"Groups created/verified: {len(results['created'])}")
        if results['failed']:
            logger.error(f"Failed groups: {len(results['failed'])}")
            for group_path in results['failed']:
                logger.error(f"  - {group_path}")

    logger.info("")
    logger.info("Done!")

    # Exit with error code if any failed
    if results['failed']:
        sys.exit(1)


if __name__ == '__main__':
    main()
