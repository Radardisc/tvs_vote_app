/**
 * Service for managing user group memberships
 *
 * Groups are hierarchical paths like:
 * - /australia/victoria/ballarat/council/elections
 * - /sports/football/teams/ManUnited
 * - /dev/test/votes
 *
 * Groups are mapped to nodes via backend config file.
 * The backend manages the actual Keycloak group membership.
 *
 * Mock Mode:
 * Set VITE_MOCK_GROUP_API=true in .env to use mock implementation for development
 */

import * as mockGroupService from './mockGroupService';

const BACKEND_URL = import.meta.env.VITE_BACKEND_URL || 'http://localhost:8000';
const USE_MOCK = import.meta.env.VITE_MOCK_GROUP_API === 'true';

if (USE_MOCK) {
  console.log('[GroupService] Using MOCK group API (VITE_MOCK_GROUP_API=true)');
}

/**
 * Get the current user's group memberships
 *
 * @param {Function} getToken - Function to retrieve auth token
 * @returns {Promise<string[]>} Array of group paths the user is a member of
 * @throws {Error} If the request fails
 */
export const getUserGroups = async (getToken) => {
  // Use mock if enabled
  if (USE_MOCK) {
    return mockGroupService.getUserGroups(getToken);
  }

  try {
    const token = await getToken();
    const response = await fetch(`${BACKEND_URL}/api/user/groups`, {
      method: 'GET',
      headers: {
        'Authorization': `Bearer ${token}`,
        'Content-Type': 'application/json',
      },
    });

    if (!response.ok) {
      // Check if we got HTML instead of JSON (endpoint not implemented)
      const contentType = response.headers.get('content-type');
      if (contentType && contentType.includes('text/html')) {
        throw new Error(
          `Backend endpoint not implemented. The /api/user/groups endpoint returned HTML (status ${response.status}). ` +
          `Please implement the backend API as documented in GROUP_MANAGEMENT_API.md`
        );
      }
      throw new Error(`Failed to fetch user groups: ${response.status} ${response.statusText}`);
    }

    // Check content type before parsing
    const contentType = response.headers.get('content-type');
    if (!contentType || !contentType.includes('application/json')) {
      throw new Error(
        `Backend endpoint not implemented. Expected JSON but got ${contentType || 'unknown content type'}. ` +
        `Please implement the backend API as documented in GROUP_MANAGEMENT_API.md`
      );
    }

    const data = await response.json();

    // Backend should return { groups: ["path1", "path2", ...] }
    return data.groups || [];
  } catch (error) {
    console.error('[GroupService] Error fetching user groups:', error);

    // Provide helpful error message for JSON parsing errors
    if (error.message && error.message.includes('<!DOCTYPE')) {
      throw new Error(
        'Backend endpoint not implemented. The server returned HTML instead of JSON. ' +
        'Please implement GET /api/user/groups as documented in GROUP_MANAGEMENT_API.md'
      );
    }

    throw error;
  }
};

/**
 * Update the user's group memberships (replaces entire list)
 *
 * This is an atomic operation - the backend will:
 * 1. Remove user from all groups not in the new list
 * 2. Add user to all groups in the new list
 * 3. Update the user's Keycloak token to reflect changes
 *
 * @param {Function} getToken - Function to retrieve auth token
 * @param {string[]} groupPaths - Complete list of group paths user should be member of
 * @returns {Promise<Object>} Response with { success: boolean, message: string, groups: string[] }
 * @throws {Error} If the request fails
 */
export const updateUserGroups = async (getToken, groupPaths) => {
  // Use mock if enabled
  if (USE_MOCK) {
    return mockGroupService.updateUserGroups(getToken, groupPaths);
  }

  try {
    const token = await getToken();
    const response = await fetch(`${BACKEND_URL}/api/user/groups`, {
      method: 'PUT',
      headers: {
        'Authorization': `Bearer ${token}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ groups: groupPaths }),
    });

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      throw new Error(errorData.message || `Failed to update groups: ${response.status}`);
    }

    const data = await response.json();
    return data;
  } catch (error) {
    console.error('[GroupService] Error updating user groups:', error);
    throw error;
  }
};

/**
 * Join a single group (convenience method)
 *
 * @param {Function} getToken - Function to retrieve auth token
 * @param {string} groupPath - Group path to join
 * @returns {Promise<Object>} Response object
 */
export const joinGroup = async (getToken, groupPath) => {
  const currentGroups = await getUserGroups(getToken);

  // Add group if not already a member
  if (!currentGroups.includes(groupPath)) {
    const updatedGroups = [...currentGroups, groupPath];
    return await updateUserGroups(getToken, updatedGroups);
  }

  return { success: true, message: 'Already a member', groups: currentGroups };
};

/**
 * Leave a single group (convenience method)
 *
 * @param {Function} getToken - Function to retrieve auth token
 * @param {string} groupPath - Group path to leave
 * @returns {Promise<Object>} Response object
 */
export const leaveGroup = async (getToken, groupPath) => {
  const currentGroups = await getUserGroups(getToken);

  // Remove group if currently a member
  const updatedGroups = currentGroups.filter(g => g !== groupPath);
  if (updatedGroups.length !== currentGroups.length) {
    return await updateUserGroups(getToken, updatedGroups);
  }

  return { success: true, message: 'Not a member', groups: currentGroups };
};

/**
 * Batch update - add and remove multiple groups
 *
 * @param {Function} getToken - Function to retrieve auth token
 * @param {Object} changes - Object with add and remove arrays
 * @param {string[]} changes.add - Groups to add
 * @param {string[]} changes.remove - Groups to remove
 * @returns {Promise<Object>} Response object
 */
export const batchUpdateGroups = async (getToken, { add = [], remove = [] }) => {
  const currentGroups = await getUserGroups(getToken);

  // Remove groups first, then add new ones
  let updatedGroups = currentGroups.filter(g => !remove.includes(g));

  // Add new groups (avoiding duplicates)
  add.forEach(g => {
    if (!updatedGroups.includes(g)) {
      updatedGroups.push(g);
    }
  });

  return await updateUserGroups(getToken, updatedGroups);
};
