# Backend Configuration Endpoint

This document describes the backend API endpoint required for subdomain-based configuration.

## Overview

The frontend fetches voting group configuration from the backend based on the detected subdomain. This ensures:
- **Security**: Each subdomain only sees its relevant groups (no exposure in JavaScript bundle)
- **Privacy**: Users don't see configurations for other regions
- **Centralization**: All configuration is managed on the backend
- **User-based filtering**: Can filter groups based on user permissions from auth token

## Endpoint Specification

### Request

```
GET /api/config/subdomain/{subdomain}
```

**Path Parameters:**
- `subdomain` (string): The detected subdomain (e.g., "utah", "brazil", "localhost")

**Headers:**
- `Authorization: Bearer {token}` (optional): JWT token for user-specific filtering
- `Content-Type: application/json`

**Example Requests:**
```bash
# Utah subdomain
GET /api/config/subdomain/utah

# Brazil subdomain
GET /api/config/subdomain/brazil

# Development (localhost)
GET /api/config/subdomain/localhost
```

### Response

**Success (200 OK):**

```json
{
  "name": "Utah Region",
  "subdomain": "utah",
  "availableGroups": [
    {
      "value": "/united_states/utah/local/elections",
      "label": "Local Elections",
      "description": "Utah local government elections"
    },
    {
      "value": "/united_states/utah/sports",
      "label": "Sports",
      "description": "Utah sports voting and polls"
    },
    {
      "value": "/united_states/utah/food/restaurants",
      "label": "Best Restaurants",
      "description": "Vote for best restaurants in Utah"
    }
  ]
}
```

**Field Descriptions:**
- `name` (string): Human-readable region name displayed in UI
- `subdomain` (string): The subdomain identifier
- `availableGroups` (array): List of voting groups available for this subdomain
  - `value` (string): Hierarchical group path `/x/y/z` (see NODES_AND_GROUPS.md)
  - `label` (string): Short display name for the group
  - `description` (string): Longer description shown to users

**Error Responses:**

```json
// 404 Not Found - Unknown subdomain
{
  "error": "Subdomain not found",
  "subdomain": "unknown"
}

// 500 Internal Server Error
{
  "error": "Internal server error",
  "message": "Failed to fetch configuration"
}
```

## Implementation Examples

### Python (FastAPI)

```python
from fastapi import FastAPI, HTTPException, Header
from typing import Optional

app = FastAPI()

# Configuration mapping
SUBDOMAIN_CONFIGS = {
    "utah": {
        "name": "Utah Region",
        "subdomain": "utah",
        "availableGroups": [
            {
                "value": "/united_states/utah/local/elections",
                "label": "Local Elections",
                "description": "Utah local government elections"
            },
            {
                "value": "/united_states/utah/sports",
                "label": "Sports",
                "description": "Utah sports voting and polls"
            }
        ]
    },
    "brazil": {
        "name": "Brazil Region",
        "subdomain": "brazil",
        "availableGroups": [
            {
                "value": "/brazil/sports/football",
                "label": "Football",
                "description": "Brazilian football polls and voting"
            },
            {
                "value": "/brazil/politics/election",
                "label": "Political Elections",
                "description": "Brazilian political voting"
            }
        ]
    },
    "localhost": {
        "name": "Development (All Regions)",
        "subdomain": "localhost",
        "availableGroups": [
            # Include all groups for development
        ]
    }
}

@app.get("/api/config/subdomain/{subdomain}")
async def get_subdomain_config(
    subdomain: str,
    authorization: Optional[str] = Header(None)
):
    """
    Get configuration for a specific subdomain

    Optionally filter based on user permissions from Authorization token
    """
    if subdomain not in SUBDOMAIN_CONFIGS:
        raise HTTPException(
            status_code=404,
            detail={"error": "Subdomain not found", "subdomain": subdomain}
        )

    config = SUBDOMAIN_CONFIGS[subdomain]

    # Optional: Filter groups based on user permissions
    if authorization:
        token = authorization.replace("Bearer ", "")
        # Decode token and filter availableGroups based on user's groups
        # filtered_groups = filter_by_user_permissions(config["availableGroups"], token)
        # config["availableGroups"] = filtered_groups

    return config
```

### Node.js (Express)

```javascript
const express = require('express');
const app = express();

const SUBDOMAIN_CONFIGS = {
  utah: {
    name: "Utah Region",
    subdomain: "utah",
    availableGroups: [
      {
        value: "/united_states/utah/local/elections",
        label: "Local Elections",
        description: "Utah local government elections"
      }
    ]
  },
  brazil: {
    name: "Brazil Region",
    subdomain: "brazil",
    availableGroups: [
      {
        value: "/brazil/sports/football",
        label: "Football",
        description: "Brazilian football polls"
      }
    ]
  }
};

app.get('/api/config/subdomain/:subdomain', (req, res) => {
  const { subdomain } = req.params;
  const authToken = req.headers.authorization;

  if (!SUBDOMAIN_CONFIGS[subdomain]) {
    return res.status(404).json({
      error: "Subdomain not found",
      subdomain
    });
  }

  let config = SUBDOMAIN_CONFIGS[subdomain];

  // Optional: Filter based on user permissions
  if (authToken) {
    const token = authToken.replace('Bearer ', '');
    // config.availableGroups = filterByUserPermissions(config.availableGroups, token);
  }

  res.json(config);
});
```

## Advanced: User-Based Filtering

You can filter the available groups based on the user's groups from the JWT token:

```python
def filter_groups_by_user(available_groups, user_token):
    """
    Filter available groups based on user's group membership

    Example: If user belongs to ["/sports", "/local/elections"],
    only show groups matching those paths
    """
    # Decode JWT token
    user_data = decode_jwt(user_token)
    user_groups = user_data.get("groups", [])

    # Filter availableGroups
    filtered = []
    for group in available_groups:
        # Group paths are now simple hierarchical paths like "/x/y/z"
        group_path = group["value"]

        # Check if user has access to this group path
        if any(group_path.startswith(ug) for ug in user_groups):
            filtered.append(group)

    return filtered
```

## Frontend Implementation

The frontend automatically:
1. Detects subdomain from `window.location.hostname`
2. Calls `GET /api/config/subdomain/{subdomain}`
3. Uses returned config to populate voting group dropdown
4. Falls back to minimal config if backend unavailable

**Frontend Files:**
- `src/services/configService.js` - API client
- `src/config/ConfigContext.jsx` - Config provider
- `src/pages/CreateVote.jsx` - Uses config for group dropdown

## Testing

### Test the endpoint

```bash
# Test Utah config
curl http://localhost:8000/api/config/subdomain/utah

# Test with auth token
curl -H "Authorization: Bearer YOUR_TOKEN" \
     http://localhost:8000/api/config/subdomain/utah

# Test unknown subdomain (should return 404)
curl http://localhost:8000/api/config/subdomain/unknown
```

### Expected Response for Utah

```json
{
  "name": "Utah Region",
  "subdomain": "utah",
  "availableGroups": [
    {
      "value": "/united_states/utah/local/elections",
      "label": "Local Elections",
      "description": "Utah local government elections"
    }
  ]
}
```

## See Also

- [NODES_AND_GROUPS.md](NODES_AND_GROUPS.md) - Node and group path format
- [API_SPEC.md](API_SPEC.md) - Full API specification
- `src/config/subdomainConfig.js` - Frontend reference examples
