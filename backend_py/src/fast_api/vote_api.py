"""
Unified API endpoints for the voting system.
Combines spec-compliant endpoints with legacy endpoints under /api/v1/votes.
"""

import os
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime, timezone
from uuid import UUID
from pydantic import BaseModel, Field

from db.database import get_db
from db.models import VoteStatus
from fast_api.auth import get_current_user
from db.queries import (
    get_votes_by_time_status,
    get_vote_by_uuid,
    create_simple_vote,
    preempt_vote,
    delete_vote,
    cancel_vote as db_cancel_vote,
    update_vote_tvs_started,
    create_vote_with_lifecycle,
    cancel_vote,
    get_votes_for_departments_with_status,
    get_votes_by_creator,
    get_votes_scheduled_for_month
)
from results_calculator import get_aggregated_results
from vote_types import (
    VoteCreateRequest,
    VoteResponse,
    VoteActionRequest,
    VoteActionResponse
)
import logging

logger = logging.getLogger(__name__)

# Spec-compliant API at root level /votes
# Legacy API endpoints are included below for backwards compatibility
router = APIRouter()


# ============================================================================
# Request/Response Models (Legacy)
# ============================================================================

class VoteOptionsBase(BaseModel):
    department_path: str
    scheduled_start: datetime
    scheduled_end: datetime
    source: str
    schema_version: str
    vote_type: str
    vote_version_id: str
    vote_options: dict
    external_id: Optional[UUID] = None
    vote_metadata: Optional[dict] = None


class VoteCancelRequest(BaseModel):
    cancellation_source: str


class DepartmentStatusRequest(BaseModel):
    department_paths: List[str]
    statuses: List[VoteStatus]


class MonthRequest(BaseModel):
    year: int
    month: int


# ============================================================================
# Helper Functions
# ============================================================================

def serialize_vote_response(vote) -> dict:
    """
    Convert Vote model to API response format matching spec.
    """
    # Get aggregated results if they exist
    aggregated = get_aggregated_results(vote.vote_results) if vote.vote_results else None

    return {
        "vote_uuid": str(vote.id),
        "title": vote.title,
        "type": vote.vote_type,
        "start_time": vote.lifecycle.scheduled_start.isoformat() + "Z",
        "end_time": vote.lifecycle.scheduled_end.isoformat() + "Z",
        "options": vote.vote_options,
        "results": aggregated
    }


# ============================================================================
# Spec-Compliant Endpoints
# ============================================================================

@router.get("/votes", response_model=List[VoteResponse])
async def get_votes_by_status(
    status: str = Query(..., description="Vote status: active, future, or past"),
    db: Session = Depends(get_db),
    user = Depends(get_current_user)
):
    """
    Get votes by time-based status.
    Path: GET /api/v1/votes?status={active|future|past}

    - **active**: current_time >= start_time AND current_time < end_time
    - **future**: current_time < start_time
    - **past**: current_time >= end_time
    """
    if status not in ['active', 'future', 'past']:
        raise HTTPException(
            status_code=400,
            detail={
                "error": f"Invalid status: {status}",
                "status": 400,
                "details": {"valid_statuses": ["active", "future", "past"]}
            }
        )

    try:
        votes = await get_votes_by_time_status(db, status)
        return [serialize_vote_response(vote) for vote in votes]
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail={
                "error": "Error fetching votes",
                "status": 500,
                "details": {"message": str(e)}
            }
        )


@router.get("/votes/{vote_uuid}", response_model=VoteResponse)
async def get_vote(
    vote_uuid: UUID,
    db: Session = Depends(get_db),
    user = Depends(get_current_user)
):
    """
    Get a specific vote by its UUID.
    Path: GET /api/v1/votes/{vote_uuid}
    """
    vote = await get_vote_by_uuid(db, vote_uuid)

    if not vote:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "Vote not found",
                "status": 404,
                "details": {"vote_uuid": str(vote_uuid)}
            }
        )

    return serialize_vote_response(vote)


@router.post("/votes", response_model=VoteResponse, status_code=201)
async def create_vote(
    vote_data: VoteCreateRequest,
    db: Session = Depends(get_db),
    user = Depends(get_current_user)
):
    """
    Create a new vote.
    Path: POST /api/v1/votes

    Request body must include:
    - title: Vote title
    - type: One of single_choice, multiple_choice, ranked_order, point_distribution
    - start_time: ISO 8601 datetime (must be in the future)
    - end_time: ISO 8601 datetime (must be after start_time)
    - options: Type-specific options structure
    - group: (Optional) Hierarchical group path (e.g., brazil@/sports)
             Format: <node_id>@<group_path>
             First segment must be a valid TVS node identifier in multi-node deployments

    The vote will be scheduled and picked up by the background scheduler at the appropriate time.

    Authorization:
    - Requires minimum power level (configurable via VOTE_CREATE_MIN_POWER_LEVEL)
    - Users can only create votes in groups they belong to (unless admin/privileged)
    - Admins and users with power level >= VOTE_ADMIN_MIN_POWER_LEVEL can create votes in any group
    """
    from tvs_config import get_tvs_node_config

    try:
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
                        "required_role": "vote-creator",
                        "user_roles": user_roles
                    }
                }
            )

        # Check power level requirement for creating votes
        min_power_level = int(os.getenv('VOTE_CREATE_MIN_POWER_LEVEL', '1'))
        if user.get('power_level', 0) < min_power_level:
            raise HTTPException(
                status_code=403,
                detail=f"Insufficient privileges to create votes. Required power level: {min_power_level}"
            )

        # Validate group path if provided (for multi-node deployments)
        department_path = vote_data.group or "/default"
        if vote_data.group:
            # Check if user belongs to the group (unless they're admin)
            user_groups = user.get('groups', [])
            is_admin = user.get('is_admin', False)
            admin_min_level = int(os.getenv('VOTE_ADMIN_MIN_POWER_LEVEL', '50'))
            user_power = user.get('power_level', 0)
            is_privileged = is_admin or user_power >= admin_min_level

            if not is_privileged and vote_data.group not in user_groups:
                raise HTTPException(
                    status_code=403,
                    detail={
                        "error": "Insufficient privileges",
                        "status": 403,
                        "details": {
                            "message": f"You can only create votes in groups you belong to. Required group: {vote_data.group}",
                            "user_groups": user_groups
                        }
                    }
                )

            # Validate that the group path has a valid node routing
            from tvs_vote_node_mapping import get_node_mapping
            try:
                mapping = get_node_mapping()
                if not mapping.validate_department_path(vote_data.group):
                    known_prefixes = mapping.get_all_prefixes()
                    raise HTTPException(
                        status_code=400,
                        detail=f"No routing found for group path. Available prefixes: {', '.join(known_prefixes)}"
                    )
                logger.info(f"Creating vote for group: {vote_data.group}")
            except FileNotFoundError:
                # No routing config - single-node mode, accept any path
                logger.info(f"Creating vote with group: {vote_data.group} (no routing config)")

        # Validate options match the vote type
        vote_data.get_typed_options()

        # Validate start_time is in the future
        now = datetime.now(timezone.utc)
        if vote_data.start_time <= now:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "Invalid start_time",
                    "status": 400,
                    "details": {"message": "start_time must be in the future"}
                }
            )

        # Create the vote
        vote = await create_simple_vote(
            db=db,
            title=vote_data.title,
            vote_type=vote_data.type,
            start_time=vote_data.start_time,
            end_time=vote_data.end_time,
            options=vote_data.options,
            created_by=user.get('user_id', 'api_user'),
            department_path=department_path
        )

        logger.info(f"Vote {vote.id} scheduled for future start at {vote_data.start_time}")

        return serialize_vote_response(vote)

    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "Invalid vote data",
                "status": 400,
                "details": {"message": str(e)}
            }
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail={
                "error": "Error creating vote",
                "status": 500,
                "details": {"message": str(e)}
            }
        )




@router.post("/votes/{vote_uuid}/action", response_model=VoteActionResponse)
async def vote_action(
    vote_uuid: UUID,
    request: VoteActionRequest,
    db: Session = Depends(get_db),
    user = Depends(get_current_user)
):
    """
    Perform an action on a vote.
    Path: POST /api/v1/votes/{vote_uuid}/action

    Actions:
    - **preempt**: End an active vote early and finalize results (requires power level >= 50)
    - **cancel**: Cancel an active vote without finalizing results (vote creator or admin)
    - **delete**: Delete a future vote that hasn't started (vote creator or admin)
                  If vote is active, will be converted to cancel instead

    Authorization:
    - preempt: Requires VOTE_PREEMPT_MIN_POWER_LEVEL (default: 50)
    - cancel: Vote creator OR VOTE_ADMIN_MIN_POWER_LEVEL (default: 50)
    - delete: Vote creator OR VOTE_ADMIN_MIN_POWER_LEVEL (default: 50)
    """
    action = request.action
    admin_min_level = int(os.getenv('VOTE_ADMIN_MIN_POWER_LEVEL', '50'))
    preempt_min_level = int(os.getenv('VOTE_PREEMPT_MIN_POWER_LEVEL', '50'))
    user_power = user.get('power_level', 0)
    user_id = user.get('user_id')

    try:
        # First, fetch the vote to check ownership and status
        vote = await get_vote_by_uuid(db, vote_uuid)
        if not vote:
            raise HTTPException(
                status_code=404,
                detail={
                    "error": "Vote not found",
                    "status": 404,
                    "details": {}
                }
            )

        # Determine vote status
        # Use timezone-aware datetime
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        is_active = vote.lifecycle.scheduled_start <= now < vote.lifecycle.scheduled_end

        # Check if user is the creator
        is_creator = (vote.lifecycle.created_by == user_id)
        is_admin = (user_power >= admin_min_level)
        can_manage = is_creator or is_admin

        if action == "preempt":
            # Preempt requires elevated privileges
            if user_power < preempt_min_level:
                raise HTTPException(
                    status_code=403,
                    detail={
                        "error": "Insufficient privileges to preempt vote",
                        "status": 403,
                        "details": {"required_power_level": preempt_min_level}
                    }
                )

            vote = await preempt_vote(db, vote_uuid)
            if not vote:
                raise HTTPException(
                    status_code=400,
                    detail={
                        "error": "Vote cannot be preempted",
                        "status": 400,
                        "details": {"message": "Vote may not be active or already ended"}
                    }
                )
            message = "Vote preempted successfully"

        elif action == "cancel":
            # Cancel requires ownership or admin
            if not can_manage:
                raise HTTPException(
                    status_code=403,
                    detail={
                        "error": "Insufficient privileges to cancel vote",
                        "status": 403,
                        "details": {"message": "You can only cancel your own votes or be an admin"}
                    }
                )

            result = await db_cancel_vote(db, vote_uuid, "api_action")
            if not result:
                raise HTTPException(
                    status_code=400,
                    detail={
                        "error": "Vote cannot be cancelled",
                        "status": 400,
                        "details": {"message": "Vote may already be cancelled or closed"}
                    }
                )
            message = "Vote cancelled successfully"

        elif action == "delete":
            # Delete requires ownership or admin
            if not can_manage:
                raise HTTPException(
                    status_code=403,
                    detail={
                        "error": "Insufficient privileges to delete vote",
                        "status": 403,
                        "details": {"message": "You can only delete your own votes or be an admin"}
                    }
                )

            # If vote is active, convert delete to cancel
            if is_active:
                logger.info(f"Vote {vote_uuid} is active, converting delete to cancel")
                result = await db_cancel_vote(db, vote_uuid, "api_action_delete_converted")
                if not result:
                    raise HTTPException(
                        status_code=400,
                        detail={
                            "error": "Vote cannot be cancelled",
                            "status": 400,
                            "details": {"message": "Failed to cancel active vote"}
                        }
                    )
                message = "Active vote cancelled (delete converted to cancel)"
            else:
                # Delete future vote
                success = await delete_vote(db, vote_uuid)
                if not success:
                    raise HTTPException(
                        status_code=400,
                        detail={
                            "error": "Vote cannot be deleted",
                            "status": 400,
                            "details": {"message": "Only future votes can be deleted"}
                        }
                    )
                message = "Vote deleted successfully"

        else:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": f"Invalid action: {action}",
                    "status": 400,
                    "details": {"valid_actions": ["preempt", "cancel", "delete"]}
                }
            )

        return {
            "success": True,
            "message": message,
            "action": action,
            "voteUuid": str(vote_uuid)
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail={
                "error": "Error performing action",
                "status": 500,
                "details": {"message": str(e)}
            }
        )


# ============================================================================
# Legacy Endpoints (Backwards Compatibility)
# ============================================================================

@router.post("/api/v1/votes/create")
async def create_vote_legacy(
    vote_data: VoteOptionsBase,
    db: Session = Depends(get_db),
    user = Depends(get_current_user)
):
    """
    Legacy endpoint for creating votes.
    Path: POST /api/v1/votes/create

    Use POST /api/v1/votes instead (spec-compliant endpoint).
    """
    try:
        lifecycle = await create_vote_with_lifecycle(
            db,
            department_path=vote_data.department_path,
            scheduled_start=vote_data.scheduled_start,
            scheduled_end=vote_data.scheduled_end,
            created_by=user.get('user_id', 'api_user'),
            source=vote_data.source,
            schema_version=vote_data.schema_version,
            vote_type=vote_data.vote_type,
            vote_version_id=vote_data.vote_version_id,
            vote_options=vote_data.vote_options,
            external_id=vote_data.external_id,
            vote_metadata=vote_data.vote_metadata
        )
        return {"id": str(lifecycle.id)}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/api/v1/votes/{vote_id}/cancel")
async def cancel_vote_legacy(
    vote_id: UUID,
    cancel_data: VoteCancelRequest,
    db: Session = Depends(get_db),
    user = Depends(get_current_user)
):
    """
    Legacy endpoint for cancelling votes.
    Path: POST /api/v1/votes/{vote_id}/cancel

    Use POST /api/v1/votes/{vote_uuid}/action with action=cancel instead.
    """
    result = await cancel_vote(db, vote_id, cancel_data.cancellation_source)
    if not result:
        raise HTTPException(status_code=404, detail="Vote not found or cannot be cancelled")
    return {"status": "cancelled"}


@router.post("/api/v1/votes/search/by-department")
async def get_votes_by_department(
    request: DepartmentStatusRequest,
    db: Session = Depends(get_db),
    user = Depends(get_current_user)
):
    """
    Search votes by department paths and statuses.
    Path: POST /api/v1/votes/search/by-department
    """
    votes = await get_votes_for_departments_with_status(
        db,
        request.department_paths,
        request.statuses
    )
    return votes


@router.get("/api/v1/votes/search/by-creator/{creator_id}")
async def get_creator_votes(
    creator_id: str,
    db: Session = Depends(get_db),
    user = Depends(get_current_user)
):
    """
    Get all votes created by a specific user.
    Path: GET /api/v1/votes/search/by-creator/{creator_id}
    """
    votes = await get_votes_by_creator(db, creator_id)
    return votes


@router.post("/api/v1/votes/search/by-month")
async def get_monthly_votes(
    request: MonthRequest,
    db: Session = Depends(get_db),
    user = Depends(get_current_user)
):
    """
    Get all votes scheduled for a specific month.
    Path: POST /api/v1/votes/search/by-month
    """
    votes = await get_votes_scheduled_for_month(db, request.year, request.month)
    return votes
