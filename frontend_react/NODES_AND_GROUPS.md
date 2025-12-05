# Nodes and Groups Guide

A simple guide to understanding and using nodes and groups in the TVS Vote Backend.

---

## Overview

The TVS Vote Backend supports routing votes to different **TVS nodes** based on **group paths**. This enables:

- **Multi-region deployments** (e.g., separate nodes for Brazil, USA, Europe)
- **Geographic distribution** (e.g., Utah node, New York node)
- **Organizational segmentation** (e.g., different departments or teams)

---

## Format: `/x/y/z` Hierarchical Paths

Votes are organized using simple hierarchical group paths:

```
/<category>/<subcategory>/<topic>
```

**Examples:**
```
/australia/victoria/ballarat/council/elections
/sports/football/teams/ManUnited
/dev/test/votes
/brazil/sports/football
/united_states/utah/food/restaurants
```

**Key Points:**
- Groups are simple hierarchical paths starting with `/`
- No special separators or node identifiers in the path
- The backend maps groups to nodes via configuration file
- Frontend works with groups only - node mapping is transparent

---

## Node Mapping (Backend Configuration)

The backend scheduler uses a configuration file to map group paths to TVS nodes. This mapping is invisible to the frontend.

### Configuration File Format

The backend uses a configuration file (e.g., `config/node_mapping.yaml` or `config/tvs_nodes.json`) to define which groups route to which nodes:

```yaml
# Example: Prefix-based mapping
mappings:
  - group_prefix: "/brazil"
    node_url: "http://brazil.tvs.com:8090"

  - group_prefix: "/united_states/utah"
    node_url: "http://utah.tvs.com:8090"

  - group_prefix: "/united_states/new_york"
    node_url: "http://newyork.tvs.com:8090"

  - group_prefix: "/europe/france"
    node_url: "http://france.tvs.com:8090"

# Default node for unmatched groups
default_node: "http://default.tvs.com:8090"
```

**How it works:**
1. A vote is created with group `/united_states/utah/food/restaurants`
2. Backend scheduler checks the mapping configuration
3. Finds matching prefix `/united_states/utah` → routes to Utah node
4. Vote is sent to `http://utah.tvs.com:8090`

---

## Examples

### Geographic Distribution

```
/brazil/sports/football              → Routes to Brazil node
/brazil/politics/election            → Routes to Brazil node
/europe/france/politics              → Routes to France node
/united_states/utah/sports           → Routes to Utah node
/united_states/new_york/food         → Routes to New York node
```

### Organizational Segmentation

```
/australia/victoria/ballarat/council/elections
/australia/victoria/melbourne/council/elections
/australia/queensland/brisbane/council/elections
```

Each state/city can be mapped to different nodes based on the prefix.

---

## Creating a Vote

```json
POST /votes
{
  "title": "Best Utah Restaurant 2025",
  "type": "ranked_order",
  "group": "/united_states/utah/food/restaurants",
  "start_time": "2025-02-01T10:00:00Z",
  "end_time": "2025-02-08T10:00:00Z",
  "options": {
    "options": ["Red Iguana", "Bombay House", "The Pie"],
    "mustRankAll": false
  }
}
```

**What happens:**
1. Vote is stored in database with `department_path = /united_states/utah/food/restaurants`
2. Backend scheduler reads the node mapping config
3. Matches `/united_states/utah` prefix → routes to Utah TVS node
4. When scheduled, vote is sent to the configured Utah node URL
5. Users in the `/united_states/utah/food/restaurants` group can participate

---

## Querying Votes

### By Group

Get votes by group path (prefix matching):

```
# All Utah votes
GET /votes?group=/united_states/utah

# All Brazil votes
GET /votes?group=/brazil

# All sports votes from any location
GET /votes?group=/sports

# Specific topic
GET /votes?group=/brazil/sports/football
```

**Note:** Querying by node identifier is no longer needed since the frontend doesn't manage node routing.

---

## Frontend Configuration

The frontend receives available groups from the backend via the unified config endpoint:

```json
GET /api/config

Response:
{
  "auth": { ... },
  "region": {
    "name": "City of Ballarat",
    "subdomain": "ballarat",
    "availableGroups": [
      {
        "value": "/australia/victoria/ballarat/council/elections",
        "label": "Council Elections",
        "description": "Ballarat City Council elections"
      },
      {
        "value": "/australia/victoria/ballarat/community/sports",
        "label": "Community Sports",
        "description": "Local sports voting"
      }
    ]
  }
}
```

**Frontend behavior:**
- Displays available groups to users
- Users select which groups to join
- Creates votes with group paths
- Backend handles all node routing transparently

---

## Use Cases

### Geographic Distribution

**Scenario:** Global voting platform with regional nodes

```
/brazil/sports/football              → Brazilian sports on Brazil node
/united_states/utah/sports/skiing    → Utah sports on Utah node
/europe/france/politics/election     → French politics on France node
```

**Backend config:**
```yaml
mappings:
  - group_prefix: "/brazil"
    node_url: "http://brazil.tvs.com:8090"
  - group_prefix: "/united_states/utah"
    node_url: "http://utah.tvs.com:8090"
  - group_prefix: "/europe/france"
    node_url: "http://france.tvs.com:8090"
```

**Benefits:**
- Data stays in-region for compliance
- Reduced latency for local users
- Independent scaling per region
- Node mapping can be changed without frontend updates

---

### Organizational Segmentation

**Scenario:** Multi-national corporation with regional offices

```
/usa/engineering/backend       → USA engineering team
/usa/engineering/frontend      → USA engineering team
/brazil/engineering/mobile     → Brazil engineering team
/europe/sales/enterprise       → Europe sales team
```

**Benefits:**
- Clear organizational boundaries
- Department-specific voting
- Regional autonomy
- Flexible node assignment

---

### Multi-State Deployment

**Scenario:** USA-focused platform with state-level nodes

```
/united_states/california/propositions
/united_states/california/local/elections
/united_states/texas/propositions
/united_states/texas/local/elections
/united_states/utah/local/elections
```

**Backend config:**
```yaml
mappings:
  - group_prefix: "/united_states/california"
    node_url: "http://california.tvs.com:8090"
  - group_prefix: "/united_states/texas"
    node_url: "http://texas.tvs.com:8090"
  - group_prefix: "/united_states/utah"
    node_url: "http://utah.tvs.com:8090"
```

**Benefits:**
- State-specific infrastructure
- Comply with state regulations
- Independent operation per state
- Easy to add new states by updating backend config

---

## Rules and Validation

### Required Format

✅ **Valid:**
```
/brazil/sports
/united_states/utah/food/restaurants
/europe/france/politics/election
/australia/victoria/ballarat
```

❌ **Invalid:**
```
brazil/sports               # Missing leading /
brazil@/sports              # Contains @ separator (old format)
/                           # Empty path
//brazil/sports             # Double slashes
```

### Group Path Best Practices

**Hierarchical Structure:**
```
✅ Good:
  /brazil/sports/football/teams
  /brazil/sports/football/players

❌ Avoid:
  /footballteams
  /football-players-brazil
```

**Consistent Naming:**
```
✅ Good:
  /united_states/utah
  /united_states/new_york
  /united_states/california

❌ Avoid mixing:
  /us/utah
  /united_states/ny
  /USA/california
```

---

## Migration from Old Format

### Old Format (with @)
```
brazil@/sports/football
united_states/utah@/food/restaurants
```

### New Format (simple paths)
```
/brazil/sports/football
/united_states/utah/food/restaurants
```

**What changed:**
- Removed `@` separator
- Node identifier is no longer in the group path
- Groups always start with `/`
- Backend config file maps groups to nodes
- Frontend is simpler - just works with group paths

---

## Summary

| Aspect | Description | Example |
|--------|-------------|---------|
| **Format** | `/category/subcategory/topic` | `/brazil/sports/football` |
| **Node Mapping** | Backend configuration file | `config/node_mapping.yaml` |
| **Frontend** | Only sees group paths | No node management needed |
| **Routing** | Automatic based on prefix matching | `/brazil/*` → Brazil node |
| **Configuration** | Backend manages all node URLs | Transparent to frontend |

---

## Quick Reference

```bash
# Create vote for Brazil sports
POST /votes {"group": "/brazil/sports/football", ...}

# Create vote for Utah food scene
POST /votes {"group": "/united_states/utah/food/restaurants", ...}

# Query all Brazil votes (prefix match)
GET /votes?group=/brazil

# Query all sports votes (any location)
GET /votes?group=/sports

# Query Utah sports specifically
GET /votes?group=/united_states/utah/sports
```

---

For more details, see:
- [GROUP_MANAGEMENT_API.md](GROUP_MANAGEMENT_API.md) - User group membership API
- [UNIFIED_CONFIG_API.md](UNIFIED_CONFIG_API.md) - Frontend configuration endpoint
- [API_SPEC.md](API_SPEC.md) - Complete API reference
