# Group Management API Specification

## Overview

This document specifies the backend API endpoints required to support user group membership management. The frontend provides a UI for users to select which groups they want to be members of, and these endpoints manage the actual Keycloak group memberships.

## Authentication

All endpoints require authentication via Bearer token:
- **Header**: `Authorization: Bearer ${token}`
- **Header**: `Content-Type: application/json`

## Endpoints

### 1. Get User's Current Groups

**Endpoint**: `GET /api/user/groups`

**Description**: Retrieve the list of groups the authenticated user is currently a member of.

**Headers**:
```
Authorization: Bearer ${token}
Content-Type: application/json
```

**Response**: `200 OK`
```json
{
  "groups": [
    "/australia/victoria/ballarat/council/elections",
    "/australia/victoria/ballarat/referendums",
    "/sports/football/teams/ManUnited"
  ]
}
```

**Error Responses**:
- `401 Unauthorized` - Missing or invalid token
- `500 Internal Server Error` - Failed to fetch groups from Keycloak

**Backend Implementation Notes**:
1. Parse the JWT token to get the user ID
2. Query Keycloak for the user's group memberships
3. Return group paths in the format: `/x/y/z` (simple hierarchical paths)
4. Filter to only return groups that are in the user's available groups (from config)

---

### 2. Update User's Groups (Replace All)

**Endpoint**: `PUT /api/user/groups`

**Description**: Replace the user's complete group membership list. This is an atomic operation that:
1. Removes the user from all groups not in the new list
2. Adds the user to all groups in the new list
3. Updates the user's Keycloak token to reflect changes (optional - may require re-login)

**Headers**:
```
Authorization: Bearer ${token}
Content-Type: application/json
```

**Request Body**:
```json
{
  "groups": [
    "/australia/victoria/ballarat/council/elections",
    "/sports/football/teams/ManUnited",
    "/dev/test/votes"
  ]
}
```

**Response**: `200 OK`
```json
{
  "success": true,
  "message": "Group memberships updated successfully",
  "groups": [
    "/australia/victoria/ballarat/council/elections",
    "/sports/football/teams/ManUnited",
    "/dev/test/votes"
  ],
  "added": [
    "/dev/test/votes"
  ],
  "removed": [
    "/australia/victoria/ballarat/referendums"
  ]
}
```

**Request Validation**:
- `groups` must be an array
- All group paths must be valid and exist in the user's available groups (from config endpoint)
- Group paths must be in correct format: `/x/y/z` (hierarchical paths starting with `/`)

**Error Responses**:

`400 Bad Request` - Invalid input
```json
{
  "error": "Invalid request",
  "message": "groups must be an array",
  "status": 400
}
```

`403 Forbidden` - User not authorized for a group
```json
{
  "error": "Forbidden",
  "message": "You are not authorized to join group: /sports/football/teams/ManUnited",
  "status": 403,
  "invalidGroups": ["/sports/football/teams/ManUnited"]
}
```

`401 Unauthorized` - Missing or invalid token
```json
{
  "error": "Unauthorized",
  "message": "Invalid or missing authentication token",
  "status": 401
}
```

`500 Internal Server Error` - Keycloak error
```json
{
  "error": "Server error",
  "message": "Failed to update Keycloak groups",
  "status": 500
}
```

**Backend Implementation Notes**:

1. **Parse and Validate Token**:
   - Extract user ID from JWT
   - Verify token is valid and not expired

2. **Validate Groups**:
   - Get user's available groups from config (via subdomain + user permissions)
   - Check that all requested groups are in the available groups list
   - Return 403 if any group is not available to the user

3. **Calculate Changes**:
   - Get user's current groups from Keycloak
   - Calculate groups to add: `new_groups - current_groups`
   - Calculate groups to remove: `current_groups - new_groups`

4. **Update Keycloak**:
   - Use Keycloak Admin API to:
     - Remove user from groups in `to_remove` list
     - Add user to groups in `to_add` list
   - Handle Keycloak API errors gracefully

5. **Handle Group Hierarchies**:
   - Groups may need to be created in Keycloak if they don't exist
   - Create parent groups before child groups (e.g., create `/australia` before `/australia/victoria`)
   - Group paths like `/australia/victoria/ballarat/council/elections` should map to Keycloak group structure

6. **Token Refresh (Optional)**:
   - User may need to re-login for group changes to appear in their token
   - Or implement token refresh mechanism to update claims
   - Document this requirement for frontend

---

## Group Path Format

Groups use a simple hierarchical path format:

```
/category/subcategory/topic
```

**Examples**:
- `/australia/victoria/ballarat/council/elections`
- `/sports/football/teams/ManUnited`
- `/dev/test/votes`
- `/usa/california/local/sf/propositions`

**Key Points**:
- Groups are simple hierarchical paths starting with `/`
- No special separators or node identifiers
- Backend config file maps group prefixes to TVS nodes
- Frontend only works with group paths - node mapping is transparent

**Keycloak Mapping**:

The backend should map these paths to Keycloak groups. Two approaches:

1. **Flat Mapping** (Simpler):
   - Store the full path as a single group name in Keycloak
   - Example: Group name in Keycloak = `/australia/victoria/ballarat/council/elections`

2. **Hierarchical Mapping** (More complex):
   - Create nested groups in Keycloak following the path structure
   - Example: `/` → `australia` → `victoria` → `ballarat` → `council` → `elections`
   - Allows for hierarchical permission inheritance

Choose the approach that best fits your Keycloak setup and permission model.

---

## Keycloak Integration

### Required Keycloak Admin API Calls

1. **Get User's Groups**:
   ```
   GET /admin/realms/{realm}/users/{userId}/groups
   ```

2. **Add User to Group**:
   ```
   PUT /admin/realms/{realm}/users/{userId}/groups/{groupId}
   ```

3. **Remove User from Group**:
   ```
   DELETE /admin/realms/{realm}/users/{userId}/groups/{groupId}
   ```

4. **Create Group** (if not exists):
   ```
   POST /admin/realms/{realm}/groups
   Body: { "name": "group-name" }
   ```

5. **Find Group by Path**:
   ```
   GET /admin/realms/{realm}/groups?search={groupPath}
   ```

### Keycloak Admin Client Setup

The backend will need:
- Keycloak admin credentials or service account
- Appropriate permissions to manage users and groups
- Client library for Keycloak admin operations (e.g., `keycloak-admin-client` for Node.js, `python-keycloak` for Python)

---

## Frontend Usage

The frontend uses these endpoints via `groupService.js`:

```javascript
import { getUserGroups, updateUserGroups } from './services/groupService';

// Get current groups
const groups = await getUserGroups(getToken);

// Update groups
const result = await updateUserGroups(getToken, [
  '/australia/victoria/ballarat/council/elections',
  '/sports/football/teams/ManUnited'
]);
```

The `GroupSelector` component provides the UI for users to:
- View all available groups (from config endpoint)
- See which groups they're currently members of
- Select/deselect groups via checkboxes
- Save changes (calls PUT /api/user/groups)

---

## Security Considerations

1. **Authorization**:
   - Always validate that requested groups are in the user's available groups
   - Never allow users to join arbitrary groups
   - Respect the group filtering from the config endpoint

2. **Input Validation**:
   - Validate group path format
   - Sanitize input to prevent injection attacks
   - Limit array size to prevent DoS

3. **Rate Limiting**:
   - Implement rate limits on group update endpoint
   - Prevent abuse of Keycloak admin API

4. **Audit Logging**:
   - Log all group membership changes
   - Include user ID, timestamp, groups added/removed
   - Useful for compliance and debugging

5. **Atomic Operations**:
   - Use database transactions if caching group memberships
   - Ensure all-or-nothing updates to prevent inconsistent state

---

## Testing

### Test Cases

1. **Get User Groups**:
   - ✓ Returns empty array for new user
   - ✓ Returns correct groups for user with memberships
   - ✓ Returns 401 for invalid token

2. **Update User Groups**:
   - ✓ Successfully adds new groups
   - ✓ Successfully removes old groups
   - ✓ Handles adding and removing in same request
   - ✓ Returns 403 for unauthorized groups
   - ✓ Returns 400 for invalid input format
   - ✓ Handles Keycloak API errors gracefully
   - ✓ Is idempotent (same request twice = same result)

3. **Edge Cases**:
   - ✓ Empty groups array (removes all groups)
   - ✓ Duplicate groups in request (handled gracefully)
   - ✓ Groups that don't exist in Keycloak (creates them or errors)
   - ✓ Very long group names
   - ✓ Special characters in group paths

### Mock Backend for Development

For frontend development without backend, create a mock endpoint:

```javascript
// Mock implementation in frontend (for development only)
let mockUserGroups = [];

export const mockGetUserGroups = async () => {
  return mockUserGroups;
};

export const mockUpdateUserGroups = async (groups) => {
  mockUserGroups = groups;
  return {
    success: true,
    message: 'Groups updated (mock)',
    groups: mockUserGroups
  };
};
```

---

## Related Documentation

- `UNIFIED_CONFIG_API.md` - Describes the config endpoint that provides available groups
- `NODES_AND_GROUPS.md` - Details on group paths and node mapping
- Keycloak Admin API documentation
