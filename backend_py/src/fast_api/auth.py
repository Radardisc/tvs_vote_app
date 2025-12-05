"""
Authentication module for FastAPI application.
Provides Keycloak-based authentication and user dependencies.
"""

import os
from dotenv import load_dotenv
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from fast_api.keycloak_auth import KeycloakAuth

# Load environment
env_file = os.getenv('ENV_FILE', '.env.local')
load_dotenv(env_file)

# Initialize HTTP Bearer security scheme
security = HTTPBearer()

# Initialize Keycloak auth (singleton)
_keycloak_auth = None


def get_keycloak_auth() -> KeycloakAuth:
    """Get or create the Keycloak auth instance"""
    global _keycloak_auth
    if _keycloak_auth is None:
        _keycloak_auth = KeycloakAuth.from_env(env_file)
    return _keycloak_auth


async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """
    FastAPI dependency for authentication.
    Validates the bearer token and returns user info with roles and power level.

    Usage:
        @router.get("/protected")
        async def protected_route(user = Depends(get_current_user)):
            print(f"User: {user['username']}, Power Level: {user['power_level']}")
            return {"user": user}

    Returns:
        {
            "user_id": str,
            "username": str,
            "email": str,
            "realm_roles": List[str],
            "client_roles": List[str],
            "all_roles": List[str],
            "groups": List[str],  # Keycloak groups (e.g., ["/admins", "/engineering"])
            "is_admin": bool,
            "power_level": int  # 100=admin, 50=manager, 10=user, 1=authenticated
        }
    """
    from fast_api.keycloak_auth import decode_token, get_user_info

    auth = get_keycloak_auth()
    token = credentials.credentials

    # Validate token via Keycloak introspection
    await auth.verify_token(token)

    # Decode JWT to extract user info and roles
    token_data = decode_token(token, auth.client_config, verify=False)

    # Extract structured user info with power level
    user_info = get_user_info(token_data, auth.client_config.client_id)

    return user_info


def require_admin(user: dict = Depends(get_current_user)):
    """
    Dependency to require admin role.

    Usage:
        @router.delete("/admin-only")
        async def admin_route(user = Depends(require_admin)):
            return {"message": "Admin access granted"}
    """
    if not user.get('is_admin'):
        raise HTTPException(
            status_code=403,
            detail="Admin privileges required"
        )
    return user


def require_power_level(min_level: int):
    """
    Factory function to create a dependency that requires minimum power level.

    Usage:
        @router.post("/managers-only")
        async def manager_route(user = Depends(require_power_level(50))):
            return {"message": f"Manager access granted to {user['username']}"}
    """
    def _check_power_level(user: dict = Depends(get_current_user)):
        if user.get('power_level', 0) < min_level:
            raise HTTPException(
                status_code=403,
                detail=f"Insufficient privileges. Required power level: {min_level}"
            )
        return user
    return _check_power_level


def require_role(required_role: str):
    """
    Factory function to create a dependency that requires a specific role.

    Usage:
        @router.get("/moderator-dashboard")
        async def mod_dashboard(user = Depends(require_role("moderator"))):
            return {"message": f"Welcome, moderator {user['username']}"}
    """
    def _check_role(user: dict = Depends(get_current_user)):
        if required_role not in user.get('all_roles', []):
            raise HTTPException(
                status_code=403,
                detail=f"Role '{required_role}' required"
            )
        return user
    return _check_role


def require_group(required_group: str):
    """
    Factory function to create a dependency that requires membership in a specific group.

    Usage:
        @router.get("/admin-panel")
        async def admin_panel(user = Depends(require_group("/admins"))):
            return {"message": f"Welcome to admin panel, {user['username']}"}
    """
    def _check_group(user: dict = Depends(get_current_user)):
        groups = user.get('groups', [])
        if required_group not in groups:
            raise HTTPException(
                status_code=403,
                detail=f"Group membership required: {required_group}"
            )
        return user
    return _check_group


def require_any_group(allowed_groups: list):
    """
    Factory function to create a dependency that requires membership in ANY of the specified groups.

    Usage:
        @router.get("/team-resources")
        async def team_resources(user = Depends(require_any_group(["/engineering", "/design"]))):
            return {"message": f"Welcome, {user['username']}"}
    """
    def _check_any_group(user: dict = Depends(get_current_user)):
        user_groups = set(user.get('groups', []))
        if not user_groups.intersection(allowed_groups):
            raise HTTPException(
                status_code=403,
                detail=f"Membership in one of these groups required: {', '.join(allowed_groups)}"
            )
        return user
    return _check_any_group


def is_in_group(user: dict, group_path: str) -> bool:
    """
    Check if user is member of a specific group.

    Args:
        user: User dict from get_current_user
        group_path: Group path to check (e.g., "/admins", "/engineering/backend")

    Returns:
        True if user is in the group, False otherwise
    """
    return group_path in user.get('groups', [])
