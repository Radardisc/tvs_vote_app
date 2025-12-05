import os
from dotenv import load_dotenv

from fastapi import HTTPException
import requests
import jwt

from dataclasses import dataclass
from typing import List, Optional, Dict, Any

# PyJWKClient is optional - only needed for JWT signature verification
try:
    from jwt import PyJWKClient
    JWT_VERIFY_AVAILABLE = True
except ImportError:
    JWT_VERIFY_AVAILABLE = False

@dataclass
class KeycloakClientConfig:
    url: str
    realm: str
    client_id: str
    client_secret: Optional[str] = None
    cors_origins: Optional[List[str]] = None

    def get_token_payload(self, username: str, password: str) -> dict:
        """Create payload for token request"""
        payload = {
            'client_id': self.client_id,
            'grant_type': 'password',
            'username': username,
            'password': password
        }
        if self.client_secret:
            payload['client_secret'] = self.client_secret
        return payload

    def get_introspect_payload(self, token: str) -> dict:
        """Create payload for token introspection"""
        payload = {
            'client_id': self.client_id,
            'token': token
        }
        if self.client_secret:
            payload['client_secret'] = self.client_secret
        return payload

    def load_from_env(env_file: str):
        """Load Keycloak configuration from specified env file"""
        load_dotenv(env_file, override=True)
        
        # Split CORS origins string into list if present
        cors_str = os.getenv('CORS_ORIGINS')
        cors_origins = cors_str.split(',') if cors_str else None

        client_id = os.getenv('KEYCLOAK_CLIENT_ID', '')

        return KeycloakClientConfig(
            url=os.getenv('KEYCLOAK_URL', ''),
            realm=os.getenv('KEYCLOAK_REALM', ''),
            client_id=client_id,
            client_secret=os.getenv('KEYCLOAK_CLIENT_SECRET'),
            cors_origins=cors_origins
        )


class KeycloakAuth:
    def __init__(self, client_config: KeycloakClientConfig):
        self.client_config = client_config

    async def verify_token(self, authorization: str) -> dict:
        """
        Verify token and return user info including roles.

        Returns dict with:
        - username: str
        - user_id: str (sub claim)
        - realm_roles: List[str] - realm-level roles
        - client_roles: List[str] - client-specific roles
        - email: str (if available)
        - active: bool
        """
        try:
            token_data = validate_token(authorization, self.client_config)
            if not token_data or not token_data.get('active'):
                raise HTTPException(
                    status_code=401,
                    detail="Invalid or expired token"
                )
            return token_data
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(
                status_code=401,
                detail=f"Token validation failed: {str(e)}"
            )

    def from_env(env_file):
        return KeycloakAuth(KeycloakClientConfig.load_from_env(env_file))

def login_user(username: str, password: str, client_config: KeycloakClientConfig):
    token_url = f"{client_config.url}/realms/{client_config.realm}/protocol/openid-connect/token"
    
    payload = {
        'client_id': client_config.client_id,
        'grant_type': 'password',
        'username': username,
        'password': password
    }
    
    try:
        response = requests.post(token_url, data=payload)
        response.raise_for_status()
        tokens = response.json()
        # tokens contains: access_token, refresh_token, expires_in, etc.
        return tokens['access_token']
    except requests.RequestException as e:
        print(f"Login failed: {e}")
        return None
    

def validate_token(token: str, server_config: KeycloakClientConfig):
    introspect_url = f"{server_config.url}/realms/{server_config.realm}/protocol/openid-connect/token/introspect"

    payload = {
        'client_id': server_config.client_id,
        'client_secret': server_config.client_secret,
        'token': token
    }

    try:
        response = requests.post(introspect_url, data=payload)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as e:
        print(f"Token validation failed: {e}")
        return None


def decode_token(token: str, server_config: KeycloakClientConfig, verify: bool = False) -> Dict[str, Any]:
    """
    Decode JWT token to extract claims.

    Args:
        token: JWT token string
        server_config: Keycloak configuration
        verify: If True, verify signature using Keycloak's public keys (requires PyJWT[crypto])

    Returns:
        Dict containing token claims including roles

    Note:
        Signature verification requires: pip install "pyjwt[crypto]"
        Without it, tokens are decoded without signature verification (rely on introspection for validation)
    """
    try:
        if verify:
            if not JWT_VERIFY_AVAILABLE:
                raise ImportError(
                    "JWT signature verification requires PyJWKClient. "
                    "Install with: pip install 'pyjwt[crypto]'"
                )

            # Get Keycloak's public keys for signature verification
            jwks_url = f"{server_config.url}/realms/{server_config.realm}/protocol/openid-connect/certs"
            jwks_client = PyJWKClient(jwks_url)
            signing_key = jwks_client.get_signing_key_from_jwt(token)

            decoded = jwt.decode(
                token,
                signing_key.key,
                algorithms=["RS256"],
                audience=server_config.client_id,
                options={"verify_exp": True}
            )
        else:
            # Decode without verification (faster, but should validate via introspection)
            decoded = jwt.decode(token, options={"verify_signature": False})

        return decoded
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token has expired")
    except jwt.InvalidTokenError as e:
        raise HTTPException(status_code=401, detail=f"Invalid token: {str(e)}")


def extract_roles(token_data: Dict[str, Any], client_id: Optional[str] = None) -> Dict[str, List[str]]:
    """
    Extract roles from decoded token or introspection response.

    Returns:
        {
            "realm_roles": [...],  # Realm-level roles
            "client_roles": [...], # Client-specific roles
            "all_roles": [...]     # Combined list
        }
    """
    realm_roles = []
    client_roles = []

    # Extract realm roles
    if 'realm_access' in token_data and 'roles' in token_data['realm_access']:
        realm_roles = token_data['realm_access']['roles']

    # Extract client-specific roles
    if client_id and 'resource_access' in token_data:
        if client_id in token_data['resource_access']:
            if 'roles' in token_data['resource_access'][client_id]:
                client_roles = token_data['resource_access'][client_id]['roles']

    # Combine all roles
    all_roles = list(set(realm_roles + client_roles))

    return {
        "realm_roles": realm_roles,
        "client_roles": client_roles,
        "all_roles": all_roles
    }


def extract_groups(token_data: Dict[str, Any]) -> List[str]:
    """
    Extract groups from decoded token or introspection response.

    Returns:
        List of group paths (e.g., ["/admins", "/engineering/backend", "/users"])
    """
    groups = []

    # Extract groups from token
    # Keycloak includes groups in the 'groups' claim
    if 'groups' in token_data:
        groups = token_data['groups']

    return groups


def get_user_info(token_data: Dict[str, Any], client_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Extract user information, roles, and groups from token data.

    Returns structured user info:
        {
            "user_id": "...",
            "username": "...",
            "email": "...",
            "realm_roles": [...],
            "client_roles": [...],
            "all_roles": [...],
            "groups": [...],
            "is_admin": bool,
            "power_level": int
        }
    """
    roles_data = extract_roles(token_data, client_id)
    groups = extract_groups(token_data)

    # Determine power level based on roles
    power_level = calculate_power_level(roles_data['all_roles'])

    return {
        "user_id": token_data.get('sub'),
        "username": token_data.get('preferred_username') or token_data.get('username'),
        "email": token_data.get('email'),
        "name": token_data.get('name'),
        "realm_roles": roles_data['realm_roles'],
        "client_roles": roles_data['client_roles'],
        "all_roles": roles_data['all_roles'],
        "groups": groups,
        "is_admin": has_admin_role(roles_data['all_roles']),
        "power_level": power_level
    }


def has_admin_role(roles: List[str]) -> bool:
    """Check if user has admin privileges"""
    admin_roles = {'admin', 'realm-admin', 'superuser'}
    return bool(set(roles) & admin_roles)


def calculate_power_level(roles: List[str]) -> int:
    """
    Calculate a user's power level based on their roles.

    Power levels:
        100: admin/superuser
        50: manager/moderator
        10: user/member
        1: default authenticated user
        0: no roles
    """
    role_weights = {
        'admin': 100,
        'realm-admin': 100,
        'superuser': 100,
        'manager': 50,
        'moderator': 50,
        'supervisor': 50,
        'user': 10,
        'member': 10,
        'guest': 5
    }

    max_level = 0
    for role in roles:
        role_lower = role.lower()
        for key, weight in role_weights.items():
            if key in role_lower:
                max_level = max(max_level, weight)

    return max_level if max_level > 0 else 1  # Default to 1 for any authenticated user


def calculate_power_level_from_groups(groups: List[str]) -> int:
    """
    Calculate a user's power level based on their group memberships.

    Power levels:
        100: /admins or /superusers
        50: /managers, /moderators
        10: /users, /members
        1: any other authenticated group
        0: no groups

    Note: Group paths can be hierarchical (e.g., "/engineering/backend").
          This function checks if the group path contains the key pattern.
    """
    group_weights = {
        '/admins': 100,
        '/superusers': 100,
        '/admin': 100,
        '/managers': 50,
        '/moderators': 50,
        '/supervisors': 50,
        '/users': 10,
        '/members': 10,
        '/guests': 5
    }

    max_level = 0
    for group in groups:
        group_lower = group.lower()
        for key, weight in group_weights.items():
            # Check if the group path contains the key (handles hierarchical groups)
            if key in group_lower:
                max_level = max(max_level, weight)

    return max_level if max_level > 0 else 1  # Default to 1 for any authenticated user


def calculate_combined_power_level(roles: List[str], groups: List[str]) -> int:
    """
    Calculate power level based on both roles AND groups, taking the maximum.

    This allows for flexible authorization where power can come from either
    role-based or group-based assignments.

    Returns:
        The highest power level from either roles or groups
    """
    role_power = calculate_power_level(roles)
    group_power = calculate_power_level_from_groups(groups)
    return max(role_power, group_power)
