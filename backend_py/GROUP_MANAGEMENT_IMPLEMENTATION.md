# Group Management and Role-Based Access Control Implementation Summary

## Overview

This document summarizes the implementation of group management endpoints and role-based access control for the TVS Vote Backend application.

## What Was Implemented

### 1. Group Management API Endpoints

**Location**: `src/fast_api/user_api.py`

Two new endpoints were added to allow users to manage their Keycloak group memberships:

#### GET /api/user/groups
Retrieves the authenticated user's current group memberships from Keycloak.

**Request**:
```bash
GET /api/user/groups
Authorization: Bearer {user_token}
```

**Response**:
```json
{
  "groups": [
    "/australia/victoria/ballarat",
    "/sports/football"
  ]
}
```

#### PUT /api/user/groups
Updates the user's group memberships atomically (replaces entire group list).

**Request**:
```bash
PUT /api/user/groups
Authorization: Bearer {user_token}
Content-Type: application/json

{
  "groups": [
    "/australia/victoria/ballarat",
    "/sports/football",
    "/dev"
  ]
}
```

**Response**:
```json
{
  "success": true,
  "message": "Group memberships updated successfully",
  "groups": ["/australia/victoria/ballarat", "/sports/football", "/dev"],
  "added": ["/dev"],
  "removed": []
}
```

### 2. Keycloak Admin Client

**Location**: `src/kc_admin.py`

A new Keycloak Admin API client was implemented to manage user groups programmatically.

**Key Features**:
- Uses **client credentials (service account)** authentication
- Reuses existing `KEYCLOAK_CLIENT_ID` and `KEYCLOAK_CLIENT_SECRET`
- No separate admin credentials required
- Supports hierarchical group creation
- Handles group path formats like `/australia/victoria/ballarat`

**Key Methods**:
- `get_user_groups(user_id)` - Get user's current groups
- `add_user_to_group(user_id, group_path)` - Add user to a group
- `remove_user_from_group(user_id, group_path)` - Remove user from a group
- `update_user_groups(user_id, new_groups)` - Atomic update of all groups
- `get_user_by_username(username)` - Look up user by username

### 3. Role-Based Access Control

**Location**: `src/fast_api/spec_vote_api.py` (line 195-209)

Added `vote-creator` role requirement to the create vote endpoint.

**Implementation**:
```python
# Check if user has vote-creator role
user_roles = user.get('all_roles', [])
if 'vote-creator' not in user_roles:
    raise HTTPException(
        status_code=403,
        detail={
            "error": "Insufficient privileges",
            "status": 403,
            "details": {
                "message": "You must have the 'vote-creator' role to create votes",
                "required_role": "vote-creator"
            }
        }
    )
```

**Affected Endpoint**: `POST /api/v1/votes`

Users without the `vote-creator` role receive a 403 Forbidden error when attempting to create votes.

## Keycloak Configuration Required

### Service Account Roles

The Keycloak client (`tvs_vote_app_server_client`) must have service account enabled with these roles:

**From realm-management client**:
- ✅ `manage-users` (REQUIRED - manages user group memberships)
- ✅ `view-users` (REQUIRED - views user details)
- ⚠️ `query-users` (recommended - searches for users)

**From account client**:
- ✅ `manage-account` (REQUIRED - manages user accounts including group removal)

**Note**: The `manage-groups` role mentioned in some Keycloak documentation does not exist in most versions. The combination of `manage-users` and `manage-account` provides sufficient permissions.

### User Role for Vote Creation

Create a `vote-creator` role (either realm-level or client-level) and assign it to users who should be able to create votes.

**See `KEYCLOAK_SETUP.md` for detailed step-by-step configuration instructions.**

## Testing

### Integration Tests

**Location**: `test/test_group_management.py`, `test/test_simple_group.py`

Comprehensive integration tests were created to verify:

✅ Service account authentication
✅ Getting user groups
✅ Adding single and multiple groups
✅ Removing groups
✅ Atomic group updates
✅ Hierarchical group support
✅ Idempotent operations

**Run tests**:
```bash
ENV_FILE=.env.local ./venv/bin/python -m pytest test/test_group_management.py -v
```

**Test Results**: All 10 tests pass ✅

## Architecture Decisions

### 1. Why Service Account Instead of Admin Credentials?

**Decision**: Use client credentials (service account) for Keycloak Admin API access.

**Rationale**:
- ✅ More secure (no need to store admin password)
- ✅ Simpler (reuses existing client configuration)
- ✅ Better practice (service accounts with limited permissions)
- ✅ Easier to manage (single client for auth + admin operations)

### 2. Why PUT Instead of POST for Group Updates?

**Decision**: Use `PUT /api/user/groups` with complete group list.

**Rationale**:
- ✅ **Atomic**: All changes in one transaction
- ✅ **Idempotent**: Same request = same result (safe to retry)
- ✅ **Simple**: Frontend has complete state, just send it
- ✅ **No race conditions**: Server has full picture
- ✅ **Clear semantics**: "This IS my group list"

**Trade-off**: Sends entire list even for single change, but group lists are typically small (< 50 groups).

### 3. Group Finding Strategy

**Decision**: Get all groups and filter client-side instead of using Keycloak's search API.

**Rationale**:
- ✅ Keycloak's `?search=` parameter is unreliable for exact matches
- ✅ Supports hierarchical group structures
- ✅ Works across all Keycloak versions
- ✅ Handles 409 Conflict errors gracefully

**Trade-off**: Less efficient for realms with thousands of groups, but acceptable for most deployments.

## Files Created

1. **src/kc_admin.py** - Keycloak Admin API client (370 lines)
2. **src/fast_api/user_api.py** - Group management API endpoints (170 lines)
3. **test/test_group_management.py** - Comprehensive integration tests (330 lines)
4. **test/test_simple_group.py** - Simple focused test (66 lines)
5. **test/diagnose_keycloak.py** - Diagnostic script for troubleshooting (150 lines)
6. **KEYCLOAK_SETUP.md** - Complete Keycloak configuration guide (280 lines)
7. **GROUP_MANAGEMENT_IMPLEMENTATION.md** - This document

## Files Modified

1. **src/fast_api/app.py** - Registered user_api router
2. **src/fast_api/spec_vote_api.py** - Added vote-creator role check
3. **.env.local** - Updated comments with correct role requirements

## Environment Variables

No new environment variables required! The implementation reuses existing Keycloak configuration:

```bash
KEYCLOAK_URL=http://localhost:8080
KEYCLOAK_REALM=tvs_vote_app
KEYCLOAK_CLIENT_ID=tvs_vote_app_server_client
KEYCLOAK_CLIENT_SECRET=qudXH10N5jTpkIizGL5SZiLUEHYJTn1j
```

## Integration with Frontend

The backend endpoints match the frontend's expectations (see `../tvs_vote_app_frontend_react/GROUP_MANAGEMENT_API.md`):

**Frontend Components**:
- `src/services/groupService.js` - Calls `/api/user/groups`
- `src/components/GroupSelector.jsx` - UI for managing groups
- `src/pages/Groups.jsx` - Groups management page

**User Flow**:
1. User clicks "My Groups" in dashboard
2. Frontend fetches user's groups via `GET /api/user/groups`
3. Fetches available groups from config endpoint
4. User selects/deselects groups in UI
5. Frontend calls `PUT /api/user/groups` with new list
6. Backend updates Keycloak group memberships
7. User sees success message

**Note**: Users need to re-login for group changes to appear in their JWT token.

## Security Considerations

1. **Service Account Permissions**: Only grant minimum necessary roles
2. **Client Secret**: Keep secure, never commit to version control
3. **Group Validation**: Backend should validate users can only join authorized groups
4. **Rate Limiting**: Recommended for group update endpoints
5. **Audit Logging**: Log all group membership changes for compliance
6. **Frontend != Security**: Always enforce authorization on backend

## Known Limitations

1. **Token Refresh**: Group changes don't appear in user's token until re-login
2. **Hierarchical Groups**: Parent groups remain when removing user from leaf groups
3. **Large Realms**: Group finding may be slow with thousands of groups (needs pagination)
4. **No Group Validation**: Currently allows users to join any group (validation recommended)

## Future Enhancements

1. **Group Access Control**: Validate users can only join permitted groups
2. **Token Refresh**: Auto-refresh tokens after group changes
3. **Pagination**: Support realms with thousands of groups
4. **Batch Operations**: Optimize for bulk group updates
5. **Group Metadata**: Return group descriptions, member counts, etc.
6. **Group Wildcards**: Support patterns like `sports/*` for bulk selection

## Troubleshooting

### Groups not removing
- **Cause**: Missing `manage-account` role from `account` client
- **Solution**: Add `manage-account` role to service account

### 409 Conflict errors
- **Cause**: Group already exists from previous operations
- **Solution**: Implementation handles this automatically now

### Service account authentication fails
- **Cause**: Service account not enabled or wrong credentials
- **Solution**: Verify "Client authentication = ON" and check client secret

See **KEYCLOAK_SETUP.md** for complete troubleshooting guide.

## Success Metrics

✅ All 10 integration tests pass
✅ Service account authentication works
✅ Can add users to groups
✅ Can remove users from groups
✅ Can update groups atomically
✅ Supports hierarchical groups
✅ Role-based access control enforced
✅ Frontend integration ready

## Documentation

- **KEYCLOAK_SETUP.md** - Step-by-step Keycloak configuration
- **GROUP_MANAGEMENT_IMPLEMENTATION.md** - This summary (you are here)
- **Frontend**: `../tvs_vote_app_frontend_react/GROUP_MANAGEMENT_API.md`
- **Frontend**: `../tvs_vote_app_frontend_react/GROUP_SELECTOR_IMPLEMENTATION.md`
- **Frontend**: `../tvs_vote_app_frontend_react/ROLE_BASED_ACCESS_CONTROL.md`

## Quick Start

1. **Configure Keycloak** (see KEYCLOAK_SETUP.md):
   - Enable service account for client
   - Assign `manage-users`, `view-users` (realm-management)
   - Assign `manage-account` (account)
   - Create `vote-creator` role
   - Assign `vote-creator` to users

2. **Start the server**:
   ```bash
   ENV_FILE=.env.local uvicorn src.main:app --reload
   ```

3. **Test the endpoints**:
   ```bash
   # Get user groups
   curl -H "Authorization: Bearer $TOKEN" http://localhost:8000/api/user/groups

   # Update user groups
   curl -X PUT -H "Authorization: Bearer $TOKEN" \
        -H "Content-Type: application/json" \
        -d '{"groups": ["/test_group"]}' \
        http://localhost:8000/api/user/groups
   ```

4. **Run tests**:
   ```bash
   ENV_FILE=.env.local pytest test/test_group_management.py -v
   ```

## Support

For issues or questions:
- Check **KEYCLOAK_SETUP.md** troubleshooting section
- Run `test/diagnose_keycloak.py` for diagnostic information
- Review test cases in `test/test_group_management.py` for usage examples

## License

Same as main project.
