/**
 * Mock Group Service for Development
 *
 * This provides a mock implementation of the group management API
 * for testing the UI without requiring a backend.
 *
 * Enable by setting VITE_MOCK_GROUP_API=true in .env
 */

// In-memory storage for mock user groups
let mockUserGroups = [];

/**
 * Mock: Get the current user's group memberships
 *
 * @param {Function} getToken - Function to retrieve auth token (not used in mock)
 * @returns {Promise<string[]>} Array of group paths the user is a member of
 */
export const getUserGroups = async (getToken) => {
  console.log('[MockGroupService] Getting user groups:', mockUserGroups);

  // Simulate network delay
  await new Promise(resolve => setTimeout(resolve, 300));

  return [...mockUserGroups];
};

/**
 * Mock: Update the user's group memberships (replaces entire list)
 *
 * @param {Function} getToken - Function to retrieve auth token (not used in mock)
 * @param {string[]} groupPaths - Complete list of group paths user should be member of
 * @returns {Promise<Object>} Response with { success: boolean, message: string, groups: string[] }
 */
export const updateUserGroups = async (getToken, groupPaths) => {
  console.log('[MockGroupService] Updating user groups from', mockUserGroups, 'to', groupPaths);

  // Simulate network delay
  await new Promise(resolve => setTimeout(resolve, 500));

  const added = groupPaths.filter(g => !mockUserGroups.includes(g));
  const removed = mockUserGroups.filter(g => !groupPaths.includes(g));

  mockUserGroups = [...groupPaths];

  return {
    success: true,
    message: 'Groups updated successfully (mock)',
    groups: mockUserGroups,
    added,
    removed
  };
};

/**
 * Mock: Join a single group (convenience method)
 */
export const joinGroup = async (getToken, groupPath) => {
  const currentGroups = await getUserGroups(getToken);

  if (!currentGroups.includes(groupPath)) {
    const updatedGroups = [...currentGroups, groupPath];
    return await updateUserGroups(getToken, updatedGroups);
  }

  return { success: true, message: 'Already a member (mock)', groups: currentGroups };
};

/**
 * Mock: Leave a single group (convenience method)
 */
export const leaveGroup = async (getToken, groupPath) => {
  const currentGroups = await getUserGroups(getToken);

  const updatedGroups = currentGroups.filter(g => g !== groupPath);
  if (updatedGroups.length !== currentGroups.length) {
    return await updateUserGroups(getToken, updatedGroups);
  }

  return { success: true, message: 'Not a member (mock)', groups: currentGroups };
};

/**
 * Mock: Batch update - add and remove multiple groups
 */
export const batchUpdateGroups = async (getToken, { add = [], remove = [] }) => {
  const currentGroups = await getUserGroups(getToken);

  let updatedGroups = currentGroups.filter(g => !remove.includes(g));

  add.forEach(g => {
    if (!updatedGroups.includes(g)) {
      updatedGroups.push(g);
    }
  });

  return await updateUserGroups(getToken, updatedGroups);
};

/**
 * Reset mock data (useful for testing)
 */
export const resetMockGroups = () => {
  mockUserGroups = [];
  console.log('[MockGroupService] Reset mock groups');
};
