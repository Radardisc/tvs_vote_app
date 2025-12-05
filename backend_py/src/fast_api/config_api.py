"""
Unified Configuration API
Provides frontend with all configuration based on subdomain and user auth.
Reads configuration from static JSON files in config/ directory.
"""

import os
import json
from pathlib import Path
from fastapi import APIRouter, Depends, Query, HTTPException
from typing import Optional, List, Dict, Any
from pydantic import BaseModel

from fast_api.auth import get_current_user
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

router = APIRouter()
security = HTTPBearer(auto_error=False)


# ============================================================================
# Response Models
# ============================================================================

class AuthConfig(BaseModel):
    enabled: bool
    provider: str  # "keycloak" or "none"
    keycloakUrl: Optional[str] = None
    realm: Optional[str] = None
    clientId: Optional[str] = None
    realmStrategy: str  # "static", "subdomain", or "user-selected"


class VotingGroup(BaseModel):
    value: str  # Group identifier in "node@/group/path" format
    label: str
    description: Optional[str] = None


class RegionConfig(BaseModel):
    name: str
    subdomain: str
    availableGroups: List[VotingGroup]


class RealmOption(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    keycloakUrl: str
    clientId: str
    icon: Optional[str] = None


class UnifiedConfig(BaseModel):
    auth: AuthConfig
    region: RegionConfig
    availableRealms: Optional[List[RealmOption]] = None


# ============================================================================
# Configuration Loading
# ============================================================================

def get_config_dir() -> Path:
    """Get the configuration directory path."""
    # Can be overridden with environment variable
    config_dir = os.getenv('CONFIG_DIR', 'config')
    return Path(config_dir)


def load_cluster_config(subdomain: str) -> Dict[str, Any]:
    """
    Load cluster configuration from JSON file.

    Looks for files in this order:
    1. {subdomain}@config.json (e.g., "utah.us@config.json")
    2. localhost@config.json (fallback for development)

    Raises HTTPException if no config found.
    """
    config_dir = get_config_dir()

    # Try to load subdomain-specific config
    config_file = config_dir / f"{subdomain}@config.json"

    if not config_file.exists():
        # Fallback to localhost config for development
        config_file = config_dir / "localhost@config.json"

        if not config_file.exists():
            raise HTTPException(
                status_code=404,
                detail={
                    "error": "Region not found",
                    "subdomain": subdomain,
                    "message": f"No configuration found for subdomain '{subdomain}'"
                }
            )

    try:
        with open(config_file, 'r') as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        raise HTTPException(
            status_code=500,
            detail={
                "error": "Configuration error",
                "message": f"Invalid JSON in config file: {e}"
            }
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail={
                "error": "Configuration error",
                "message": f"Failed to load config: {e}"
            }
        )


def filter_groups_by_user(
    default_groups: List[Dict[str, Any]],
    user: Optional[dict],
    mapping_config: Dict[str, Any]
) -> List[VotingGroup]:
    """
    Filter available groups based on user's Keycloak groups.

    If userGroupMapping is disabled or user is not authenticated,
    returns defaultGroups.

    If enabled, maps user's Keycloak groups to voting groups.
    """
    if not mapping_config.get('enabled', False) or not user:
        # Return default groups
        return [VotingGroup(**group) for group in default_groups]

    # Map from Keycloak groups
    if mapping_config.get('mapFromKeycloakGroups', False):
        user_groups = user.get('groups', [])
        group_prefix = mapping_config.get('groupPrefix', '')

        voting_groups = []

        for kc_group in user_groups:
            # If there's a prefix filter, only include groups with that prefix
            if group_prefix and not kc_group.startswith(group_prefix):
                continue

            # Keycloak group path is used directly as voting group
            value = kc_group

            # Create label from path
            path_parts = kc_group.split('/')
            label = ' / '.join(part.replace('_', ' ').title() for part in path_parts if part)

            voting_groups.append(VotingGroup(
                value=value,
                label=label,
                description=f"Voting in {label}"
            ))

        # If user has groups, return them; otherwise fallback to defaults
        return voting_groups if voting_groups else [VotingGroup(**group) for group in default_groups]

    # No mapping - return defaults
    return [VotingGroup(**group) for group in default_groups]


# ============================================================================
# API Endpoint
# ============================================================================

@router.get("/config", response_model=UnifiedConfig)
async def get_config(
    subdomain: str = Query(..., description="Detected subdomain from frontend"),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)
):
    """
    Get unified configuration for the frontend.

    Reads configuration from static JSON files in config/ directory.
    File format: {subdomain}@config.json (e.g., "localhost@config.json")

    Returns auth config, region info, and available voting groups.
    Filters groups based on user's token if provided.

    Path: GET /api/config?subdomain={subdomain}
    """
    # Load cluster configuration
    cluster_config = load_cluster_config(subdomain)

    # Get user info if authenticated
    user = None
    if credentials:
        try:
            from fast_api.keycloak_auth import KeycloakAuth, decode_token, get_user_info
            from fast_api.auth import get_keycloak_auth

            auth = get_keycloak_auth()
            token = credentials.credentials

            # Validate token
            await auth.verify_token(token)

            # Decode and extract user info
            token_data = decode_token(token, auth.client_config, verify=False)
            user = get_user_info(token_data, auth.client_config.client_id)
        except Exception as e:
            # If token validation fails, continue without user info
            # This allows the endpoint to work for unauthenticated requests
            pass

    # Build auth config from cluster config
    auth_config = AuthConfig(**cluster_config['auth'])

    # Build region config with filtered groups
    region_data = cluster_config['region']
    default_groups = region_data.get('defaultGroups', [])
    mapping_config = cluster_config.get('userGroupMapping', {'enabled': False})

    available_groups = filter_groups_by_user(default_groups, user, mapping_config)

    region_config = RegionConfig(
        name=region_data['name'],
        subdomain=region_data['subdomain'],
        availableGroups=available_groups
    )

    # Build response
    response = UnifiedConfig(
        auth=auth_config,
        region=region_config
    )

    # Add available realms if present in config
    if 'availableRealms' in cluster_config:
        response.availableRealms = [
            RealmOption(**realm) for realm in cluster_config['availableRealms']
        ]

    return response
