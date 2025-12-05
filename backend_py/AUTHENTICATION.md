# Authentication and Authorization

## Overview

The application uses Keycloak for authentication with JWT tokens. User permissions are determined by their roles, which are extracted from the JWT token and converted to a "power level" system.

## Power Levels

Users are assigned a power level based on their Keycloak roles:

| Power Level | Roles | Description |
|-------------|-------|-------------|
| 100 | admin, realm-admin, superuser | Full system access |
| 50 | manager, moderator, supervisor | Management privileges |
| 10 | user, member | Standard user access |
| 5 | guest | Limited read-only access |
| 1 | (any authenticated user) | Basic authenticated access |
| 0 | (no roles) | No access |

## User Information Structure

When a user authenticates, the `get_current_user` dependency returns:

```python
{
    "user_id": "uuid-string",
    "username": "johndoe",
    "email": "john@example.com",
    "name": "John Doe",
    "realm_roles": ["user", "manager"],          # Realm-level roles
    "client_roles": ["vote-admin"],              # Client-specific roles
    "all_roles": ["user", "manager", "vote-admin"], # Combined
    "is_admin": False,
    "power_level": 50
}
```

## Usage Examples

### Basic Authentication

```python
from fastapi import Depends
from fast_api.auth import get_current_user

@router.get("/protected")
async def protected_route(user = Depends(get_current_user)):
    return {
        "message": f"Hello {user['username']}",
        "power_level": user['power_level']
    }
```

### Require Admin Role

```python
from fast_api.auth import require_admin

@router.delete("/admin/delete-user")
async def delete_user(user = Depends(require_admin)):
    # Only users with admin/realm-admin/superuser roles can access
    return {"message": "User deleted"}
```

### Require Minimum Power Level

```python
from fast_api.auth import require_power_level

@router.post("/managers/create-report")
async def create_report(user = Depends(require_power_level(50))):
    # Only users with power level >= 50 (managers, admins) can access
    return {"message": f"Report created by {user['username']}"}
```

### Require Specific Role

```python
from fast_api.auth import require_role

@router.get("/moderator/dashboard")
async def moderator_dashboard(user = Depends(require_role("moderator"))):
    # Only users with the "moderator" role can access
    return {"message": "Moderator dashboard"}
```

### Custom Authorization Logic

```python
from fastapi import HTTPException, Depends
from fast_api.auth import get_current_user

@router.put("/votes/{vote_id}")
async def update_vote(
    vote_id: str,
    user = Depends(get_current_user)
):
    # Custom logic: users can edit their own votes, or admins can edit any
    vote = get_vote(vote_id)

    if vote.created_by != user['user_id'] and not user['is_admin']:
        raise HTTPException(
            status_code=403,
            detail="You can only edit your own votes"
        )

    # Update logic here
    return {"message": "Vote updated"}
```

## Configuring Roles in Keycloak

### Realm Roles

1. Go to Keycloak Admin Console
2. Select your realm
3. Click "Roles" in the left menu
4. Create roles: `admin`, `manager`, `user`, etc.
5. Assign roles to users via Users → Select User → Role Mappings

### Client Roles

1. Go to Clients → Select your client
2. Click "Roles" tab
3. Create client-specific roles
4. Assign via Users → Select User → Role Mappings → Client Roles

### Mapping Roles to Token

Ensure roles are included in the JWT token:

1. Go to Clients → Select your client → Client Scopes
2. Select a scope (e.g., `roles`)
3. Go to Mappers tab
4. Add/verify "realm roles" and "client roles" mappers

## Customizing Power Levels

Edit `src/fast_api/keycloak_auth.py`, function `calculate_power_level()`:

```python
def calculate_power_level(roles: List[str]) -> int:
    role_weights = {
        'admin': 100,
        'superuser': 100,
        'manager': 50,
        'moderator': 50,
        'power-user': 25,  # Add custom role
        'user': 10,
        'guest': 5
    }
    # ...
```

## Testing with Bearer Token

```bash
# Get a token from Keycloak
TOKEN=$(curl -X POST "http://localhost:8080/realms/your-realm/protocol/openid-connect/token" \
  -d "client_id=your-client" \
  -d "username=testuser" \
  -d "password=password" \
  -d "grant_type=password" | jq -r '.access_token')

# Use the token
curl -H "Authorization: Bearer $TOKEN" \
  http://localhost:8000/votes
```

## Security Notes

- Tokens are validated via Keycloak introspection for security
- JWT signature verification is optional (requires `pip install 'pyjwt[crypto]'`)
- All vote endpoints require authentication by default
- HTTPS should be used in production
- Token expiration is enforced by Keycloak
