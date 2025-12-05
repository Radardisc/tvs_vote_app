"""
Simple focused test to verify basic group add/remove operations work.
"""

import pytest
from dotenv import load_dotenv
from kc_admin import KeycloakAdminClient

load_dotenv('.env.local', override=True)


@pytest.fixture(scope="module")
def admin_client():
    """Get Keycloak admin client."""
    return KeycloakAdminClient.from_env('.env.local')


@pytest.fixture(scope="module")
def test_user_id(admin_client):
    """Get the test user's ID."""
    username = 'python_dev_test_user'
    user = admin_client.get_user_by_username(username)

    if not user:
        pytest.skip(f"Test user '{username}' not found")

    return user['id']


def test_add_and_remove_single_group(admin_client, test_user_id):
    """
    Test the most basic operation: add a group, then remove it.
    This helps identify if the issue is with add, remove, or both.
    """
    test_group = "/debug_test_group"

    # Get initial state
    initial_groups = admin_client.get_user_groups(test_user_id)
    print(f"\nInitial groups: {initial_groups}")

    # Ensure test group is not already there
    if test_group in initial_groups:
        print(f"Cleaning up existing {test_group}")
        admin_client.remove_user_from_group(test_user_id, test_group)
        initial_groups = admin_client.get_user_groups(test_user_id)

    # Add the group
    print(f"Adding group: {test_group}")
    admin_client.add_user_to_group(test_user_id, test_group)

    # Verify it was added
    groups_after_add = admin_client.get_user_groups(test_user_id)
    print(f"Groups after add: {groups_after_add}")
    assert test_group in groups_after_add, f"Group {test_group} was not added!"

    # Remove the group
    print(f"Removing group: {test_group}")
    admin_client.remove_user_from_group(test_user_id, test_group)

    # Verify it was removed
    groups_after_remove = admin_client.get_user_groups(test_user_id)
    print(f"Groups after remove: {groups_after_remove}")
    assert test_group not in groups_after_remove, f"Group {test_group} was not removed!"

    print("\n✅ SUCCESS: Add and remove both work!")
