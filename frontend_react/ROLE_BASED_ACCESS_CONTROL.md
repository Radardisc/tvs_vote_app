# Role-Based Access Control (RBAC)

## Overview

The application now implements role-based access control using Keycloak roles. Users must have specific roles to access certain features.

## Implemented Roles

### `vote-creator`

**Purpose**: Allows users to create new votes

**Access granted to**:
- Create Vote menu item in sidebar
- Create Vote page/form

**How it works**:
- Users WITH `vote-creator` role: See "Create Vote" button in sidebar
- Users WITHOUT `vote-creator` role: Button is hidden completely

## Implementation Details

### 1. Role Extraction (Keycloak)

**File**: `src/auth/KeycloakAuthProvider.jsx:38-50`

Roles are extracted from the Keycloak JWT token when the user authenticates:

```javascript
// Extract roles from Keycloak token
const realmRoles = keycloak.tokenParsed?.realm_access?.roles || [];
const clientRoles = keycloak.tokenParsed?.resource_access?.[clientId]?.roles || [];
const allRoles = [...new Set([...realmRoles, ...clientRoles])];

setUser({
  username: keycloak.tokenParsed?.preferred_username,
  email: keycloak.tokenParsed?.email,
  name: keycloak.tokenParsed?.name,
  roles: allRoles,
});
```

**Sources**:
- **Realm roles**: `keycloak.tokenParsed.realm_access.roles`
- **Client roles**: `keycloak.tokenParsed.resource_access[clientId].roles`
- Both are combined and deduplicated

### 2. Development Mode

**File**: `src/auth/NoAuthProvider.jsx:11-16`

For development without Keycloak, the mock user automatically has the `vote-creator` role:

```javascript
const [user] = useState({
  username: 'dev-user',
  email: 'dev@localhost',
  name: 'Development User',
  roles: ['vote-creator'], // Given by default
});
```

To test WITHOUT the role, temporarily change this to:
```javascript
roles: [], // Remove vote-creator role
```

### 3. Dashboard Role Check

**File**: `src/pages/Dashboard.jsx:14-22`

The Dashboard checks for the role and conditionally renders the menu item:

```javascript
// Check if user has vote-creator role
const canCreateVote = user?.roles?.includes('vote-creator');

const menuItems = [
  { id: 'vote', label: 'View Votes', icon: Eye },
  // Only show if user has vote-creator role
  ...(canCreateVote ? [{ id: 'create-vote', label: 'Create Vote', icon: PlusCircle }] : []),
  { id: 'groups', label: 'My Groups', icon: Users },
];
```

**Protection**: Even if someone tries to access the view directly, it checks the role:
```javascript
{activeView === 'create-vote' && canCreateVote && <CreateVote voteAdapter={voteAdapter} />}
```

## Keycloak Configuration

### How to Assign the `vote-creator` Role

#### Option 1: Realm Role (Recommended)

1. **Login to Keycloak Admin Console**
   - URL: `http://localhost:8080` (or your Keycloak URL)
   - Use admin credentials

2. **Create the Role** (if it doesn't exist):
   - Navigate to: Realm → Roles
   - Click "Create Role"
   - Role Name: `vote-creator`
   - Description: "Allows users to create votes"
   - Click "Save"

3. **Assign to User**:
   - Navigate to: Users → [Select User]
   - Go to "Role Mapping" tab
   - Click "Assign role"
   - Find and select `vote-creator`
   - Click "Assign"

#### Option 2: Client Role

1. **Navigate to Client**:
   - Clients → `tfs_user_web_app` (or your client ID)
   - Go to "Roles" tab

2. **Create Role**:
   - Click "Create Role"
   - Role Name: `vote-creator`
   - Click "Save"

3. **Assign to User**:
   - Users → [Select User] → Role Mapping
   - Click "Assign role"
   - Filter by client: `tfs_user_web_app`
   - Select `vote-creator`
   - Click "Assign"

### Verify Role in Token

After assigning the role, you can verify it's in the token:

1. **Login to the application**
2. **Open browser DevTools** (F12)
3. **Go to Console tab**
4. **Look for log**: `[KeycloakAuthProvider] User roles: ['vote-creator', ...]`

## User Object Structure

After authentication, the user object contains:

```javascript
{
  username: "john.doe",
  email: "john.doe@example.com",
  name: "John Doe",
  roles: ["vote-creator", "offline_access", "uma_authorization", ...]
}
```

**Access in components**:
```javascript
import { useAuth } from '../auth';

const MyComponent = () => {
  const { user } = useAuth();

  const canCreate = user?.roles?.includes('vote-creator');

  if (canCreate) {
    // Show create button
  }
};
```

## Adding More Roles

To add additional role-based features:

### 1. Define the Role in Keycloak

Create a new role (e.g., `vote-admin`, `results-viewer`, etc.)

### 2. Check the Role in Components

```javascript
const { user } = useAuth();

const canManageUsers = user?.roles?.includes('vote-admin');
const canViewResults = user?.roles?.includes('results-viewer');
```

### 3. Conditionally Render Features

```javascript
// Hide/show menu items
const menuItems = [
  { id: 'votes', label: 'Votes', icon: Eye },
  ...(canCreate ? [{ id: 'create', label: 'Create', icon: Plus }] : []),
  ...(canManageUsers ? [{ id: 'users', label: 'Users', icon: Users }] : []),
];

// Protect routes/views
{activeView === 'users' && canManageUsers && <UserManagement />}

// Disable buttons
<button disabled={!canDelete}>Delete Vote</button>
```

## Security Notes

### ⚠️ Frontend Authorization is NOT Security

**Important**: Frontend role checks are for UX only. They hide UI elements from users who shouldn't access them, but do NOT provide security.

**Always implement backend authorization**:
- Check roles in backend API endpoints
- Validate JWT tokens server-side
- Never trust frontend role checks alone

**Example backend check** (pseudocode):
```python
@app.route('/api/votes', methods=['POST'])
@require_role('vote-creator')
def create_vote():
    # Only executed if user has vote-creator role
    pass
```

### Frontend = UX, Backend = Security

| Layer | Purpose | Implementation |
|-------|---------|----------------|
| **Frontend** | Hide UI elements users can't use | `user.roles.includes('vote-creator')` |
| **Backend** | Enforce actual access control | Check JWT claims, validate roles |

## Troubleshooting

### "Create Vote" button not showing

**Possible causes**:

1. **User doesn't have role**:
   - Check Keycloak: User → Role Mapping
   - Ensure `vote-creator` is assigned

2. **Role not in token**:
   - Check browser console for: `[KeycloakAuthProvider] User roles:`
   - If role is missing, try logging out and back in
   - Role assignments require new token (re-login)

3. **Token not refreshed**:
   - Keycloak tokens cache for some time
   - Logout and login again to get fresh token

4. **Using NoAuth mode**:
   - Check `src/auth/NoAuthProvider.jsx`
   - Ensure dev user has `roles: ['vote-creator']`

### Role appears in Keycloak but not in app

**Solution**: Logout and login again. Roles are embedded in the JWT token at login time, not fetched dynamically.

### Testing without the role

**Temporarily remove role** in `NoAuthProvider.jsx`:
```javascript
roles: [], // No roles for testing
```

Or create a separate Keycloak user without the role.

## Future Enhancements

Potential role-based features to add:

- `vote-admin` - Manage all votes, users, and settings
- `results-viewer` - View vote results before voting closes
- `moderator` - Delete inappropriate votes/comments
- `group-admin` - Manage group memberships
- `analytics-viewer` - Access analytics dashboard

Each follows the same pattern:
1. Create role in Keycloak
2. Assign to users
3. Check `user.roles.includes('role-name')` in frontend
4. Enforce on backend API
