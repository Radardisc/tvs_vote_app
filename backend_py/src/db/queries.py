# db/queries.py
from sqlalchemy.orm import Session
from sqlalchemy import and_
from datetime import datetime
from . import models
from typing import Optional, List
from uuid import UUID

async def create_vote_with_lifecycle(
    db: Session,
    department_path: str,
    scheduled_start: datetime,
    scheduled_end: datetime,
    created_by: str,
    source: str,
    title: str,
    schema_version: str,
    vote_type: str,
    vote_version_id: str,
    vote_options: dict,
    external_id: UUID = None,
    vote_metadata: dict = None
) -> models.VoteLifecycle:
    lifecycle = models.VoteLifecycle(
        scheduled_start=scheduled_start,
        scheduled_end=scheduled_end,
        created_by=created_by,
        source=source
    )

    vote = models.Vote(
        external_id=external_id,
        department_path=department_path,
        title=title,
        schema_version=schema_version,
        vote_type=vote_type,
        vote_version_id=vote_version_id,
        vote_options=vote_options,
        vote_metadata=vote_metadata
    )
    
    lifecycle.vote = vote
    db.add(lifecycle)
    db.commit()
    db.refresh(lifecycle)
    return lifecycle

async def cancel_vote(
    db: Session,
    lifecycle_id: UUID,
    cancellation_source: str
) -> Optional[models.VoteLifecycle]:
    """Cancel a vote by lifecycle_id or vote_id.

    This function accepts either:
    - lifecycle_id: Direct VoteLifecycle.id
    - vote_id: Will look up the associated lifecycle via Vote.lifecycle_id
    """
    # Try to find lifecycle directly first
    lifecycle = db.query(models.VoteLifecycle)\
        .filter(models.VoteLifecycle.id == lifecycle_id)\
        .first()

    # If not found, try looking up by vote_id
    if not lifecycle:
        vote = db.query(models.Vote)\
            .filter(models.Vote.id == lifecycle_id)\
            .first()
        if vote:
            lifecycle = vote.lifecycle

    if lifecycle and lifecycle.status in [models.VoteStatus.SCHEDULED, models.VoteStatus.OPEN]:
        lifecycle.status = models.VoteStatus.CANCELLED
        lifecycle.cancelled_at = datetime.utcnow()
        lifecycle.cancellation_source = cancellation_source
        db.commit()
        db.refresh(lifecycle)
        return lifecycle
    return None

async def update_vote_results(
    db: Session,
    vote_id: UUID,
    results: dict
) -> Optional[models.Vote]:
    vote = db.query(models.Vote)\
        .filter(models.Vote.id == vote_id)\
        .first()
    if vote:
        vote.vote_results = results
        db.commit()
        db.refresh(vote)
        return vote
    return None

async def get_votes_for_departments_with_status(
    db: Session,
    department_paths: List[str],
    statuses: List[models.VoteStatus]
) -> List[models.VoteLifecycle]:
    return db.query(models.VoteLifecycle)\
        .join(models.Vote)\
        .filter(and_(
            models.Vote.department_path.in_(department_paths),
            models.VoteLifecycle.status.in_(statuses)
        ))\
        .all()

async def get_votes_by_creator(
    db: Session,
    created_by: str
) -> List[models.VoteLifecycle]:
    return db.query(models.VoteLifecycle)\
        .filter(models.VoteLifecycle.created_by == created_by)\
        .all()

async def get_votes_scheduled_for_month(
    db: Session,
    year: int,
    month: int
) -> List[models.VoteLifecycle]:
    start_date = datetime(year, month, 1)
    if month == 12:
        end_date = datetime(year + 1, 1, 1)
    else:
        end_date = datetime(year, month + 1, 1)
        
    return db.query(models.VoteLifecycle)\
        .filter(and_(
            models.VoteLifecycle.scheduled_start >= start_date,
            models.VoteLifecycle.scheduled_start < end_date
        ))\
        .all()

async def get_vote_by_id(
    db: Session,
    vote_id: UUID
) -> Optional[models.Vote]:
    return db.query(models.Vote)\
        .filter(models.Vote.id == vote_id)\
        .first()

async def get_lifecycle_by_id(
    db: Session,
    lifecycle_id: UUID
) -> Optional[models.VoteLifecycle]:
    return db.query(models.VoteLifecycle)\
        .filter(models.VoteLifecycle.id == lifecycle_id)\
        .first()


# ============================================================================
# New API Spec Functions
# ============================================================================

async def get_vote_by_uuid(
    db: Session,
    vote_uuid: UUID
) -> Optional[models.Vote]:
    """Get a vote by its UUID (from Vote.id, not lifecycle.id)"""
    return db.query(models.Vote)\
        .filter(models.Vote.id == vote_uuid)\
        .first()


async def get_votes_by_time_status(
    db: Session,
    status: str
) -> List[models.Vote]:
    """
    Get votes by time-based status: 'active', 'future', or 'past'
    Status is computed based on scheduled_start and scheduled_end times.
    """
    from datetime import datetime
    now = datetime.utcnow()

    query = db.query(models.Vote)\
        .join(models.VoteLifecycle)\
        .filter(models.VoteLifecycle.status != models.VoteStatus.CANCELLED)

    if status == 'active':
        # current_time >= start_time AND current_time < end_time
        query = query.filter(
            and_(
                models.VoteLifecycle.scheduled_start <= now,
                models.VoteLifecycle.scheduled_end > now
            )
        )
    elif status == 'future':
        # current_time < start_time
        query = query.filter(models.VoteLifecycle.scheduled_start > now)
    elif status == 'past':
        # current_time >= end_time
        query = query.filter(models.VoteLifecycle.scheduled_end <= now)
    else:
        raise ValueError(f"Invalid status: {status}. Must be 'active', 'future', or 'past'")

    return query.all()


async def get_votes_by_status(
    db: Session,
    status: models.VoteStatus
) -> List[models.Vote]:
    """
    Get votes by their lifecycle status (SCHEDULED, OPEN, CLOSED, CANCELLED).
    Filters based on the VoteLifecycle.status field.
    """
    return db.query(models.Vote)\
        .join(models.VoteLifecycle)\
        .filter(models.VoteLifecycle.status == status)\
        .all()


async def create_simple_vote(
    db: Session,
    title: str,
    vote_type: str,
    start_time: datetime,
    end_time: datetime,
    options: dict,
    created_by: str = "system",
    department_path: str = "/"
) -> models.Vote:
    """
    Create a vote with simplified parameters matching API spec.
    Creates both VoteLifecycle and Vote records.

    Args:
        db: Database session
        title: Vote title
        vote_type: Type of vote (single_choice, multiple_choice, etc.)
        start_time: Vote start time
        end_time: Vote end time
        options: Vote options (type-specific structure)
        created_by: User ID creating the vote
        department_path: Group/department path (e.g., /brazil/sports/football)
                        First segment identifies TVS node for multi-node deployments
    """
    # Create lifecycle with minimal required fields
    lifecycle = models.VoteLifecycle(
        scheduled_start=start_time,
        scheduled_end=end_time,
        created_by=created_by,
        source="api",
        status=models.VoteStatus.SCHEDULED
    )

    # Create vote
    vote = models.Vote(
        department_path=department_path,
        title=title,
        schema_version="1.0",  # Default version
        vote_type=vote_type,
        vote_version_id="1.0",  # Default version
        vote_options=options,
        vote_results=None
    )

    lifecycle.vote = vote
    db.add(lifecycle)
    db.commit()
    db.refresh(vote)
    return vote


async def submit_vote(
    db: Session,
    vote_id: UUID,
    user_id: str,
    submission_data: dict
) -> tuple[bool, Optional[str]]:
    """
    Submit a vote for a user. Returns (success, error_message).
    Updates the vote_results JSONB field with the submission.
    """
    from results_calculator import add_submission_to_results, has_user_voted

    vote = await get_vote_by_uuid(db, vote_id)
    if not vote:
        return False, "Vote not found"

    # Check if user has already voted
    if has_user_voted(vote.vote_results, user_id):
        return False, "You have already voted"

    # Add submission to results
    vote.vote_results = add_submission_to_results(
        vote.vote_results,
        user_id,
        submission_data
    )

    db.commit()
    db.refresh(vote)
    return True, None


async def finalize_vote_results(
    db: Session,
    vote_id: UUID
) -> Optional[models.Vote]:
    """
    Calculate and store aggregated results for a vote.
    Called when a vote ends or is preempted.
    """
    from results_calculator import calculate_aggregated_results

    vote = await get_vote_by_uuid(db, vote_id)
    if not vote:
        return None

    if vote.vote_results:
        vote.vote_results = calculate_aggregated_results(
            vote.vote_type,
            vote.vote_results
        )
        db.commit()
        db.refresh(vote)

    return vote


async def preempt_vote(
    db: Session,
    vote_id: UUID
) -> Optional[models.Vote]:
    """
    End a vote early and finalize results.
    Updates lifecycle status to CLOSED and calculates results.
    """
    vote = await get_vote_by_uuid(db, vote_id)
    if not vote:
        return None

    lifecycle = vote.lifecycle
    if lifecycle.status not in [models.VoteStatus.SCHEDULED, models.VoteStatus.OPEN]:
        return None

    # Update lifecycle
    lifecycle.status = models.VoteStatus.CLOSED
    lifecycle.actual_end = datetime.utcnow()

    # Finalize results
    await finalize_vote_results(db, vote_id)

    db.commit()
    db.refresh(vote)
    return vote


async def delete_vote(
    db: Session,
    vote_id: UUID
) -> bool:
    """
    Delete a vote. Only works for future votes (not started yet).
    Returns True if deleted, False if not found or not deletable.
    """
    vote = await get_vote_by_uuid(db, vote_id)
    if not vote:
        return False

    lifecycle = vote.lifecycle
    now = datetime.utcnow()

    # Only allow deletion of future votes
    if lifecycle.scheduled_start > now and lifecycle.status == models.VoteStatus.SCHEDULED:
        db.delete(lifecycle)  # Cascade will delete vote too
        db.commit()
        return True

    return False


# ============================================================================
# TVS Synchronization Queries
# ============================================================================

async def get_votes_pending_start(
    db: Session
) -> List[models.Vote]:
    """
    Get votes that need to be started on TVS.
    Query: scheduled_start <= NOW() AND tvs_sync_status = 'pending'
    """
    now = datetime.utcnow()
    return db.query(models.Vote)\
        .join(models.VoteLifecycle)\
        .filter(and_(
            models.Vote.tvs_sync_status == 'pending',
            models.VoteLifecycle.scheduled_start <= now,
            models.VoteLifecycle.status != models.VoteStatus.CANCELLED
        ))\
        .all()


async def get_votes_awaiting_urls(
    db: Session
) -> List[models.Vote]:
    """
    Get votes that have been started on TVS but don't have URLs yet.
    Query: tvs_sync_status = 'started' AND vote_urls IS NULL
    """
    return db.query(models.Vote)\
        .join(models.VoteLifecycle)\
        .filter(and_(
            models.Vote.tvs_sync_status == 'started',
            models.Vote.vote_urls.is_(None),
            models.VoteLifecycle.status != models.VoteStatus.CANCELLED
        ))\
        .all()


async def get_votes_awaiting_results(
    db: Session,
    max_retries: int = 10
) -> List[models.Vote]:
    """
    Get votes that have ended and need results fetched from TVS.
    Query: scheduled_end <= NOW() AND tvs_sync_status = 'urls_received'
           AND sync_retry_count < max_retries
    """
    now = datetime.utcnow()
    return db.query(models.Vote)\
        .join(models.VoteLifecycle)\
        .filter(and_(
            models.Vote.tvs_sync_status == 'urls_received',
            models.VoteLifecycle.scheduled_end <= now,
            models.Vote.sync_retry_count < max_retries,
            models.VoteLifecycle.status != models.VoteStatus.CANCELLED
        ))\
        .all()


async def update_vote_tvs_started(
    db: Session,
    vote_id: UUID,
    tvs_vote_uuid: UUID
) -> Optional[models.Vote]:
    """
    Update vote after successfully starting on TVS.
    Sets tvs_vote_uuid and updates sync_status to 'started'.
    """
    vote = await get_vote_by_uuid(db, vote_id)
    if vote:
        vote.tvs_vote_uuid = tvs_vote_uuid
        vote.tvs_sync_status = 'started'
        vote.last_sync_attempt = datetime.utcnow()

        # Also update lifecycle status to OPEN
        vote.lifecycle.status = models.VoteStatus.OPEN
        vote.lifecycle.actual_start = datetime.utcnow()

        db.commit()
        db.refresh(vote)
        return vote
    return None


async def update_vote_urls(
    db: Session,
    vote_id: UUID,
    vote_urls: dict
) -> Optional[models.Vote]:
    """
    Update vote with URLs from TVS.
    Sets vote_urls and updates sync_status to 'urls_received'.
    """
    vote = await get_vote_by_uuid(db, vote_id)
    if vote:
        vote.vote_urls = vote_urls
        vote.tvs_sync_status = 'urls_received'
        vote.last_sync_attempt = datetime.utcnow()
        db.commit()
        db.refresh(vote)
        return vote
    return None


async def update_vote_tvs_results(
    db: Session,
    vote_id: UUID,
    results: dict
) -> Optional[models.Vote]:
    """
    Update vote with final results from TVS.
    Sets aggregated results and updates sync_status to 'results_fetched'.
    """
    vote = await get_vote_by_uuid(db, vote_id)
    if vote:
        # Store aggregated results in the vote_results structure
        # Need to create a new dict to trigger SQLAlchemy change detection
        current_results = vote.vote_results if vote.vote_results else {}
        updated_results = {**current_results}
        updated_results['aggregated'] = results.get('results', {})
        vote.vote_results = updated_results

        vote.tvs_sync_status = 'results_fetched'
        vote.last_sync_attempt = datetime.utcnow()

        # Update lifecycle status to CLOSED
        vote.lifecycle.status = models.VoteStatus.CLOSED
        vote.lifecycle.actual_end = datetime.utcnow()

        db.commit()
        db.refresh(vote)
        return vote
    return None


async def mark_vote_sync_failed(
    db: Session,
    vote_id: UUID
) -> Optional[models.Vote]:
    """
    Mark a vote as failed after max retries exceeded.
    """
    vote = await get_vote_by_uuid(db, vote_id)
    if vote:
        vote.tvs_sync_status = 'failed'
        vote.last_sync_attempt = datetime.utcnow()
        db.commit()
        db.refresh(vote)
        return vote
    return None


async def increment_vote_retry_count(
    db: Session,
    vote_id: UUID
) -> Optional[models.Vote]:
    """
    Increment the retry count for a vote.
    """
    vote = await get_vote_by_uuid(db, vote_id)
    if vote:
        vote.sync_retry_count += 1
        vote.last_sync_attempt = datetime.utcnow()
        db.commit()
        db.refresh(vote)
        return vote
    return None


# Multi-node group-based query functions

async def get_votes_by_group_prefix(
    db: Session,
    group_prefix: str
) -> list[models.Vote]:
    """
    Get all votes matching a group path prefix.

    Args:
        db: Database session
        group_prefix: Group path prefix to filter by (e.g., '/sports', '/brazil/sports')

    Returns:
        List of votes with department_path matching the prefix

    Examples:
        >>> votes = await get_votes_by_group_prefix(db, '/brazil/sports')
        >>> # Returns: /brazil/sports/football, /brazil/sports/basketball, etc.
        >>> votes = await get_votes_by_group_prefix(db, '/sports')
        >>> # Returns: /sports/football, /sports/basketball, etc.
    """
    # Pattern matches paths starting with the prefix
    pattern = f"{group_prefix}%"

    votes = db.query(models.Vote).join(models.VoteLifecycle).filter(
        models.Vote.department_path.like(pattern)
    ).all()

    return votes


async def get_votes_by_node(
    db: Session,
    node_id: str
) -> list[models.Vote]:
    """
    Get all votes assigned to a specific TVS node.

    Matches votes where department_path starts with /<node_id>/

    Args:
        db: Database session
        node_id: Node identifier (e.g., 'brazil', 'united_states/utah')

    Returns:
        List of votes assigned to the specified node

    Examples:
        >>> votes = await get_votes_by_node(db, 'brazil')
        >>> # Returns: /brazil/sports, /brazil/politics/election, etc.
        >>> votes = await get_votes_by_node(db, 'united_states/utah')
        >>> # Returns: /united_states/utah/sports, /united_states/utah/food, etc.
    """
    # Match department_path starting with /{node_id}/
    # Ensure node_id starts with / if not already
    if not node_id.startswith('/'):
        node_id = f"/{node_id}"
    pattern = f"{node_id}/%"

    votes = db.query(models.Vote).join(models.VoteLifecycle).filter(
        models.Vote.department_path.like(pattern)
    ).all()

    return votes


async def get_votes_by_node_and_status(
    db: Session,
    node_id: str,
    status: models.VoteStatus
) -> list[models.Vote]:
    """
    Get votes for a specific node with a specific status.

    Args:
        db: Database session
        node_id: Node identifier (e.g., 'brazil', 'united_states/utah')
        status: Vote lifecycle status

    Returns:
        List of votes matching node and status

    Example:
        >>> active_brazil_votes = await get_votes_by_node_and_status(db, 'brazil', VoteStatus.OPEN)
    """
    # Match department_path starting with /{node_id}/
    if not node_id.startswith('/'):
        node_id = f"/{node_id}"
    pattern = f"{node_id}/%"

    votes = db.query(models.Vote).join(models.VoteLifecycle).filter(
        models.Vote.department_path.like(pattern),
        models.VoteLifecycle.status == status
    ).all()

    return votes


async def get_votes_by_node_and_group(
    db: Session,
    node_id: str,
    group_prefix: str
) -> list[models.Vote]:
    """
    Get votes for a specific node AND group path.

    Args:
        db: Database session
        node_id: Node identifier (e.g., 'brazil', 'united_states/utah')
        group_prefix: Group path prefix (e.g., '/sports', '/sports/football')

    Returns:
        List of votes matching both node and group

    Examples:
        >>> votes = await get_votes_by_node_and_group(db, 'brazil', '/sports')
        >>> # Returns: brazil@/sports/football, brazil@/sports/basketball
        >>> votes = await get_votes_by_node_and_group(db, 'united_states/utah', '/sports')
        >>> # Returns: united_states/utah@/sports/skiing, united_states/utah@/sports/basketball
    """
    # Pattern: exact node, group prefix
    # This matches both exact paths and paths with sub-groups
    pattern = f"{node_id}@{group_prefix}%"

    votes = db.query(models.Vote).join(models.VoteLifecycle).filter(
        models.Vote.department_path.like(pattern)
    ).all()

    return votes


async def validate_department_path_for_node(department_path: str) -> bool:
    """
    Validate that a department_path has a valid node identifier.

    Uses node routing mapping to check if the department_path has a valid route.

    Args:
        department_path: Department path to validate (e.g., '/brazil/sports/football')

    Returns:
        True if valid route exists, False otherwise

    Example:
        >>> await validate_department_path_for_node('/brazil/sports/football')
        True
        >>> await validate_department_path_for_node('/invalid/path')
        False
    """
    from tvs_vote_node_mapping import get_node_mapping

    try:
        mapping = get_node_mapping()
        return mapping.validate_department_path(department_path)
    except Exception:
        return False