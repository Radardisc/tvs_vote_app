#!/usr/bin/env python3
"""
List Keycloak Groups

This script lists all groups in Keycloak, showing their hierarchical structure.

Usage:
    python bin/list_keycloak_groups.py [--env .env.local] [--flat] [--filter REGEX]

Options:
    --env PATH      Path to environment file (default: .env.local)
    --flat          Show flat list instead of hierarchical tree
    --filter REGEX  Only show groups matching regex pattern (matches against path)
    --verbose       Enable verbose logging
"""

import os
import sys
import re
import argparse
import logging
from pathlib import Path
from typing import List, Dict, Optional

# Add parent directory to path so we can import src modules
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.kc_admin import KeycloakAdminClient

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def get_group_children(admin_client: KeycloakAdminClient, group_id: str) -> List[Dict]:
    """
    Get children of a specific group.

    Args:
        admin_client: Keycloak admin client
        group_id: Parent group ID

    Returns:
        List of child group dictionaries
    """
    url = f"{admin_client.server_url}/admin/realms/{admin_client.realm}/groups/{group_id}/children"

    try:
        response = admin_client._make_request('GET', url, params={'briefRepresentation': 'false'})
        return response.json()
    except Exception as e:
        logger.error(f"Failed to get children for group {group_id}: {e}")
        return []


def get_all_groups(admin_client: KeycloakAdminClient, fetch_children: bool = True) -> List[Dict]:
    """
    Get all groups from Keycloak with full hierarchy.

    Args:
        admin_client: Keycloak admin client
        fetch_children: If True, recursively fetch all subgroups

    Returns:
        List of group dictionaries with subGroups populated
    """
    url = f"{admin_client.server_url}/admin/realms/{admin_client.realm}/groups"

    try:
        # Get top-level groups
        response = admin_client._make_request('GET', url, params={'briefRepresentation': 'false'})
        groups = response.json()

        logger.debug(f"Retrieved {len(groups)} top-level groups")

        # Recursively fetch children for each group
        if fetch_children:
            for group in groups:
                _populate_subgroups(admin_client, group)

        return groups
    except Exception as e:
        logger.error(f"Failed to get groups: {e}")
        raise


def _populate_subgroups(admin_client: KeycloakAdminClient, group: Dict):
    """
    Recursively populate subgroups for a group.

    Args:
        admin_client: Keycloak admin client
        group: Group dictionary to populate
    """
    group_id = group.get('id')
    if not group_id:
        return

    # Fetch children
    children = get_group_children(admin_client, group_id)

    if children:
        logger.debug(f"  {group.get('name')} has {len(children)} subgroups")
        group['subGroups'] = children

        # Recursively populate children's subgroups
        for child in children:
            _populate_subgroups(admin_client, child)


def flatten_groups(groups: List[Dict]) -> List[Dict]:
    """
    Flatten hierarchical groups into a flat list.

    Args:
        groups: List of group dictionaries (may have subGroups)

    Returns:
        Flat list of groups with path, name, and id
    """
    flat_list = []

    def process_group(group, parent_path=''):
        path = group.get('path', f"{parent_path}/{group.get('name', '')}")
        flat_list.append({
            'path': path,
            'name': group.get('name', ''),
            'id': group.get('id', '')
        })

        # Process subgroups
        if 'subGroups' in group and group['subGroups']:
            for subgroup in group['subGroups']:
                process_group(subgroup, path)

    for group in groups:
        process_group(group)

    return flat_list


def filter_groups(groups: List[Dict], pattern: Optional[str] = None) -> List[Dict]:
    """
    Filter groups by regex pattern matching against path.

    For hierarchical groups, this filters recursively and maintains structure.

    Args:
        groups: List of group dictionaries
        pattern: Regex pattern to match against group path (None = no filtering)

    Returns:
        Filtered list of groups
    """
    if not pattern:
        return groups

    try:
        regex = re.compile(pattern)
    except re.error as e:
        logger.error(f"Invalid regex pattern: {e}")
        return groups

    filtered = []

    for group in groups:
        path = group.get('path', '')

        # Check if this group matches
        matches = regex.search(path)

        # Filter subgroups recursively
        filtered_subgroups = []
        if 'subGroups' in group and group['subGroups']:
            filtered_subgroups = filter_groups(group['subGroups'], pattern)

        # Include group if it matches OR if any subgroup matches
        if matches or filtered_subgroups:
            group_copy = group.copy()
            if filtered_subgroups:
                group_copy['subGroups'] = filtered_subgroups
            filtered.append(group_copy)

    return filtered


def print_groups_tree(groups: List[Dict], indent: int = 0):
    """
    Print groups in a hierarchical tree structure.

    Args:
        groups: List of group dictionaries
        indent: Current indentation level
    """
    for group in groups:
        name = group.get('name', '(unnamed)')
        group_id = group.get('id', '')
        path = group.get('path', '')

        prefix = "  " * indent + ("└─ " if indent > 0 else "")
        print(f"{prefix}{name}")
        print(f"{' ' * len(prefix)}  Path: {path}")
        print(f"{' ' * len(prefix)}  ID: {group_id}")

        # Print subgroups
        if 'subGroups' in group and group['subGroups']:
            print_groups_tree(group['subGroups'], indent + 1)

        # Add blank line between top-level groups
        if indent == 0:
            print()


def print_groups_flat(groups: List[Dict]):
    """
    Print groups in a flat list format.

    Args:
        groups: List of group dictionaries
    """
    flat_groups = flatten_groups(groups)

    # Sort by path for easier reading
    flat_groups.sort(key=lambda g: g['path'])

    # Find max path length for alignment
    max_path_len = max((len(g['path']) for g in flat_groups), default=0)

    print(f"{'Path'.ljust(max_path_len + 2)} ID")
    print("=" * (max_path_len + 40))

    for group in flat_groups:
        path = group['path'].ljust(max_path_len + 2)
        group_id = group['id']
        print(f"{path} {group_id}")


def main():
    """Main script entry point."""
    parser = argparse.ArgumentParser(
        description='List all groups in Keycloak'
    )
    parser.add_argument(
        '--env',
        default='.env.local',
        help='Path to environment file (default: .env.local)'
    )
    parser.add_argument(
        '--flat',
        action='store_true',
        help='Show flat list instead of hierarchical tree'
    )
    parser.add_argument(
        '--filter',
        type=str,
        help='Filter groups by regex pattern (matches against path)'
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
    env_file = backend_dir / args.env

    logger.info("=" * 60)
    logger.info("Keycloak Groups Listing")
    logger.info("=" * 60)
    logger.info(f"Environment file: {env_file}")
    logger.info("")

    # Check environment file exists
    if not env_file.exists():
        logger.error(f"Environment file not found: {env_file}")
        logger.error("Please create it or specify --env with correct path")
        sys.exit(1)

    # Initialize Keycloak admin client
    logger.info("Connecting to Keycloak...")
    try:
        admin_client = KeycloakAdminClient.from_env(str(env_file))
        logger.info("✓ Connected to Keycloak")
        logger.info("")
    except Exception as e:
        logger.error(f"Failed to connect to Keycloak: {e}")
        logger.error("Make sure service account is configured with proper roles:")
        logger.error("  - view-users (realm-management)")
        sys.exit(1)

    # Get all groups
    logger.info("Fetching groups...")
    try:
        groups = get_all_groups(admin_client)
    except Exception as e:
        logger.error(f"Failed to fetch groups: {e}")
        sys.exit(1)

    # Count total groups
    total_count = len(flatten_groups(groups))
    logger.info(f"Found {total_count} group(s) total")

    # Apply filter if specified
    if args.filter:
        logger.info(f"Applying filter: {args.filter}")
        groups = filter_groups(groups, args.filter)
        filtered_count = len(flatten_groups(groups))
        logger.info(f"Matched {filtered_count} group(s)")
    else:
        filtered_count = total_count

    logger.info("")

    if filtered_count == 0:
        logger.info("No groups matched the filter." if args.filter else "No groups found in Keycloak.")
        return

    # Print groups
    print("=" * 60)
    if args.flat:
        print("Groups (Flat List)")
    else:
        print("Groups (Hierarchical Tree)")
    if args.filter:
        print(f"Filter: {args.filter}")
    print("=" * 60)
    print()

    if args.flat:
        print_groups_flat(groups)
    else:
        print_groups_tree(groups)

    print()
    logger.info("Done!")


if __name__ == '__main__':
    main()
