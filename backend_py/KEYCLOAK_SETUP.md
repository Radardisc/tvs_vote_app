# Keycloak Setup for Group Management and Role-Based Access Control

This guide explains how to configure Keycloak to support:
1. Group management via API (users can join/leave groups)
2. Role-based access control (e.g., `vote-creator` role)

## Prerequisites

- Keycloak server running (e.g., http://localhost:8080)
- Admin access to Keycloak Admin Console
- Realm created (e.g., `tvs_vote_app`)
- Client created (e.g., `tvs_vote_app_server_client`)

## Step 1: Enable Service Account for the Client

The backend needs to manage user groups via Keycloak Admin API. Instead of storing separate admin credentials, we use the existing client with a **service account**.

### 1.1 Configure Client Authentication

1. **Login to Keycloak Admin Console**
   - URL: http://localhost:8080
   - Use admin credentials

2. **Navigate to your client**:
   - Realm: `tvs_vote_app` (or your realm name)
   - Clients → `tvs_vote_app_server_client` (or your client ID)

3. **Enable Service Account**:
   - Go to **Settings** tab
   - **Client authentication**: Turn **ON**
   - **Authorization**: Turn **OFF** (not needed for this use case)
   - **Authentication flow**: Check **Service accounts roles**
   - Click **Save**

### 1.2 Assign Service Account Roles

After enabling service account, assign the necessary admin roles:

1. **Go to Service Account Roles tab**:
   - Still in your client configuration
   - Click the **Service account roles** tab

2. **Assign realm-management roles**:
   - Click **Assign role**
   - **Filter by clients**: Select `realm-management` from the dropdown
   - Find and select these roles:
     - `manage-users` (REQUIRED - allows managing user group memberships)
     - `view-users` (REQUIRED - allows viewing user details)
     - `query-users` (recommended - allows searching for users)
   - Click **Assign**

3. **Assign account roles** (REQUIRED for group removal):
   - Click **Assign role** again
   - **Filter by clients**: Select `account` from the dropdown
   - Find and select:
     - `manage-account` (REQUIRED - allows managing user accounts including group removal)
   - Click **Assign**

4. **Verify roles are assigned**:
   - You should see at least these roles under "Assigned roles":
     - `manage-users` (realm-management)
     - `view-users` (realm-management)
     - `manage-account` (account)

**Note**: The role previously mentioned as `manage-groups` does not exist in most Keycloak versions. The combination of `manage-users` and `manage-account` provides the necessary permissions for group management.

## Step 2: Create the `vote-creator` Role

Users must have the `vote-creator` role to create votes.

### Option A: Realm Role (Recommended)

1. **Navigate to Realm Roles**:
   - Realm → Roles
   - Click **Create Role**

2. **Create the role**:
   - **Role name**: `vote-creator`
   - **Description**: "Allows users to create votes"
   - Click **Save**

3. **Assign to users**:
   - Users → [Select a user]
   - **Role mapping** tab
   - Click **Assign role**
   - Find and select `vote-creator`
   - Click **Assign**

### Option B: Client Role (Alternative)

1. **Navigate to Client Roles**:
   - Clients → `tvs_vote_app_server_client`
   - **Roles** tab
   - Click **Create role**

2. **Create the role**:
   - **Role name**: `vote-creator`
   - **Description**: "Allows users to create votes"
   - Click **Save**

3. **Assign to users**:
   - Users → [Select a user]
   - **Role mapping** tab
   - Click **Assign role**
   - **Filter by clients**: Select your client
   - Find and select `vote-creator`
   - Click **Assign**

## Step 3: Create Groups (Optional)

If you want to pre-create groups for users to join:

1. **Navigate to Groups**:
   - Realm → Groups
   - Click **Create group**

2. **Create a group**:
   - **Name**: The group path segment (e.g., "australia" or "sports")
   - Click **Create**

3. **Create hierarchical groups**:
   - Select parent group
   - Click **Create subgroup**
   - Enter subgroup name
   - Click **Create**

**Note**: Groups will be automatically created when users join them via the API, so pre-creating is optional.

### Group Path Format

Groups follow the format: `node@/group/path`

Examples:
- `australia/victoria/ballarat@/council/elections`
- `sports/football@/teams/ManUnited`
- `dev@/test/votes`

In Keycloak, these can be stored as:
- **Flat**: Single group with full path as name
- **Hierarchical**: Nested groups following the path structure

The backend will create groups as needed when users join them.

## Step 4: Verify Configuration

### 4.1 Test Service Account Authentication

You can test the service account works:

```bash
# Get service account token
curl -X POST "http://localhost:8080/realms/tvs_vote_app/protocol/openid-connect/token" \
  -d "client_id=tvs_vote_app_server_client" \
  -d "client_secret=YOUR_CLIENT_SECRET" \
  -d "grant_type=client_credentials"
```

You should get an access token in response.

### 4.2 Test Admin API Access

Using the token from above, test you can access Admin API:

```bash
# List groups (replace TOKEN with the access_token from above)
curl -X GET "http://localhost:8080/admin/realms/tvs_vote_app/groups" \
  -H "Authorization: Bearer TOKEN"
```

You should get a list of groups (or empty array if none exist).

### 4.3 Test Role is in User Token

1. Login as a user with `vote-creator` role
2. Check browser console for: `[KeycloakAuthProvider] User roles:`
3. Verify `vote-creator` appears in the roles list

## Step 5: Test the Endpoints

Once configured, test the backend endpoints:

### Get User Groups

```bash
# Get current user's groups
curl -X GET "http://localhost:8000/api/user/groups" \
  -H "Authorization: Bearer YOUR_USER_TOKEN"
```

### Update User Groups

```bash
# Update user's groups
curl -X PUT "http://localhost:8000/api/user/groups" \
  -H "Authorization: Bearer YOUR_USER_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "groups": [
      "australia/victoria/ballarat@/council/elections",
      "sports/football@/teams/ManUnited"
    ]
  }'
```

### Create Vote (requires vote-creator role)

```bash
# Create a vote
curl -X POST "http://localhost:8000/api/v1/votes" \
  -H "Authorization: Bearer YOUR_USER_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Test Vote",
    "type": "single_choice",
    "start_time": "2025-12-01T10:00:00Z",
    "end_time": "2025-12-01T18:00:00Z",
    "options": {
      "options": ["Option A", "Option B", "Option C"]
    }
  }'
```

## Troubleshooting

### Error: "Failed to authenticate with Keycloak"

**Cause**: Service account not configured or client secret incorrect

**Solution**:
1. Verify `KEYCLOAK_CLIENT_SECRET` in `.env.local` matches Keycloak
2. Check service account is enabled (Client authentication = ON)
3. Verify grant type "Service accounts roles" is checked

### Error: "Failed to retrieve user groups"

**Cause**: Service account doesn't have necessary roles

**Solution**:
1. Go to client → Service account roles tab
2. Verify these roles are assigned:
   - `manage-users` (from realm-management)
   - `view-users` (from realm-management)
   - `manage-account` (from account)
3. Make sure you checked both `realm-management` and `account` client filters

### Error: "You must have the 'vote-creator' role to create votes"

**Cause**: User doesn't have the role or token not refreshed

**Solution**:
1. Check user has `vote-creator` role in Keycloak
2. Logout and login again (roles are embedded in token at login time)
3. Check browser console for role list

### Groups not appearing after update

**Cause**: Token not refreshed after group changes

**Solution**:
- Groups are embedded in JWT at login time
- User must logout and login to see updated groups in token
- Or implement token refresh mechanism

## Security Notes

1. **Service Account Permissions**: Only grant the minimum necessary roles:
   - `manage-users` (realm-management)
   - `view-users` (realm-management)
   - `manage-account` (account)
2. **Client Secret**: Keep the client secret secure, never commit to version control
3. **Group Validation**: The backend should validate users can only join groups they have permission for
4. **Rate Limiting**: Implement rate limiting on group update endpoints to prevent abuse
5. **Audit Logging**: Log all group membership changes for compliance

## Additional Resources

- [Keycloak Service Accounts](https://www.keycloak.org/docs/latest/server_admin/#_service_accounts)
- [Keycloak Admin REST API](https://www.keycloak.org/docs-api/latest/rest-api/)
- [Keycloak Role-Based Access Control](https://www.keycloak.org/docs/latest/server_admin/#_role_mappings)
