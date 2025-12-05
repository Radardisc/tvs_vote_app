"""
User management API endpoints.

Provides endpoints for users to manage their own profile and settings,
including group memberships.
"""

import logging
from typing import List
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from fast_api.auth import get_current_user
from kc_admin import get_admin_client

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/user", tags=["user"])


# ============================================================================
# Request/Response Models
# ============================================================================

class UserGroupsResponse(BaseModel):
    """Response model for getting user's groups."""
    groups: List[str] = Field(
        description="List of group paths the user belongs to",
        json_schema_extra={"example": ["australia/victoria/ballarat@/council/elections", "sports/football@/teams/ManUnited"]}
    )


class UpdateUserGroupsRequest(BaseModel):
    """Request model for updating user's groups."""
    groups: List[str] = Field(
        description="Complete list of groups the user should belong to",
        json_schema_extra={"example": ["australia/victoria/ballarat@/council/elections", "dev@/test/votes"]}
    )


class UpdateUserGroupsResponse(BaseModel):
    """Response model for updating user's groups."""
    success: bool = Field(default=True)
    message: str = Field(json_schema_extra={"example": "Group memberships updated successfully"})
    groups: List[str] = Field(description="Current group memberships after update")
    added: List[str] = Field(description="Groups that were added")
    removed: List[str] = Field(description="Groups that were removed")


# ============================================================================
# Endpoints
# ============================================================================

@router.get("/groups", response_model=UserGroupsResponse)
async def get_user_groups(user=Depends(get_current_user)):
    """
    Get the authenticated user's current group memberships.

    Returns:
        List of group paths the user belongs to

    Example response:
        {
            "groups": [
                "australia/victoria/ballarat@/council/elections",
                "sports/football@/teams/ManUnited"
            ]
        }
    """
    user_id = user.get('user_id')

    if not user_id:
        raise HTTPException(
            status_code=401,
            detail={
                "error": "Unauthorized",
                "message": "Invalid user token",
                "status": 401
            }
        )

    try:
        # Get admin client
        admin_client = get_admin_client()

        # Fetch user's groups from Keycloak
        groups = admin_client.get_user_groups(user_id)

        logger.info(f"Retrieved {len(groups)} groups for user {user_id}")

        return {"groups": groups}

    except Exception as e:
        logger.error(f"Failed to get groups for user {user_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail={
                "error": "Server error",
                "message": "Failed to retrieve user groups",
                "status": 500
            }
        )


@router.put("/groups", response_model=UpdateUserGroupsResponse)
async def update_user_groups(
    request: UpdateUserGroupsRequest,
    user=Depends(get_current_user)
):
    """
    Update the authenticated user's group memberships.

    This is an atomic operation that replaces the user's entire group list.
    Groups not in the new list will be removed, and new groups will be added.

    Request body:
        {
            "groups": [
                "australia/victoria/ballarat@/council/elections",
                "sports/football@/teams/ManUnited"
            ]
        }

    Returns:
        Details about the update including which groups were added/removed

    Authorization:
        - User can only join groups they have permission to access
        - Available groups are determined by the config endpoint (based on user permissions)
        - Admins may be able to join any group (implementation-dependent)

    Note:
        User may need to re-login for group changes to appear in their token.
        Group memberships are embedded in the JWT at login time.
    """
    user_id = user.get('user_id')

    if not user_id:
        raise HTTPException(
            status_code=401,
            detail={
                "error": "Unauthorized",
                "message": "Invalid user token",
                "status": 401
            }
        )

    # Validate request
    if not isinstance(request.groups, list):
        raise HTTPException(
            status_code=400,
            detail={
                "error": "Invalid request",
                "message": "groups must be an array",
                "status": 400
            }
        )

    # TODO: Validate that all requested groups are in the user's available groups
    # This would require integration with the config endpoint or a separate
    # group authorization service. For now, we allow users to join any group.
    # In production, you should implement group access control here.

    # Example validation (commented out):
    # from fast_api.config_api import get_user_available_groups
    # available_groups = await get_user_available_groups(user)
    # invalid_groups = [g for g in request.groups if g not in available_groups]
    # if invalid_groups:
    #     raise HTTPException(
    #         status_code=403,
    #         detail={
    #             "error": "Forbidden",
    #             "message": f"You are not authorized to join these groups",
    #             "status": 403,
    #             "invalidGroups": invalid_groups
    #         }
    #     )

    try:
        # Get admin client
        admin_client = get_admin_client()

        # Update groups in Keycloak
        changes = admin_client.update_user_groups(user_id, request.groups)

        logger.info(
            f"Updated groups for user {user_id}: "
            f"added {len(changes['added'])}, removed {len(changes['removed'])}"
        )

        return {
            "success": True,
            "message": "Group memberships updated successfully",
            "groups": request.groups,
            "added": changes['added'],
            "removed": changes['removed']
        }

    except Exception as e:
        logger.error(f"Failed to update groups for user {user_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail={
                "error": "Server error",
                "message": "Failed to update Keycloak groups",
                "status": 500
            }
        )
