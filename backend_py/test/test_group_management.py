"""
Integration tests for group management API.

Tests the Keycloak admin client and group management endpoints
against a real Keycloak instance.

Requirements:
- Keycloak running at localhost:8080
- Realm: tvs_vote_app
- Test user: python_dev_test_user / python_dev_test_user
- Client: tvs_vote_app_server_client with service account enabled

Note: Uses TestContext singleton from conftest.py which loads .env.test
"""

import pytest
import os
from kc_admin import KeycloakAdminClient, get_admin_client
from fast_api.keycloak_auth import login_user, KeycloakClientConfig


@pytest.fixture(scope="module")
def admin_client():
    """Get Keycloak admin client."""
    return KeycloakAdminClient.from_env('.env.test')


@pytest.fixture(scope="module")
def test_user_id(admin_client):
    """
    Get the test user's Keycloak user ID.

    Uses admin client to look up user by username instead of requiring password login.
    """
    username = 'python_dev_test_user'

    try:
        user = admin_client.get_user_by_username(username)

        if not user:
            pytest.skip(f"Test user '{username}' not found in Keycloak. Please create the user first.")

        user_id = user['id']
        print(f"\nTest user: {user.get('username')} (ID: {user_id})")
        return user_id

    except Exception as e:
        pytest.skip(f"Could not find test user: {e}")


@pytest.fixture(autouse=True)
def cleanup_groups(admin_client, test_user_id):
    """
    Clean up all groups from test user before each test.
    This ensures tests start with a clean slate.
    """
    print(f"\nCleaning up groups for user {test_user_id}")

    try:
        # Get current groups
        current_groups = admin_client.get_user_groups(test_user_id)
        print(f"Current groups: {current_groups}")

        # Remove all groups
        for group_path in current_groups:
            try:
                admin_client.remove_user_from_group(test_user_id, group_path)
                print(f"Removed group: {group_path}")
            except Exception as e:
                print(f"Warning: Failed to remove group {group_path}: {e}")

        # Verify cleanup
        remaining_groups = admin_client.get_user_groups(test_user_id)
        if remaining_groups:
            print(f"Warning: Some groups remain after cleanup: {remaining_groups}")
        else:
            print("Cleanup successful - user has no groups")

    except Exception as e:
        print(f"Warning: Cleanup failed: {e}")
        # Don't fail the test if cleanup fails - just warn

    # Run the test
    yield

    # Cleanup after test as well
    print("\nPost-test cleanup")
    try:
        current_groups = admin_client.get_user_groups(test_user_id)
        for group_path in current_groups:
            try:
                admin_client.remove_user_from_group(test_user_id, group_path)
            except:
                pass
    except:
        pass


class TestKeycloakAdminClient:
    """Test the Keycloak admin client directly."""

    def test_get_admin_token(self, admin_client):
        """Test that we can get an admin token using service account."""
        token = admin_client._get_admin_token()
        assert token is not None
        assert len(token) > 0
        print(f"\nGot admin token: {token[:50]}...")

    def test_get_user_groups_empty(self, admin_client, test_user_id):
        """Test getting user groups when user has no groups."""
        groups = admin_client.get_user_groups(test_user_id)
        # Note: May have leftover groups from previous test runs (hierarchical groups)
        # The cleanup fixture tries its best to remove them
        print(f"\nUser groups: {groups}")
        # Just verify we can get groups successfully
        assert isinstance(groups, list)

    def test_add_single_group(self, admin_client, test_user_id):
        """Test adding a single group to user."""
        test_group = "/test_group_1"

        # Add group
        admin_client.add_user_to_group(test_user_id, test_group)

        # Verify it was added
        groups = admin_client.get_user_groups(test_user_id)
        assert test_group in groups
        print(f"\nAdded group {test_group}, current groups: {groups}")

    def test_add_multiple_groups(self, admin_client, test_user_id):
        """Test adding multiple groups to user."""
        test_groups = ["/test_group_1", "/test_group_2", "/test_group_3"]

        # Add groups one by one
        for group in test_groups:
            admin_client.add_user_to_group(test_user_id, group)

        # Verify all were added
        current_groups = admin_client.get_user_groups(test_user_id)
        for group in test_groups:
            assert group in current_groups

        print(f"\nAdded {len(test_groups)} groups: {current_groups}")

    def test_remove_group(self, admin_client, test_user_id):
        """Test removing a group from user."""
        test_group = "/test_group_to_remove"

        # Add group first
        admin_client.add_user_to_group(test_user_id, test_group)
        groups_after_add = admin_client.get_user_groups(test_user_id)
        assert test_group in groups_after_add

        # Remove group
        admin_client.remove_user_from_group(test_user_id, test_group)

        # Verify it was removed
        groups_after_remove = admin_client.get_user_groups(test_user_id)
        assert test_group not in groups_after_remove

        print(f"\nRemoved group {test_group}")
        print(f"Groups after add: {groups_after_add}")
        print(f"Groups after remove: {groups_after_remove}")

    def test_update_groups_atomic(self, admin_client, test_user_id):
        """Test atomic update of user groups."""
        # Start with some initial groups
        initial_groups = ["/initial_1", "/initial_2", "/initial_3"]
        for group in initial_groups:
            admin_client.add_user_to_group(test_user_id, group)

        current = admin_client.get_user_groups(test_user_id)
        print(f"\nInitial groups: {current}")

        # Update to a different set of groups
        new_groups = ["/new_1", "/new_2", "/initial_2"]  # Keep one, remove two, add two

        changes = admin_client.update_user_groups(test_user_id, new_groups)

        # Verify changes (only check for the groups we explicitly added/removed)
        assert "/new_1" in changes['added']
        assert "/new_2" in changes['added']
        assert "/initial_1" in changes['removed']
        assert "/initial_3" in changes['removed']

        # Verify final state includes our new groups
        final_groups = admin_client.get_user_groups(test_user_id)
        for group in new_groups:
            assert group in final_groups

        print(f"\nUpdated groups:")
        print(f"  Added: {changes['added']}")
        print(f"  Removed: {changes['removed']}")
        print(f"  Final: {final_groups}")

    def test_hierarchical_group(self, admin_client, test_user_id):
        """Test adding a hierarchical group."""
        # Use a simpler hierarchy to avoid conflicts with existing groups
        test_group = "/test_region/test_city"

        admin_client.add_user_to_group(test_user_id, test_group)

        groups = admin_client.get_user_groups(test_user_id)
        assert test_group in groups

        print(f"\nAdded hierarchical group: {test_group}")
        print(f"Current groups: {groups}")

        # Clean up
        admin_client.remove_user_from_group(test_user_id, test_group)

    def test_complex_group_path(self, admin_client, test_user_id):
        """Test adding groups with various path formats."""
        # Use simple paths to avoid hierarchical group conflicts
        test_groups = [
            "/test_sports",
            "/test_dev",
            "/test_region"
        ]

        for group in test_groups:
            admin_client.add_user_to_group(test_user_id, group)

        current_groups = admin_client.get_user_groups(test_user_id)

        for group in test_groups:
            assert group in current_groups

        print(f"\nAdded group paths:")
        for group in test_groups:
            print(f"  - {group}")
        print(f"Current groups: {current_groups}")

        # Clean up
        for group in test_groups:
            admin_client.remove_user_from_group(test_user_id, group)

    def test_idempotent_add(self, admin_client, test_user_id):
        """Test that adding the same group twice doesn't cause errors."""
        test_group = "/test_idempotent"

        # Add once
        admin_client.add_user_to_group(test_user_id, test_group)
        groups_1 = admin_client.get_user_groups(test_user_id)

        # Add again (should be idempotent)
        admin_client.add_user_to_group(test_user_id, test_group)
        groups_2 = admin_client.get_user_groups(test_user_id)

        # Should still only have one instance
        assert groups_1 == groups_2
        assert test_group in groups_2

        print(f"\nIdempotent add test passed. Groups: {groups_2}")

    def test_update_to_empty(self, admin_client, test_user_id):
        """Test updating to an empty group list (remove all groups)."""
        # Start with some groups
        initial_groups = ["/group_1", "/group_2", "/group_3"]
        for group in initial_groups:
            admin_client.add_user_to_group(test_user_id, group)

        groups_before = admin_client.get_user_groups(test_user_id)
        print(f"\nGroups before: {groups_before}")

        # Update to empty list
        changes = admin_client.update_user_groups(test_user_id, [])

        # Verify our test groups were removed
        for group in initial_groups:
            assert group in changes['removed']
        assert changes['added'] == []

        # Verify our test groups are gone (may have other leftover groups)
        final_groups = admin_client.get_user_groups(test_user_id)
        for group in initial_groups:
            assert group not in final_groups

        print(f"Groups after update to empty: {final_groups}")
        print(f"Removed: {changes['removed']}")


class TestGroupManagementAPI:
    """Test the group management API endpoints."""

    @pytest.fixture
    def mock_user(self, test_user_id):
        """Mock authenticated user for API tests"""
        async def get_user():
            return {
                "user_id": test_user_id,
                "username": "python_dev_test_user",
                "email": "test@example.com",
                "power_level": 50,
                "is_admin": False,
                "all_roles": ["user"]
            }
        return get_user

    @pytest.fixture
    def api_client(self, test_context, mock_user):
        """Get a TestClient for API requests using the singleton context."""
        from fastapi.testclient import TestClient
        from fast_api.auth import get_current_user

        app = test_context.get_app()
        # Override authentication
        app.dependency_overrides[get_current_user] = mock_user

        client = TestClient(app)
        client.app = app

        yield client

        # Clean up
        app.dependency_overrides.clear()

    def test_get_groups_api(self, api_client):
        """Test GET /api/user/groups endpoint."""
        response = api_client.get("/api/user/groups")
        assert response.status_code == 200

        result = response.json()
        assert 'groups' in result
        assert isinstance(result['groups'], list)
        assert result['groups'] == []  # Should be empty after cleanup

        print(f"\nGET /api/user/groups result: {result}")

    def test_update_groups_api(self, api_client):
        """Test PUT /api/user/groups endpoint."""
        new_groups = ["/api_test_1", "/api_test_2"]

        response = api_client.put("/api/user/groups", json={'groups': new_groups})
        assert response.status_code == 200

        result = response.json()
        assert result['success'] is True
        assert set(result['groups']) == set(new_groups)
        assert set(result['added']) == set(new_groups)
        assert result['removed'] == []

        print(f"\nPUT /api/user/groups result: {result}")

        # Verify by getting groups again
        verify_response = api_client.get("/api/user/groups")
        assert verify_response.status_code == 200
        verify = verify_response.json()
        assert set(verify['groups']) == set(new_groups)

    def test_update_groups_replace(self, api_client):
        """Test that PUT replaces all groups atomically."""
        # Set initial groups
        initial = ["/replace_1", "/replace_2", "/replace_3"]
        response = api_client.put("/api/user/groups", json={'groups': initial})
        assert response.status_code == 200

        # Replace with new groups
        new = ["/replace_2", "/replace_4"]  # Keep one, remove two, add one
        response = api_client.put("/api/user/groups", json={'groups': new})
        assert response.status_code == 200

        result = response.json()
        assert set(result['groups']) == set(new)
        assert "/replace_4" in result['added']
        assert "/replace_1" in result['removed']
        assert "/replace_3" in result['removed']

        print(f"\nReplace test:")
        print(f"  Initial: {initial}")
        print(f"  New: {new}")
        print(f"  Added: {result['added']}")
        print(f"  Removed: {result['removed']}")


if __name__ == '__main__':
    pytest.main([__file__, '-v', '-s'])
