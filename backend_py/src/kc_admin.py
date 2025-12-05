"""
Keycloak Admin API client for managing users and groups.

This module provides functions to interact with Keycloak's Admin REST API
to manage user group memberships.
"""

import os
import logging
from typing import List, Dict, Optional, Set
from dotenv import load_dotenv
import requests
from requests.exceptions import RequestException

logger = logging.getLogger(__name__)


class KeycloakAdminClient:
    """Client for Keycloak Admin API operations."""

    def __init__(self, server_url: str, realm: str, client_id: str, client_secret: str):
        """
        Initialize Keycloak Admin client using service account (client credentials).

        Args:
            server_url: Keycloak server URL (e.g., http://localhost:8080)
            realm: Keycloak realm name
            client_id: Client ID with service account enabled
            client_secret: Client secret

        Note:
            The client must have:
            - Service Account Enabled (Client Authentication ON)
            - Service Account Roles: manage-users, manage-groups, view-users
        """
        self.server_url = server_url.rstrip('/')
        self.realm = realm
        self.client_id = client_id
        self.client_secret = client_secret
        self._admin_token = None

    def _get_admin_token(self) -> str:
        """
        Get admin access token using client credentials (service account).

        Returns:
            Admin access token
        """
        token_url = f"{self.server_url}/realms/{self.realm}/protocol/openid-connect/token"

        payload = {
            'client_id': self.client_id,
            'client_secret': self.client_secret,
            'grant_type': 'client_credentials'
        }

        try:
            response = requests.post(token_url, data=payload, timeout=10)
            response.raise_for_status()
            token_data = response.json()
            return token_data['access_token']
        except RequestException as e:
            logger.error(f"Failed to get admin token: {e}")
            raise Exception(f"Failed to authenticate with Keycloak: {str(e)}")

    def _get_headers(self) -> Dict[str, str]:
        """Get headers with admin authentication."""
        if not self._admin_token:
            self._admin_token = self._get_admin_token()

        return {
            'Authorization': f'Bearer {self._admin_token}',
            'Content-Type': 'application/json'
        }

    def _make_request(self, method: str, url: str, **kwargs) -> requests.Response:
        """
        Make authenticated request to Keycloak Admin API.
        Retries once with new token if authentication fails.
        """
        headers = self._get_headers()

        try:
            response = requests.request(method, url, headers=headers, timeout=10, **kwargs)

            # If unauthorized, refresh token and retry once
            if response.status_code == 401:
                logger.info("Admin token expired, refreshing...")
                self._admin_token = None
                headers = self._get_headers()
                response = requests.request(method, url, headers=headers, timeout=10, **kwargs)

            response.raise_for_status()
            return response

        except RequestException as e:
            logger.error(f"Keycloak API request failed: {method} {url} - {e}")
            raise

    def get_user_by_username(self, username: str) -> Optional[Dict]:
        """
        Find user by username.

        Args:
            username: Username to search for

        Returns:
            User data dict or None if not found
        """
        url = f"{self.server_url}/admin/realms/{self.realm}/users"

        try:
            response = self._make_request('GET', url, params={'username': username, 'exact': 'true'})
            users = response.json()

            if users and len(users) > 0:
                return users[0]
            return None

        except RequestException as e:
            logger.error(f"Failed to find user {username}: {e}")
            raise Exception(f"Failed to find user: {str(e)}")

    def get_user_groups(self, user_id: str) -> List[str]:
        """
        Get all groups a user belongs to.

        Args:
            user_id: Keycloak user ID (UUID from token's 'sub' claim)

        Returns:
            List of group paths (e.g., ["/admins", "/engineering/backend"])
        """
        url = f"{self.server_url}/admin/realms/{self.realm}/users/{user_id}/groups"

        try:
            response = self._make_request('GET', url)
            groups_data = response.json()

            # Extract group paths from response
            group_paths = [group['path'] for group in groups_data]
            return group_paths

        except RequestException as e:
            logger.error(f"Failed to get user groups for user {user_id}: {e}")
            raise Exception(f"Failed to retrieve user groups: {str(e)}")

    def _get_group_children(self, group_id: str) -> List[Dict]:
        """
        Get children of a specific group.

        Args:
            group_id: Parent group ID

        Returns:
            List of child group dictionaries
        """
        url = f"{self.server_url}/admin/realms/{self.realm}/groups/{group_id}/children"

        try:
            response = self._make_request('GET', url, params={'briefRepresentation': 'false'})
            return response.json()
        except RequestException as e:
            logger.error(f"Failed to get children for group {group_id}: {e}")
            return []

    def _populate_subgroups(self, group: Dict):
        """
        Recursively populate subgroups for a group.

        Args:
            group: Group dictionary to populate
        """
        group_id = group.get('id')
        if not group_id:
            return

        # Fetch children
        children = self._get_group_children(group_id)

        if children:
            group['subGroups'] = children
            # Recursively populate children's subgroups
            for child in children:
                self._populate_subgroups(child)

    def _find_group(self, group_path: str) -> Optional[str]:
        """
        Find a group by path, returns ID or None if not found.

        This method fetches the full group hierarchy including all nested subgroups
        using the /groups/{id}/children endpoint.

        Args:
            group_path: Group path (e.g., "/dev@/test/votes")

        Returns:
            Group ID (UUID) or None if not found
        """
        url = f"{self.server_url}/admin/realms/{self.realm}/groups"

        try:
            logger.debug(f"Searching for group: {group_path}")

            # Get all top-level groups
            response = self._make_request('GET', url, params={'briefRepresentation': 'false'})
            groups = response.json()
            logger.debug(f"Found {len(groups)} top-level groups")

            # Populate subgroups recursively using /groups/{id}/children
            for group in groups:
                self._populate_subgroups(group)

            # Recursively search through groups and subgroups
            def find_in_groups(groups_list, target_path, depth=0):
                for group in groups_list:
                    current_path = group.get('path')
                    if current_path == target_path:
                        group_id = group['id']
                        logger.debug(f"Found group at depth {depth}: {target_path} -> {group_id}")
                        return group_id
                    # Check subgroups
                    if 'subGroups' in group and group['subGroups']:
                        result = find_in_groups(group['subGroups'], target_path, depth + 1)
                        if result:
                            return result
                return None

            result = find_in_groups(groups, group_path)

            if result:
                logger.debug(f"Successfully found group {group_path}")
            else:
                logger.debug(f"Group not found: {group_path}")

            return result

        except RequestException as e:
            logger.error(f"Failed to find group {group_path}: {e}")
            return None

    def _find_or_create_group(self, group_path: str) -> str:
        """
        Find a group by path, creating it if it doesn't exist.
        Returns the group ID.

        Args:
            group_path: Group path (e.g., "/admins" or "/australia/victoria/ballarat@/council/elections")

        Returns:
            Group ID (UUID)
        """
        # Search for existing group
        url = f"{self.server_url}/admin/realms/{self.realm}/groups"

        try:
            # Search by path with full representation to get subgroups
            response = self._make_request('GET', url, params={'search': group_path, 'briefRepresentation': 'false'})
            groups = response.json()

            # Check if exact match exists
            for group in groups:
                if group.get('path') == group_path:
                    return group['id']

            # Group doesn't exist, create it
            # For hierarchical groups, we need to create parent groups first
            return self._create_group_hierarchy(group_path)

        except RequestException as e:
            logger.error(f"Failed to find/create group {group_path}: {e}")
            raise Exception(f"Failed to find/create group: {str(e)}")

    def _create_group_hierarchy(self, group_path: str) -> str:
        """
        Create a group hierarchy, creating parent groups as needed.

        Args:
            group_path: Full group path (e.g., "/australia/victoria/ballarat@/council/elections")

        Returns:
            Group ID of the final (leaf) group
        """
        # Split path into segments
        segments = [s for s in group_path.split('/') if s]

        parent_id = None
        current_path = ""

        for segment in segments:
            current_path += f"/{segment}"

            # Check if this level exists
            url = f"{self.server_url}/admin/realms/{self.realm}/groups"

            try:
                # Use the improved _find_group method
                group_id = self._find_group(current_path)

                # If doesn't exist, create it
                if not group_id:
                    create_url = url if not parent_id else f"{url}/{parent_id}/children"
                    payload = {'name': segment}

                    try:
                        create_response = self._make_request('POST', create_url, json=payload)

                        # Get the created group's ID from Location header or by searching again
                        if 'Location' in create_response.headers:
                            location = create_response.headers['Location']
                            group_id = location.split('/')[-1]
                        else:
                            # Search again to get ID with full representation
                            search_response = self._make_request('GET', url, params={'search': current_path, 'briefRepresentation': 'false'})
                            found_groups = search_response.json()
                            for g in found_groups:
                                if g.get('path') == current_path:
                                    group_id = g['id']
                                    break
                    except RequestException as create_error:
                        # If we get 409 Conflict, the group was created by another process
                        # Search for it again using our improved find method
                        if '409' in str(create_error):
                            logger.warning(f"Group {current_path} already exists (409), searching again...")
                            group_id = self._find_group(current_path)
                            if not group_id:
                                raise Exception(f"Group {current_path} should exist but couldn't find it")
                        else:
                            raise

                parent_id = group_id

            except RequestException as e:
                logger.error(f"Failed to create group segment {segment} in path {current_path}: {e}")
                raise

        return parent_id

    def add_user_to_group(self, user_id: str, group_path: str):
        """
        Add user to a group (creating the group if it doesn't exist).

        Args:
            user_id: Keycloak user ID
            group_path: Group path to add user to (e.g., "/dev@/test/votes")
        """
        try:
            # Find or create the group
            logger.debug(f"Finding/creating group: {group_path}")
            group_id = self._find_or_create_group(group_path)
            logger.debug(f"Found group ID: {group_id} for path: {group_path}")

            # Add user to group using PUT with the group's ID
            # This works for both top-level and nested groups
            url = f"{self.server_url}/admin/realms/{self.realm}/users/{user_id}/groups/{group_id}"
            logger.debug(f"Adding user to group: PUT {url}")
            self._make_request('PUT', url)

            logger.info(f"✓ Added user {user_id} to group {group_path} (ID: {group_id})")

        except RequestException as e:
            logger.error(f"✗ Failed to add user {user_id} to group {group_path}: {e}")
            raise Exception(f"Failed to add user to group: {str(e)}")

    def remove_user_from_group(self, user_id: str, group_path: str):
        """
        Remove user from a group.

        Args:
            user_id: Keycloak user ID
            group_path: Group path to remove user from
        """
        try:
            # Find the group (don't create if it doesn't exist)
            group_id = self._find_group(group_path)

            if not group_id:
                logger.warning(f"Group {group_path} not found, cannot remove user")
                return  # Silently succeed if group doesn't exist

            # Remove user from group
            url = f"{self.server_url}/admin/realms/{self.realm}/users/{user_id}/groups/{group_id}"
            self._make_request('DELETE', url)

            logger.info(f"Removed user {user_id} from group {group_path}")

        except RequestException as e:
            logger.error(f"Failed to remove user {user_id} from group {group_path}: {e}")
            raise Exception(f"Failed to remove user from group: {str(e)}")

    def update_user_groups(self, user_id: str, new_groups: List[str]) -> Dict[str, List[str]]:
        """
        Update user's group memberships atomically.

        This replaces the user's current groups with the new list.

        Args:
            user_id: Keycloak user ID
            new_groups: List of group paths the user should belong to

        Returns:
            Dict with 'added' and 'removed' lists showing the changes
        """
        try:
            # Get current groups
            current_groups = set(self.get_user_groups(user_id))
            new_groups_set = set(new_groups)

            # Calculate changes
            to_add = new_groups_set - current_groups
            to_remove = current_groups - new_groups_set

            # Remove groups
            for group_path in to_remove:
                self.remove_user_from_group(user_id, group_path)

            # Add groups
            for group_path in to_add:
                self.add_user_to_group(user_id, group_path)

            logger.info(f"Updated groups for user {user_id}: added {len(to_add)}, removed {len(to_remove)}")

            return {
                'added': list(to_add),
                'removed': list(to_remove)
            }

        except Exception as e:
            logger.error(f"Failed to update user groups for {user_id}: {e}")
            raise

    @staticmethod
    def from_env(env_file: Optional[str] = None) -> 'KeycloakAdminClient':
        """
        Create KeycloakAdminClient from environment variables.

        Uses the same client credentials as the main application.

        Required env vars:
        - KEYCLOAK_URL
        - KEYCLOAK_REALM
        - KEYCLOAK_CLIENT_ID
        - KEYCLOAK_CLIENT_SECRET

        Args:
            env_file: Optional path to .env file

        Returns:
            KeycloakAdminClient instance

        Note:
            The Keycloak client must have service account enabled with roles:
            - manage-users
            - manage-groups
            - view-users
        """
        if env_file:
            load_dotenv(env_file, override=True)

        server_url = os.getenv('KEYCLOAK_URL')
        realm = os.getenv('KEYCLOAK_REALM')
        client_id = os.getenv('KEYCLOAK_CLIENT_ID')
        client_secret = os.getenv('KEYCLOAK_CLIENT_SECRET')

        if not all([server_url, realm, client_id, client_secret]):
            raise ValueError(
                "Missing required environment variables: "
                "KEYCLOAK_URL, KEYCLOAK_REALM, KEYCLOAK_CLIENT_ID, KEYCLOAK_CLIENT_SECRET"
            )

        return KeycloakAdminClient(server_url, realm, client_id, client_secret)


# Singleton instance
_admin_client = None


def get_admin_client(env_file: Optional[str] = None) -> KeycloakAdminClient:
    """Get or create singleton KeycloakAdminClient instance."""
    global _admin_client

    if _admin_client is None:
        _admin_client = KeycloakAdminClient.from_env(env_file)

    return _admin_client
