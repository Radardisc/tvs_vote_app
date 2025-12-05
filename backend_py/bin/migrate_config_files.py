#!/usr/bin/env python3
"""
Migrate config files to remove @ symbol from defaultGroups.

Updates all *.json files in config/ directory.
"""

import sys
import json
import argparse
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))


def convert_group_value(old_value: str) -> str:
    """
    Convert old format to new format.

    Old: node@/group/path or /node@/group/path
    New: /node/group/path

    Examples:
        /dev@/test/votes → /dev/test/votes
        united_states/utah@/state/elections → /united_states/utah/state/elections
    """
    if '@' not in old_value:
        return old_value

    # Split on @
    parts = old_value.split('@', 1)
    node = parts[0].strip()
    group = parts[1].strip() if len(parts) > 1 else ''

    # Ensure node starts with /
    if not node.startswith('/'):
        node = f"/{node}"

    # Remove leading / from group (will be combined with node)
    if group.startswith('/'):
        group = group[1:]

    # Combine
    new_value = f"{node}/{group}" if group else node

    # Clean up double slashes
    while '//' in new_value:
        new_value = new_value.replace('//', '/')

    return new_value


def migrate_config_file(config_path: Path, dry_run: bool = False):
    """Migrate a single config file."""
    print(f"\n{'=' * 80}")
    print(f"File: {config_path.name}")
    print('=' * 80)

    with open(config_path, 'r') as f:
        config = json.load(f)

    changes = []

    # Check defaultGroups
    if 'region' in config and 'defaultGroups' in config['region']:
        groups = config['region']['defaultGroups']

        for i, group in enumerate(groups):
            if isinstance(group, dict) and 'value' in group:
                old_value = group['value']

                if '@' in old_value:
                    new_value = convert_group_value(old_value)
                    changes.append({
                        'index': i,
                        'old': old_value,
                        'new': new_value
                    })

                    print(f"\nGroup {i}:")
                    print(f"  OLD: {old_value}")
                    print(f"  NEW: {new_value}")

                    if not dry_run:
                        group['value'] = new_value

    if not changes:
        print("No changes needed.")
        return 0

    # Write back
    if not dry_run:
        with open(config_path, 'w') as f:
            json.dump(config, f, indent=2)
        print(f"\n✓ Updated {config_path.name}")

    return len(changes)


def main():
    parser = argparse.ArgumentParser(
        description='Migrate config files to remove @ symbol'
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Show what would be changed without changing it'
    )

    args = parser.parse_args()

    config_dir = Path(__file__).parent.parent / 'config'

    if not config_dir.exists():
        print(f"Error: Config directory not found: {config_dir}")
        sys.exit(1)

    print("=" * 80)
    print("Migration: Remove @ Symbol from Config Files")
    print("=" * 80)
    print(f"Config directory: {config_dir}")
    print(f"Dry run: {args.dry_run}")

    # Find all JSON files (skip examples)
    config_files = [
        f for f in config_dir.glob("*.json")
        if 'example' not in f.name.lower()
    ]

    print(f"\nConfig files found: {len(config_files)}")

    total_changes = 0

    for config_file in sorted(config_files):
        changes = migrate_config_file(config_file, args.dry_run)
        total_changes += changes

    print("\n" + "=" * 80)
    print("Summary:")
    print("=" * 80)
    print(f"Files processed: {len(config_files)}")
    print(f"Total groups updated: {total_changes}")

    if args.dry_run:
        print("\nDRY RUN - No changes made")
        print("Run without --dry-run to apply changes")
    else:
        print("\n✓ Migration complete!")


if __name__ == '__main__':
    main()
