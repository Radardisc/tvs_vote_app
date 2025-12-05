# Nodes and Groups Guide

A simple guide to understanding and using nodes and groups in the TVS Vote Backend.

---

## Overview

The TVS Vote Backend supports routing votes to different **TVS nodes** based on **group paths**. This enables:

- **Multi-region deployments** (e.g., separate nodes for Brazil, USA, Europe)
- **Geographic distribution** (e.g., Utah node, New York node)
- **Organizational segmentation** (e.g., different departments or teams)

---

## Format: `node@/group/path`

Votes are organized using a two-part format separated by `@`:

```
<node_identifier>@<group_path>
```

- **Node identifier**: Which TVS node handles the vote (before `@`)
- **Group path**: Organizational/topical hierarchy (after `@`)

---

## Examples

### Flat Nodes

```
brazil@/sports/football          → Routes to brazil node
brazil@/politics/election        → Routes to brazil node
europe@/sports/soccer            → Routes to europe node
```

### Hierarchical Nodes

For multiple nodes in the same region:

```
united_states/utah@/sports              → Routes to Utah node
united_states/new_york@/food            → Routes to New York node
europe/france@/politics                 → Routes to France node
europe/germany@/politics                → Routes to Germany node
```

---

## Creating a Vote

```json
POST /votes
{
  "title": "Best Utah Restaurant 2025",
  "type": "ranked_order",
  "group": "united_states/utah@/food/restaurants",
  "start_time": "2025-02-01T10:00:00Z",
  "end_time": "2025-02-08T10:00:00Z",
  "options": {
    "options": ["Red Iguana", "Bombay House", "The Pie"],
    "mustRankAll": false
  }
}
```

**What happens:**
1. Backend parses `group` field: node = `united_states/utah`, path = `/food/restaurants`
2. Vote is stored in database with full `department_path`
3. When scheduled, vote is sent to the Utah TVS node
4. Users in the `/food/restaurants` group can participate

---

## Querying Votes

### By Node

Get all votes for a specific node:

```python
# All Utah votes
GET /votes?node=united_states/utah

# All Brazil votes
GET /votes?node=brazil
```

### By Group (Across All Nodes)

Get votes by topic regardless of node:

```python
# All sports votes from any node
GET /votes?group=/sports

# All football votes from any node
GET /votes?group=/sports/football
```

### By Node AND Group

Get votes for a specific node and topic:

```python
# Utah sports votes only
GET /votes?node=united_states/utah&group=/sports

# Brazil politics votes only
GET /votes?node=brazil&group=/politics
```

---

## Node Configuration

Nodes are configured in `config/tvs_nodes.json`:

```json
{
  "brazil": "http://brazil.tvs.com:8090",
  "europe": "http://europe.tvs.com:8090",
  "united_states/utah": "http://utah.tvs.com:8090",
  "united_states/new_york": "http://newyork.tvs.com:8090"
}
```

Then set the environment variable:

```bash
TVS_NODE_MAPPING_FILE=config/tvs_nodes.json
```

---

## Use Cases

### Geographic Distribution

**Scenario:** Global voting platform with regional nodes

```
brazil@/sports/football              → Brazilian sports on Brazil node
united_states/utah@/sports/skiing    → Utah sports on Utah node
europe/france@/politics/election     → French politics on France node
```

**Benefits:**
- Data stays in-region for compliance
- Reduced latency for local users
- Independent scaling per region

---

### Organizational Segmentation

**Scenario:** Multi-national corporation with regional offices

```
usa@/engineering/backend       → USA engineering team
usa@/engineering/frontend      → USA engineering team
brazil@/engineering/mobile     → Brazil engineering team
europe@/sales/enterprise       → Europe sales team
```

**Benefits:**
- Clear organizational boundaries
- Department-specific voting
- Regional autonomy

---

### Multi-State Deployment

**Scenario:** USA-focused platform with state-level nodes

```
united_states/california@/propositions
united_states/california@/local/elections
united_states/texas@/propositions
united_states/texas@/local/elections
united_states/utah@/local/elections
```

**Benefits:**
- State-specific infrastructure
- Comply with state regulations
- Independent operation per state

---

## Rules and Validation

### Required Format

✅ **Valid:**
```
brazil@/sports
united_states/utah@/food/restaurants
europe/france@/politics/election
```

❌ **Invalid:**
```
/brazil/sports              # Missing @ separator
brazil/sports               # Missing @ separator
brazil@sports               # Group should start with /
@/sports                    # Empty node identifier
```

### Node Must Exist

In **multi-node mode** (when `TVS_NODE_MAPPING` is configured):
- The node identifier must be in your configuration
- Example: If you only have `brazil` configured, `australia@/sports` will be rejected

In **single-node mode** (no `TVS_NODE_MAPPING`):
- Any node identifier is accepted
- All votes route to the default TVS node

---

## Best Practices

### 1. Keep Group Paths Hierarchical

```
✅ Good:
  brazil@/sports/football/teams
  brazil@/sports/football/players

❌ Avoid:
  brazil@/footballteams
  brazil@/football-players-brazil
```

### 2. Use Consistent Node Naming

```
✅ Good:
  united_states/utah
  united_states/new_york
  united_states/california

❌ Avoid mixing:
  us/utah
  united_states/ny
  USA/california
```

### 3. Plan Your Hierarchy

Start with broad categories, then narrow down:

```
<region>@/<department>/<subdepartment>/<topic>

Examples:
  brazil@/engineering/backend/architecture
  brazil@/engineering/frontend/design
  brazil@/sales/enterprise/contracts
```

---

## Summary

| Aspect | Description | Example |
|--------|-------------|---------|
| **Format** | `node@/group/path` | `brazil@/sports/football` |
| **Node** | Which TVS node handles the vote | `brazil` or `united_states/utah` |
| **Group** | Organizational hierarchy | `/sports/football` |
| **Separator** | Always `@` (required) | Must be present |
| **Configuration** | File or environment variable | `config/tvs_nodes.json` |

---

## Quick Reference

```bash
# Create vote for Brazil sports
POST /votes {"group": "brazil@/sports/football", ...}

# Create vote for Utah food scene
POST /votes {"group": "united_states/utah@/food/restaurants", ...}

# Query all Brazil votes
GET /votes?node=brazil

# Query all sports votes (any node)
GET /votes?group=/sports

# Query Utah sports specifically
GET /votes?node=united_states/utah&group=/sports
```

---

For more details, see:
- [DEPLOYMENT_SCENARIOS.md](DEPLOYMENT_SCENARIOS.md) - Full deployment architecture
- [MULTI_NODE_IMPLEMENTATION.md](MULTI_NODE_IMPLEMENTATION.md) - Technical implementation
- [API_SPEC.md](API_SPEC.md) - Complete API reference
