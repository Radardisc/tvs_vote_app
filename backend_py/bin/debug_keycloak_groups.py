#!/usr/bin/env python3
"""
Debug Keycloak Groups API Response

Shows the raw JSON response from Keycloak to debug group hierarchy issues.
"""

import sys
import json
import argparse
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.kc_admin import KeycloakAdminClient


def main():
    parser = argparse.ArgumentParser(description='Debug Keycloak groups API response')
    parser.add_argument('--env', default='.env.local', help='Environment file')
    args = parser.parse_args()

    # Load environment
    script_dir = Path(__file__).parent
    backend_dir = script_dir.parent
    env_file = backend_dir / args.env

    if not env_file.exists():
        print(f"Error: {env_file} not found")
        sys.exit(1)

    # Connect to Keycloak
    print("Connecting to Keycloak...")
    admin_client = KeycloakAdminClient.from_env(str(env_file))
    print("Connected!\n")

    # Get top-level groups
    url = f"{admin_client.server_url}/admin/realms/{admin_client.realm}/groups"

    print("=" * 80)
    print("Step 1: GET top-level groups")
    print("Request: GET", url)
    print("=" * 80)
    print()

    response = admin_client._make_request('GET', url, params={'briefRepresentation': 'false'})
    groups = response.json()

    print("Top-level groups:")
    print(json.dumps(groups, indent=2))
    print()

    # Fetch children for each group
    print("=" * 80)
    print("Step 2: Fetching children for each group")
    print("=" * 80)
    print()

    def populate_children(group, indent=0):
        """Recursively fetch and populate children"""
        group_id = group.get('id')
        group_name = group.get('name', 'unnamed')

        children_url = f"{admin_client.server_url}/admin/realms/{admin_client.realm}/groups/{group_id}/children"
        print(f"{'  ' * indent}Fetching children for: {group_name} (ID: {group_id})")

        try:
            children_response = admin_client._make_request('GET', children_url, params={'briefRepresentation': 'false'})
            children = children_response.json()

            if children:
                print(f"{'  ' * indent}  Found {len(children)} children")
                group['subGroups'] = children

                # Recursively fetch grandchildren
                for child in children:
                    populate_children(child, indent + 1)
            else:
                print(f"{'  ' * indent}  No children")
        except Exception as e:
            print(f"{'  ' * indent}  Error fetching children: {e}")

    for group in groups:
        populate_children(group)
        print()

    print("=" * 80)
    print("Final hierarchical structure:")
    print("=" * 80)
    print(json.dumps(groups, indent=2))
    print()

    # Summary
    def count_all_groups(groups_list):
        count = len(groups_list)
        for g in groups_list:
            if 'subGroups' in g and g['subGroups']:
                count += count_all_groups(g['subGroups'])
        return count

    def print_tree(groups_list, indent=0):
        for g in groups_list:
            name = g.get('name', 'unnamed')
            path = g.get('path', 'no-path')
            print(f"{'  ' * indent}- {name} ({path})")
            if 'subGroups' in g and g['subGroups']:
                print_tree(g['subGroups'], indent + 1)

    print("\nSummary:")
    print(f"Total groups (including subgroups): {count_all_groups(groups)}")
    print(f"Top-level groups: {len(groups)}")
    print("\nHierarchy:")
    print_tree(groups)


if __name__ == '__main__':
    main()
