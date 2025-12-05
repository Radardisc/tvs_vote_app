# Multi-Node TVS Implementation Plan

This document outlines the code changes needed to support **Scenario 2: Multi-Node Cluster Deployment** with group-based routing.

## Overview

**Goal**: Enable a single TVS backend instance to route votes to multiple TVS nodes based on the first segment of the vote's group path.

**Example**: A vote with group `/brazil/sports/football` should be routed to the "brazil" TVS node.

---

## Required Code Changes

### 1. Database Model Changes

**File**: `src/db/models.py`

**Changes needed:**

```python
# Add to Vote model:
class Vote(Base):
    # ... existing fields ...

    # NEW FIELDS:
    group_path = Column(String, nullable=True)  # Full group path: /brazil/sports/football
    tvs_node_id = Column(String, nullable=True)  # Extracted node identifier: brazil

    # Note: department_path can be deprecated or renamed to group_path
```

**Rationale:**
- `group_path`: Stores the full hierarchical group (e.g., `/brazil/sports/football`)
- `tvs_node_id`: Caches the extracted node identifier for efficient querying and routing

**Optional**: Create a `tvs_node_mapping` table for database-based configuration:

```python
class TVSNodeMapping(Base):
    __tablename__ = "tvs_node_mappings"
    __table_args__ = {'schema': DEFAULT_SCHEMA}

    node_identifier = Column(String, primary_key=True)  # brazil, usa, europe
    node_url = Column(String, nullable=False)  # http://brazil.tvs.com:8090
    node_region = Column(String, nullable=True)  # South America, North America, etc.
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=True, onupdate=datetime.utcnow)
```

**Migration needed:**
```bash
# Create Alembic migration
python run_alembic.py --env .env.local --command revision --message "Add multi-node support"
```

---

### 2. Configuration Module

**File**: `src/tvs_config.py` (NEW FILE)

**Purpose**: Load and manage TVS node mappings

```python
"""
TVS Configuration - Manages node mapping for multi-node deployments.
"""

import os
import json
from typing import Dict, Optional
from dotenv import load_dotenv

class TVSNodeConfig:
    """Configuration for multi-node TVS deployment"""

    def __init__(self):
        # Option 1: Load from environment variable (JSON)
        mapping_json = os.getenv('TVS_NODE_MAPPING')
        if mapping_json:
            self.node_mapping: Dict[str, str] = json.loads(mapping_json)
        else:
            # Fallback: single node mode
            default_url = os.getenv('TVS_API_URL', 'http://localhost:8090')
            self.node_mapping = {"default": default_url}

        self.default_node_url = os.getenv('TVS_DEFAULT_NODE_URL',
                                         os.getenv('TVS_API_URL', 'http://localhost:8090'))

    def get_node_url(self, node_id: str) -> Optional[str]:
        """Get TVS node URL by node identifier"""
        return self.node_mapping.get(node_id, self.default_node_url)

    def get_node_id_from_group(self, group_path: str) -> Optional[str]:
        """Extract node identifier from group path (first segment)"""
        if not group_path or not group_path.startswith('/'):
            return None

        # Split path and get first segment
        segments = group_path.strip('/').split('/')
        if not segments:
            return None

        node_id = segments[0]

        # Validate it's a known node
        if node_id in self.node_mapping:
            return node_id

        return None

    def validate_group_path(self, group_path: str) -> bool:
        """Validate that group path starts with a known node identifier"""
        node_id = self.get_node_id_from_group(group_path)
        return node_id is not None

    def get_known_nodes(self) -> list[str]:
        """Get list of all known node identifiers"""
        return list(self.node_mapping.keys())


# Singleton instance
_tvs_node_config = None

def get_tvs_node_config() -> TVSNodeConfig:
    """Get or create TVS node configuration singleton"""
    global _tvs_node_config
    if _tvs_node_config is None:
        _tvs_node_config = TVSNodeConfig()
    return _tvs_node_config
```

**Environment configuration example:**
```bash
TVS_NODE_MAPPING='{"brazil": "http://brazil.tvs.com:8090", "usa": "http://usa.tvs.com:8090", "europe": "http://europe.tvs.com:8090"}'
TVS_DEFAULT_NODE_URL=http://default.tvs.com:8090
```

---

### 3. TVS Client Changes

**File**: `src/tvs_client.py`

**Changes needed:**

```python
# Modify TVSClient to support node-specific base URLs

class TVSClient:
    """Client for interacting with TVS cluster API"""

    def __init__(self, config: Optional[TVSClientConfig] = None, base_url: Optional[str] = None):
        self.config = config or TVSClientConfig()

        # NEW: Allow override of base_url for multi-node support
        effective_base_url = base_url or self.config.base_url

        self.client = httpx.AsyncClient(
            base_url=effective_base_url,
            timeout=self.config.timeout,
            headers=self.config.headers
        )

    # ... existing methods ...


# NEW: Factory function for multi-node clients
from tvs_config import get_tvs_node_config

def get_tvs_client_for_node(node_id: str) -> TVSClient:
    """
    Get a TVS client configured for a specific node.

    Args:
        node_id: Node identifier (e.g., 'brazil', 'usa')

    Returns:
        TVSClient instance configured for the specified node
    """
    node_config = get_tvs_node_config()
    node_url = node_config.get_node_url(node_id)

    if not node_url:
        raise ValueError(f"Unknown TVS node identifier: {node_id}")

    return TVSClient(base_url=node_url)


def get_tvs_client_for_vote(vote) -> TVSClient:
    """
    Get a TVS client for a specific vote based on its group path.

    Args:
        vote: Vote model instance with group_path

    Returns:
        TVSClient instance configured for the vote's node
    """
    if not vote.tvs_node_id:
        # Fallback to default client
        return get_tvs_client()

    return get_tvs_client_for_node(vote.tvs_node_id)
```

**Rationale:**
- Allows creating TVS client instances for different nodes
- Vote-specific client routing based on stored node ID
- Backward compatible with single-node deployments

---

### 4. Database Query Changes

**File**: `src/db/queries.py`

**New functions needed:**

```python
# Add helper to set vote's node ID from group path
async def set_vote_node_from_group(session, vote_id: UUID) -> bool:
    """
    Extract and set tvs_node_id from vote's group_path.

    Returns True if successful, False if group path is invalid.
    """
    from tvs_config import get_tvs_node_config

    vote = session.query(Vote).filter(Vote.id == vote_id).first()
    if not vote or not vote.group_path:
        return False

    config = get_tvs_node_config()
    node_id = config.get_node_id_from_group(vote.group_path)

    if not node_id:
        return False

    vote.tvs_node_id = node_id
    session.commit()
    return True


# Add query to filter votes by group prefix
async def get_votes_by_group_prefix(session, group_prefix: str) -> List[Vote]:
    """Get all votes matching a group path prefix (e.g., /brazil/sports)"""
    votes = session.query(Vote).filter(
        Vote.group_path.like(f"{group_prefix}%")
    ).all()
    return votes


# Add query to get votes by node
async def get_votes_by_node(session, node_id: str) -> List[Vote]:
    """Get all votes assigned to a specific TVS node"""
    votes = session.query(Vote).filter(Vote.tvs_node_id == node_id).all()
    return votes
```

---

### 5. TVS Scheduler Changes

**File**: `src/tvs_scheduler.py`

**Changes to `task_start_scheduled_votes()`:**

```python
async def task_start_scheduled_votes(self):
    """
    Task 1: Start votes that have reached their scheduled_start time.
    Query: scheduled_start <= NOW() AND tvs_sync_status = 'pending'
    """
    session = get_session_local()
    try:
        votes = await queries.get_votes_pending_start(session)

        if not votes:
            return

        logger.info(f"Found {len(votes)} votes pending start")

        for vote in votes:
            try:
                # Calculate vote duration in seconds
                duration_seconds = int((vote.lifecycle.scheduled_end - vote.lifecycle.scheduled_start).total_seconds())

                # NEW: Get node-specific TVS client
                if vote.tvs_node_id:
                    tvs_client = get_tvs_client_for_node(vote.tvs_node_id)
                    logger.info(f"Routing vote {vote.id} to TVS node: {vote.tvs_node_id}")
                else:
                    # Fallback to default client for votes without node assignment
                    tvs_client = self.tvs_client
                    logger.warning(f"Vote {vote.id} has no node assignment, using default client")

                # Start vote on TVS (node-specific)
                auth_scheme = os.getenv('TVS_AUTH_SCHEME', 'header$X-Voter-Id')
                result = await tvs_client.start_vote(
                    vote_type=vote.vote_type,
                    vote_options=vote.vote_options,
                    duration_seconds=duration_seconds,
                    auth_scheme=auth_scheme
                )

                tvs_uuid = UUID(result['vote_uuid'])
                quality = result['quality']

                logger.info(f"Started vote {vote.id} on TVS node {vote.tvs_node_id}: tvs_uuid={tvs_uuid}, quality={quality}")

                # Update database
                await queries.update_vote_tvs_started(session, vote.id, tvs_uuid)

                # NEW: Close node-specific client if created
                if vote.tvs_node_id:
                    await tvs_client.close()

            except Exception as e:
                logger.error(f"Failed to start vote {vote.id} on TVS: {e}", exc_info=True)
                # Don't mark as failed yet - will retry on next cycle

    finally:
        session.close()
```

**Similar changes needed for:**
- `task_fetch_vote_urls()`: Route to correct node
- `task_fetch_results()`: Route to correct node

**Pattern:**
```python
# Replace:
result = await self.tvs_client.some_method(...)

# With:
tvs_client = get_tvs_client_for_vote(vote)
result = await tvs_client.some_method(...)
await tvs_client.close()  # Clean up
```

---

### 6. Vote API Changes

**File**: `src/fast_api/spec_vote_api.py` (or wherever vote creation happens)

**Changes to vote creation endpoint:**

```python
from tvs_config import get_tvs_node_config
from db import queries

@router.post("/votes")
async def create_vote(
    vote_data: dict,
    user = Depends(get_current_user),
    session = Depends(get_db)
):
    """Create a new vote"""

    # NEW: Validate and extract group path
    group_path = vote_data.get('group')

    if group_path:
        # Validate group path format and known node
        node_config = get_tvs_node_config()
        if not node_config.validate_group_path(group_path):
            raise HTTPException(
                status_code=400,
                detail=f"Invalid group path. Must start with one of: {', '.join(node_config.get_known_nodes())}"
            )

        # Extract node ID
        node_id = node_config.get_node_id_from_group(group_path)
    else:
        group_path = None
        node_id = None

    # Create vote with group_path and tvs_node_id
    vote = await queries.create_vote(
        session=session,
        title=vote_data['title'],
        vote_type=vote_data['vote_type'],
        # ... other fields ...
        group_path=group_path,
        tvs_node_id=node_id,
        created_by=user['user_id']
    )

    return vote
```

**API schema update:**

```python
# Add to vote creation request schema
{
    "title": "Best Brazilian Football Club 2025",
    "vote_type": "single_choice",
    "group": "/brazil/sports/football",  # NEW FIELD
    "scheduled_start": "2025-02-01T10:00:00Z",
    "scheduled_end": "2025-02-08T10:00:00Z",
    "vote_options": {...}
}
```

---

### 7. Vote Query/Display Changes

**File**: `src/fast_api/spec_vote_api.py`

**Add endpoint to query votes by group:**

```python
@router.get("/votes")
async def get_votes(
    group: Optional[str] = None,  # NEW: filter by group prefix
    status: Optional[str] = None,
    user = Depends(get_current_user),
    session = Depends(get_db)
):
    """Get votes with optional filtering"""

    if group:
        # Filter by group prefix
        votes = await queries.get_votes_by_group_prefix(session, group)
    elif status:
        # Existing status-based filtering
        votes = await queries.get_votes_by_status(session, status)
    else:
        # Get all votes (or user's groups)
        user_groups = user.get('groups', [])
        # TODO: Filter votes to only those in user's groups
        votes = await queries.get_all_votes(session)

    return votes
```

**Example queries:**
- `GET /votes?group=/brazil` - All Brazil votes
- `GET /votes?group=/brazil/sports` - All Brazil sports votes
- `GET /votes?group=/brazil/sports/football` - Specific category

---

## Implementation Checklist

### Phase 1: Database & Configuration
- [ ] Add `group_path` and `tvs_node_id` columns to Vote model
- [ ] Create Alembic migration for new columns
- [ ] Create `src/tvs_config.py` with node mapping logic
- [ ] Add `TVS_NODE_MAPPING` environment variable support
- [ ] Optional: Create `tvs_node_mappings` table

### Phase 2: TVS Client Updates
- [ ] Modify `TVSClient.__init__()` to accept `base_url` parameter
- [ ] Add `get_tvs_client_for_node()` factory function
- [ ] Add `get_tvs_client_for_vote()` helper function
- [ ] Test multi-node client creation

### Phase 3: Database Queries
- [ ] Add `set_vote_node_from_group()` function
- [ ] Add `get_votes_by_group_prefix()` function
- [ ] Add `get_votes_by_node()` function
- [ ] Update `create_vote()` to accept `group_path` and `tvs_node_id`

### Phase 4: Scheduler Updates
- [ ] Update `task_start_scheduled_votes()` to route by node
- [ ] Update `task_fetch_vote_urls()` to route by node
- [ ] Update `task_fetch_results()` to route by node
- [ ] Add logging for node routing decisions
- [ ] Handle client cleanup for node-specific clients

### Phase 5: API Updates
- [ ] Update vote creation schema to accept `group` field
- [ ] Add group path validation in vote creation
- [ ] Extract and store `tvs_node_id` on creation
- [ ] Add group-based filtering to GET /votes
- [ ] Update API documentation

### Phase 6: Testing
- [ ] Test vote creation with valid group paths
- [ ] Test vote creation with invalid group paths
- [ ] Test scheduler routing to correct nodes
- [ ] Test vote queries by group prefix
- [ ] Test backward compatibility (votes without groups)
- [ ] Integration test with multiple mock TVS nodes

### Phase 7: Documentation
- [ ] Update CLAUDE.md with multi-node architecture
- [ ] Document environment variables for node mapping
- [ ] Add examples of group-based vote creation
- [ ] Document migration path from single-node to multi-node

---

## Testing Strategy

### Unit Tests

```python
# test/tvs_config_test.py
def test_extract_node_from_group():
    config = TVSNodeConfig()
    assert config.get_node_id_from_group("/brazil/sports/football") == "brazil"
    assert config.get_node_id_from_group("/usa/politics") == "usa"
    assert config.get_node_id_from_group("/invalid/path") is None

# test/tvs_client_test.py
def test_get_client_for_node():
    client = get_tvs_client_for_node("brazil")
    assert client.client.base_url == "http://brazil.tvs.com:8090"
```

### Integration Tests

```python
# test/scheduler_integration_test.py
async def test_scheduler_routes_to_correct_node():
    # Create vote with group /brazil/sports/football
    vote = create_test_vote(group="/brazil/sports/football")

    # Run scheduler
    await scheduler.task_start_scheduled_votes()

    # Verify vote was sent to brazil node (mock verification)
    assert mock_brazil_node.received_start_vote(vote.id)
    assert not mock_usa_node.received_start_vote(vote.id)
```

---

## Backward Compatibility

**Single-node deployments** (Scenario 1) remain fully supported:

1. **No `TVS_NODE_MAPPING` set**: Uses `TVS_API_URL` as default
2. **Votes without `group_path`**: Route to default node
3. **Existing votes**: Continue working with default client

**Migration path:**
1. Deploy code with multi-node support
2. Keep using `TVS_API_URL` for existing votes
3. Gradually add node mappings
4. Start creating votes with group paths
5. Eventually deprecate `TVS_API_URL` in favor of `TVS_NODE_MAPPING`

---

## Performance Considerations

1. **Client pooling**: Consider reusing TVS clients per node instead of creating new ones
2. **Connection pooling**: Configure httpx connection limits per node
3. **Caching**: Cache node mappings to avoid repeated lookups
4. **Batch operations**: Group scheduler operations by node for efficiency

---

## Security Considerations

1. **Node validation**: Always validate group paths against known nodes
2. **Authorization**: Ensure users can only create votes in groups they have access to
3. **Audit logging**: Log which node each vote is routed to
4. **Failover**: Handle node unavailability gracefully
5. **Rate limiting**: Implement per-node rate limits to prevent overload

---

## Future Enhancements

1. **Dynamic node discovery**: Auto-detect available TVS nodes
2. **Load balancing**: Distribute votes across multiple nodes in the same region
3. **Node health checks**: Monitor node availability and route around failures
4. **Admin UI**: Interface to manage node mappings
5. **Metrics**: Track vote distribution across nodes
