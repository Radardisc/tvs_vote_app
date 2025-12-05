# Deployment Scenarios

This document describes the two primary deployment models for the TVS Vote Backend and how authentication and authorization work in each scenario.

## Table of Contents

- [Overview](#overview)
- [Scenario 1: Local Deployment (Single Authority)](#scenario-1-local-deployment-single-authority)
- [Scenario 2: Cluster Deployment (Multi-Node, Segmented Users)](#scenario-2-cluster-deployment-multi-node-segmented-users)
- [Authentication Architecture](#authentication-architecture)
- [Group-Based User Segmentation](#group-based-user-segmentation)
- [Configuration Guide](#configuration-guide)
- [Migration Path](#migration-path)

---

## Overview

The TVS Vote Backend supports two distinct deployment architectures:

| Aspect | Local Deployment | Cluster Deployment |
|--------|-----------------|-------------------|
| **TVS Nodes** | Single node | Multiple nodes (distributed cluster) |
| **User Base** | Local users managed by single authority | Federated users across multiple authorities |
| **Keycloak Instance** | One instance per deployment | Shared Keycloak instance |
| **User Segmentation** | Role-based only | Group-based + role-based |
| **Identity Provider** | Direct user management | Social login (Twitter, etc.) |
| **Authorization Model** | Power levels from roles | Power levels from roles AND groups |

---

## Scenario 1: Local Deployment (Single Authority)

### Description

In this scenario, the application is deployed alongside a **single TVS Rust node** to serve a specific organization or community with centralized user management.

### Architecture

```
┌─────────────────────────────────────────────────┐
│  Organization / Community                       │
│                                                  │
│  ┌──────────────┐         ┌─────────────┐      │
│  │  Keycloak    │◄────────│  TVS Vote   │      │
│  │  Instance    │         │  Backend    │      │
│  └──────────────┘         └─────────────┘      │
│         │                        │              │
│         │                        │              │
│         ▼                        ▼              │
│  ┌──────────────┐         ┌─────────────┐      │
│  │ Local Users  │         │  TVS Rust   │      │
│  │ (employees,  │         │  Node       │      │
│  │  members)    │         │             │      │
│  └──────────────┘         └─────────────┘      │
└─────────────────────────────────────────────────┘
```

### Characteristics

**User Management:**
- Users are created and managed directly in Keycloak
- Single authority controls user accounts
- Traditional username/password authentication
- Users belong to a single organization/community

**Authorization:**
- **Role-based** access control
- Power levels derived from Keycloak roles:
  - `admin`, `realm-admin`, `superuser` → Power Level 100
  - `manager`, `moderator`, `supervisor` → Power Level 50
  - `user`, `member` → Power Level 10
  - Any authenticated user → Power Level 1

**Typical Use Cases:**
- Corporate voting (employee polls, board decisions)
- Educational institutions (student government, course feedback)
- Community organizations (HOA votes, club decisions)
- Private clubs or associations

### Configuration Example

```bash
# .env.local
DATABASE_URL=postgresql://user:pass@localhost:5432/votes_local
KEYCLOAK_URL=http://localhost:8080
KEYCLOAK_REALM=my-organization
KEYCLOAK_CLIENT_ID=vote-app
KEYCLOAK_CLIENT_SECRET=<secret>

# TVS Integration
TVS_API_URL=http://localhost:8090
TVS_NODE_QUORUM_DESIRED=1
TVS_NODE_QUORUM_MINIMUM=1

# Authorization (role-based only)
VOTE_CREATE_MIN_POWER_LEVEL=10
VOTE_PREEMPT_MIN_POWER_LEVEL=50
VOTE_ADMIN_MIN_POWER_LEVEL=50
```

### Keycloak Setup

1. **Create realm** for your organization
2. **Create client** for the vote application
3. **Create roles** that map to power levels:
   - Realm roles: `admin`, `manager`, `user`
4. **Create users** directly in Keycloak
5. **Assign roles** to users based on their privileges

---

## Scenario 2: Cluster Deployment (Multi-Node, Group-Based Routing)

### Description

In this scenario, a **single TVS backend instance** manages votes across **multiple TVS nodes** using group-based routing. Votes are created by automated processes and assigned to hierarchical groups where the **first segment of the group path identifies the TVS node** that will execute the vote.

### Architecture

```
┌─────────────────────────────────────────────────────────────┐
│  Federated User Base (Twitter, Social Login, etc.)         │
│                                                              │
│  ┌──────────────────┐                                       │
│  │  Keycloak        │                                       │
│  │  Instance        │                                       │
│  │                  │                                       │
│  │  Groups:         │                                       │
│  │  • /brazil       │  ← Node identifiers                  │
│  │  • /usa          │  ← Node identifiers                  │
│  │  • /europe       │  ← Node identifiers                  │
│  └────────┬─────────┘                                       │
│           │                                                  │
│           ▼                                                  │
│  ┌─────────────────────────────────────────────────┐       │
│  │  TVS Vote Backend (SINGLE INSTANCE)             │       │
│  │                                                  │       │
│  │  Group-to-Node Mapping:                         │       │
│  │  • brazil  → http://brazil.tvs.com:8090         │       │
│  │  • usa     → http://usa.tvs.com:8090            │       │
│  │  • europe  → http://europe.tvs.com:8090         │       │
│  │                                                  │       │
│  │  Scheduler routes votes to correct node         │       │
│  │  based on group prefix                          │       │
│  └──────┬──────────────┬──────────────┬───────────┘       │
│         │              │              │                    │
│         ▼              ▼              ▼                    │
│  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐         │
│  │ TVS Node    │ │ TVS Node    │ │ TVS Node    │         │
│  │ "brazil"    │ │ "usa"       │ │ "europe"    │         │
│  │             │ │             │ │             │         │
│  │ Handles:    │ │ Handles:    │ │ Handles:    │         │
│  │ /brazil/*   │ │ /usa/*      │ │ /europe/*   │         │
│  └─────────────┘ └─────────────┘ └─────────────┘         │
└─────────────────────────────────────────────────────────────┘

Department Path Examples (format: node@/group/path):
  brazil@/sports/football           → Routes to brazil node
  brazil@/politics/election         → Routes to brazil node
  usa@/sports/basketball            → Routes to usa node
  united_states/utah@/sports        → Routes to united_states/utah node
  united_states/new_york@/politics  → Routes to united_states/new_york node
  europe@/sports/soccer             → Routes to europe node
```

### Characteristics

**Vote Creation:**
- Votes are created by **automated processes** (not direct user creation)
- Could be: scheduled jobs, external integrations, admin APIs
- Each vote is assigned to a hierarchical group
- **First segment of group path = TVS node identifier**
- Example: `/brazil/sports/football` means the vote runs on the "brazil" TVS node

**Node Routing:**
- Backend maintains **group-to-node mapping** configuration
- TVS scheduler extracts node identifier from group path
- Routes `/start_vote` API call to the correct TVS node
- Each node is responsible for votes in its geographic/organizational domain

**User Segmentation:**
- **Group-based** segmentation using Keycloak groups
- Group hierarchy reflects geographic/organizational structure:
  - Level 1: TVS node identifier (`brazil`, `usa`, `europe`)
  - Level 2+: Sub-categories (`sports`, `politics`, etc.)
  - Example: `/brazil/sports/football`
- Users join groups to receive votes from specific regions/topics
- Users can belong to multiple groups across different nodes

**Authorization:**
- **Combined role AND group-based** access control
- Group membership determines which votes a user can see and participate in
- Group-based power levels (optional):
  - `/brazil/admins` → Power Level 100 (regional admin)
  - `/brazil/sports/moderators` → Power Level 50 (topic moderator)
  - `/brazil/users` → Power Level 10 (regional user)

**Typical Use Cases:**
- **Multi-region voting platforms**: Geographic distribution (Brazil users, USA users)
- **Organizational voting**: Multi-national corporations with regional divisions
- **Federated communities**: Independent communities sharing infrastructure
- **Social platforms**: Twitter-based voting with regional/topic segmentation
- **Cross-border DAOs**: Decentralized organizations across countries

### Configuration Example

```bash
# .env.cluster
DATABASE_URL=postgresql://user:pass@db.cluster.com:5432/votes_cluster
KEYCLOAK_URL=https://auth.votecluster.com
KEYCLOAK_REALM=vote-federation
KEYCLOAK_CLIENT_ID=vote-app-cluster
KEYCLOAK_CLIENT_SECRET=<secret>

# TVS Node Mapping - Option 1: Load from file (RECOMMENDED)
TVS_NODE_MAPPING_FILE=/path/to/config/tvs_nodes.json

# TVS Node Mapping - Option 2: Inline JSON (alternative)
# TVS_NODE_MAPPING='{"brazil": "http://brazil.tvs.com:8090", "usa": "http://usa.tvs.com:8090", "europe": "http://europe.tvs.com:8090"}'

# Default fallback if group doesn't specify node
TVS_DEFAULT_NODE_URL=http://default.tvs.com:8090

# TVS Configuration (applied to all nodes)
TVS_NODE_QUORUM_DESIRED=5
TVS_NODE_QUORUM_MINIMUM=3
TVS_SYNC_INTERVAL_SECONDS=30

# Authorization (role AND group-based)
VOTE_CREATE_MIN_POWER_LEVEL=1
VOTE_PREEMPT_MIN_POWER_LEVEL=50
VOTE_ADMIN_MIN_POWER_LEVEL=50

# Cluster-specific
CORS_ORIGINS=https://vote.app,https://mobile.vote.app
```

**Node mapping file format** (`config/tvs_nodes.json`):
```json
{
  "brazil": "http://brazil.tvs.com:8090",
  "europe": "http://europe.tvs.com:8090",
  "asia": "http://asia.tvs.com:8090",
  "united_states/utah": "http://utah.tvs.com:8090",
  "united_states/new_york": "http://newyork.tvs.com:8090",
  "united_states/california": "http://california.tvs.com:8090",
  "europe/france": "http://france.tvs.com:8090",
  "europe/germany": "http://germany.tvs.com:8090"
}
```

**Note:** Node identifiers can be hierarchical (e.g., `united_states/utah`) to organize nodes by region/country. This allows you to have multiple nodes within the same country or region.

**Alternative: Database-based Node Mapping**

Instead of environment variables, node mappings can be stored in a database table:

```sql
CREATE TABLE tvs_node_mapping (
    node_identifier VARCHAR(50) PRIMARY KEY,
    node_url VARCHAR(255) NOT NULL,
    node_region VARCHAR(100),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW()
);

INSERT INTO tvs_node_mapping (node_identifier, node_url, node_region) VALUES
    ('brazil', 'http://brazil.tvs.com:8090', 'South America'),
    ('usa', 'http://usa.tvs.com:8090', 'North America'),
    ('europe', 'http://europe.tvs.com:8090', 'Europe');
```

### Keycloak Setup

1. **Create shared realm** for the federation
2. **Configure social identity providers:**
   - Twitter OAuth (primary for this scenario)
   - GitHub, Google, etc. (future)
3. **Create hierarchical groups** matching TVS node structure:
   - `/brazil` (root group for Brazil node)
     - `/brazil/sports`
       - `/brazil/sports/football`
       - `/brazil/sports/basketball`
     - `/brazil/politics`
   - `/usa` (root group for USA node)
     - `/usa/sports`
       - `/usa/sports/basketball`
       - `/usa/sports/baseball`
     - `/usa/politics`
   - `/europe` (root group for Europe node)
     - `/europe/sports`
       - `/europe/sports/soccer`
     - `/europe/politics`
4. **Configure group mapper** to include groups in tokens (see below)
5. **Allow user self-service** for group joining/leaving
6. **Create group-specific roles** (optional):
   - `/brazil/admins`
   - `/brazil/sports/moderators`

### Vote Creation Process

In Scenario 2, votes are created by **automated processes**, not directly by users:

**Option 1: Admin API**
```python
POST /votes
Authorization: Bearer <admin_token>

{
    "title": "Best Brazilian Football Club 2025",
    "type": "single_choice",
    "group": "brazil@/sports/football",  # Routes to brazil node
    "start_time": "2025-02-01T10:00:00Z",
    "end_time": "2025-02-08T10:00:00Z",
    "options": {
        "options": ["Flamengo", "Palmeiras", "Santos", "Corinthians"]
    }
}

# Example with hierarchical node identifier
POST /votes
{
    "title": "Best Utah Restaurant 2025",
    "type": "ranked_order",
    "group": "united_states/utah@/food/restaurants",  # Routes to utah node
    "start_time": "2025-02-01T10:00:00Z",
    "end_time": "2025-02-08T10:00:00Z",
    "options": {
        "options": ["Red Iguana", "Bombay House", "The Pie"],
        "mustRankAll": false
    }
}
```

**Option 2: Scheduled Job**
```python
# Background job that runs periodically
async def create_weekly_polls():
    """Create weekly polls for each region"""
    polls = [
        {
            "group": "brazil@/sports/football",
            "title": "Match of the Week",
            # ...
        },
        {
            "group": "united_states/utah@/sports/basketball",
            "title": "Utah Basketball Game of the Week",
            # ...
        }
    ]
    for poll in polls:
        await create_vote(poll)
```

**Option 3: External Integration**
```python
# Webhook from external system (Twitter, etc.)
@router.post("/webhooks/twitter/create_poll")
async def twitter_poll_webhook(data: dict):
    """Receive poll creation request from Twitter integration"""
    node, group_path = determine_node_and_group_from_hashtags(data['hashtags'])
    # Example result: node="brazil", group_path="/sports/football"
    group = f"{node}@{group_path}"  # Combine: "brazil@/sports/football"
    await create_vote_with_group(data, group)
```

---

## Authentication Architecture

### Token Structure

After the group authentication enhancement, JWT tokens contain:

```json
{
  "sub": "user-uuid",
  "preferred_username": "alice_twitter",
  "email": "alice@example.com",
  "realm_access": {
    "roles": ["user", "member"]
  },
  "resource_access": {
    "vote-app": {
      "roles": ["voter"]
    }
  },
  "groups": [
    "/crypto",
    "/sports/basketball",
    "/gaming"
  ]
}
```

### User Info Structure

The `get_current_user()` dependency returns:

```python
{
    "user_id": "550e8400-e29b-41d4-a716-446655440000",
    "username": "alice_twitter",
    "email": "alice@example.com",
    "name": "Alice Smith",
    "realm_roles": ["user", "member"],
    "client_roles": ["voter"],
    "all_roles": ["user", "member", "voter"],
    "groups": ["/crypto", "/sports/basketball", "/gaming"],
    "is_admin": False,
    "power_level": 10
}
```

### Authorization Flow

```
1. User authenticates (username/password OR social login)
   ↓
2. Keycloak issues JWT with roles AND groups
   ↓
3. User makes API request with Bearer token
   ↓
4. Backend validates token via Keycloak introspection
   ↓
5. Backend decodes JWT to extract roles and groups
   ↓
6. Power level calculated from BOTH roles and groups
   ↓
7. Endpoint checks power level or group membership
   ↓
8. Request authorized or denied
```

---

## Group-Based User Segmentation

### Why Groups?

In **Scenario 2 (Cluster Deployment)**, groups enable:

1. **User choice**: Users self-select communities they want to participate in
2. **Vote filtering**: Users only see votes relevant to their groups
3. **Scoped permissions**: Group moderators can manage group-specific votes
4. **Scalability**: Millions of users can be segmented without role explosion
5. **Flexibility**: Users can join/leave groups dynamically

### Group Hierarchy Examples

```
/crypto
  ├── /crypto/bitcoin
  ├── /crypto/ethereum
  └── /crypto/defi

/sports
  ├── /sports/basketball
  │   ├── /sports/basketball/nba
  │   └── /sports/basketball/college
  └── /sports/football
      ├── /sports/football/nfl
      └── /sports/football/soccer

/gaming
  ├── /gaming/esports
  └── /gaming/casual

/politics
  ├── /politics/local
  └── /politics/national
```

### Group-Based Authorization

The backend provides several group-based authorization helpers:

```python
from fastapi import APIRouter, Depends
from fast_api.auth import (
    get_current_user,
    require_group,
    require_any_group,
    is_in_group
)

router = APIRouter()

# Require exact group membership
@router.post("/crypto/votes")
async def create_crypto_vote(user = Depends(require_group("/crypto"))):
    """Only /crypto group members can create crypto votes"""
    pass

# Require membership in ANY of the specified groups
@router.get("/community/votes")
async def get_community_votes(
    user = Depends(require_any_group(["/crypto", "/sports", "/gaming"]))
):
    """Users in crypto, sports, OR gaming can view community votes"""
    pass

# Custom logic based on groups
@router.post("/votes/{vote_id}/moderate")
async def moderate_vote(vote_id: str, user = Depends(get_current_user)):
    """Only group moderators can moderate votes"""
    vote = await get_vote(vote_id)
    vote_group = vote.metadata.get("group")

    # Check if user is in the vote's group
    if not is_in_group(user, vote_group):
        raise HTTPException(403, "Not a member of this vote's group")

    # Check if user is a moderator of this group
    moderator_group = f"{vote_group}/moderators"
    if not is_in_group(user, moderator_group):
        raise HTTPException(403, "Not a moderator of this group")

    # Proceed with moderation
    pass
```

### Vote Creation with Groups

Votes can be scoped to specific groups:

```python
# Create a vote for the crypto community
{
    "title": "Should we support EIP-1559?",
    "vote_type": "single_choice",
    "scheduled_start": "2025-01-20T10:00:00Z",
    "scheduled_end": "2025-01-27T10:00:00Z",
    "vote_options": {
        "options": ["Yes", "No", "Abstain"]
    },
    "metadata": {
        "group": "/crypto/ethereum",
        "visibility": "group_only",
        "allow_external_voters": false
    }
}
```

### Group-Based Power Levels (Optional)

To enable power levels from groups in addition to roles, modify `get_user_info()` in `src/fast_api/keycloak_auth.py`:

```python
# Current (role-based only):
power_level = calculate_power_level(roles_data['all_roles'])

# Change to (combined):
power_level = calculate_combined_power_level(roles_data['all_roles'], groups)
```

This allows users to gain elevated permissions through either roles OR group memberships.

---

## Configuration Guide

### Keycloak Group Mapper Configuration

To include groups in the JWT token, configure a Keycloak mapper:

1. **Navigate to**: Keycloak Admin Console → Client Scopes → (your client) → Mappers
2. **Click**: "Add mapper" → "By configuration"
3. **Select**: "Group Membership"
4. **Configure**:
   - **Name**: `groups`
   - **Token Claim Name**: `groups`
   - **Full group path**: `ON` (to get `/crypto` instead of `crypto`)
   - **Add to ID token**: `ON`
   - **Add to access token**: `ON`
   - **Add to userinfo**: `ON`
5. **Save**

### Twitter Social Login Setup (Scenario 2)

1. **Create Twitter OAuth App**:
   - Go to Twitter Developer Portal
   - Create new app
   - Note Client ID and Secret
   - Add callback URL: `https://auth.votecluster.com/realms/vote-federation/broker/twitter/endpoint`

2. **Configure Keycloak Identity Provider**:
   - Navigate to: Identity Providers → Add provider → Twitter
   - Enter Client ID and Secret
   - Set "First Login Flow" to create user and prompt for group selection
   - Enable "Trust Email"

3. **Create First Login Flow**:
   - Authentication → Flows → Create
   - Add "First Broker Login" steps
   - Add "Review Profile" step
   - Add custom "Group Selection" step (may require extension)

### Group Self-Service

For Scenario 2, enable users to manage their group memberships:

**Option 1: Keycloak Account Console**
- Enable account console: Realm Settings → Themes → Account Theme
- Users can join public groups via account management UI

**Option 2: Custom API**
- Build a custom endpoint to manage group membership
- Use Keycloak Admin API to add/remove users from groups

```python
@router.post("/users/me/groups/{group_name}")
async def join_group(group_name: str, user = Depends(get_current_user)):
    """Allow users to join public groups"""
    # Validate group exists and is joinable
    # Call Keycloak Admin API to add user to group
    pass
```

---

## Migration Path

### From Scenario 1 to Scenario 2

If you start with a local deployment and want to migrate to a cluster:

1. **Export users** from local Keycloak instance
2. **Create groups** in the shared Keycloak instance
3. **Map users to groups** based on their original organization
4. **Import users** to shared instance
5. **Update configuration** to use shared Keycloak
6. **Enable social login** for new users
7. **Test group-based authorization** before going live

### Hybrid Approach

You can also run both scenarios simultaneously:

- **Local instances** for private organizations (Scenario 1)
- **Cluster instances** for public voting (Scenario 2)
- Both use the same codebase with different configurations

---

## Security Considerations

### Scenario 1 (Local)

- **Pros**: Complete control over user identity, strong authentication
- **Cons**: Limited scalability, single point of failure
- **Best for**: Trusted environments, internal use

### Scenario 2 (Cluster)

- **Pros**: Scalable, flexible, user-driven segmentation
- **Cons**: Less control over user identity, potential for abuse
- **Best for**: Public platforms, large user bases

### Recommendations

1. **Use HTTPS** for all Keycloak communication
2. **Enable rate limiting** to prevent abuse
3. **Validate group memberships** server-side (never trust client claims)
4. **Implement audit logging** for sensitive operations
5. **Set appropriate token expiration** (shorter for Scenario 2)
6. **Use refresh tokens** for long-lived sessions
7. **Monitor for suspicious group joining patterns** (Scenario 2)
8. **Implement group moderation** to prevent spam groups

---

## Summary

| Feature | Scenario 1 (Local) | Scenario 2 (Multi-Node) |
|---------|-------------------|------------------------|
| **Backend Instances** | Single | Single |
| **TVS Nodes** | Single | Multiple (distributed) |
| **Node Routing** | Direct (one node) | Group-based (first segment) |
| **Vote Creation** | User-initiated | Process-initiated |
| **Primary Auth** | Roles | Roles + Groups |
| **User Management** | Centralized | Self-service |
| **Identity Provider** | Direct | Social (Twitter) |
| **Group Structure** | Flat (optional) | Hierarchical (required) |
| **Scalability** | Limited (single node) | High (multi-node) |
| **Use Case** | Private/Internal | Multi-region/Federated |
| **Power Level Source** | Roles only | Roles OR Groups |
| **Group Feature** | Optional | Essential |

Both scenarios are fully supported by the same codebase through configuration and Keycloak setup.
