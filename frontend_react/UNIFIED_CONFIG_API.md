# Unified Config API Specification

## Overview

The frontend now uses a **single unified configuration endpoint** instead of multiple environment variables and static configuration files. This makes the frontend deployment-agnostic and allows the backend to control all configuration based on:

- Deployment environment (dev, staging, production)
- Cluster (global, victoria, etc.)
- Subdomain detection
- User permissions (via auth token)

## Endpoint

```
GET /api/config?subdomain={subdomain}
```

### Query Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `subdomain` | string | Yes | The detected subdomain from the frontend (e.g., "ballarat", "utah", "localhost") |

### Headers

| Header | Required | Description |
|--------|----------|-------------|
| `Authorization` | No | Bearer token for user-specific filtering of voting groups |

## Response Format

```json
{
  "auth": {
    "enabled": true,
    "provider": "keycloak",
    "keycloakUrl": "https://auth.victoria.votesys.io",
    "realm": "ballarat",
    "clientId": "votesys_web_app",
    "realmStrategy": "subdomain"
  },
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
        "value": "/australia/victoria/ballarat/referendums",
        "label": "Local Referendums",
        "description": "Ballarat community referendums"
      }
    ]
  },
  "availableRealms": [
    {
      "id": "ballarat",
      "name": "City of Ballarat",
      "description": "Ballarat City Council",
      "keycloakUrl": "https://auth.victoria.votesys.io",
      "clientId": "votesys_web_app",
      "icon": "🏙️"
    }
  ]
}
```

## Field Descriptions

### `auth` object (required)

Configuration for authentication.

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `enabled` | boolean | Yes | Whether authentication is enabled |
| `provider` | string | Yes | Auth provider type: `"keycloak"` or `"none"` |
| `keycloakUrl` | string | Conditional | Keycloak server URL (required if provider is "keycloak") |
| `realm` | string | Conditional | Keycloak realm name (required if provider is "keycloak") |
| `clientId` | string | Conditional | Keycloak client ID (required if provider is "keycloak") |
| `realmStrategy` | string | Yes | Realm selection strategy: `"static"`, `"subdomain"`, or `"user-selected"` |

**Realm Strategies:**
- `"static"`: Single realm for all users (realm specified in `realm` field)
- `"subdomain"`: Realm extracted from subdomain (e.g., `ballarat.example.com` → realm: `ballarat`)
- `"user-selected"`: User chooses from `availableRealms` list (show realm picker UI)

### `region` object (required)

Configuration for the region/subdomain.

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `name` | string | Yes | Human-readable region name (e.g., "City of Ballarat") |
| `subdomain` | string | Yes | The subdomain identifier |
| `availableGroups` | array | Yes | List of available voting groups for this region/user |

**availableGroups array items:**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `value` | string | Yes | Group identifier in `/x/y/z` hierarchical format |
| `label` | string | Yes | Display name for the group |
| `description` | string | No | Longer description of the group |

### `availableRealms` array (optional)

Only include this field if `realmStrategy` is `"user-selected"`. Contains list of realms user can choose from.

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `id` | string | Yes | Realm identifier (used as realm name in Keycloak) |
| `name` | string | Yes | Human-readable realm name |
| `description` | string | No | Description of the realm |
| `keycloakUrl` | string | Yes | Keycloak server URL for this realm |
| `clientId` | string | Yes | Keycloak client ID for this realm |
| `icon` | string | No | Emoji or icon for UI display |

## Example Responses

### Example 1: Victoria Cluster (Subdomain Strategy)

**Request:**
```
GET /api/config?subdomain=ballarat
```

**Response:**
```json
{
  "auth": {
    "enabled": true,
    "provider": "keycloak",
    "keycloakUrl": "https://auth.victoria.votesys.io",
    "realm": "ballarat",
    "clientId": "votesys_web_app",
    "realmStrategy": "subdomain"
  },
  "region": {
    "name": "City of Ballarat",
    "subdomain": "ballarat",
    "availableGroups": [
      {
        "value": "/australia/victoria/ballarat/council/elections",
        "label": "Council Elections",
        "description": "Ballarat City Council elections"
      }
    ]
  }
}
```

### Example 2: Global Cluster (User-Selected Strategy)

**Request:**
```
GET /api/config?subdomain=www
```

**Response:**
```json
{
  "auth": {
    "enabled": true,
    "provider": "keycloak",
    "realmStrategy": "user-selected"
  },
  "region": {
    "name": "Global",
    "subdomain": "www",
    "availableGroups": []
  },
  "availableRealms": [
    {
      "id": "united_states",
      "name": "United States",
      "description": "Twitter users in the United States",
      "keycloakUrl": "https://auth.global.votesys.io",
      "clientId": "votesys_web_app",
      "icon": "🇺🇸"
    },
    {
      "id": "japan",
      "name": "Japan",
      "description": "Twitter users in Japan",
      "keycloakUrl": "https://auth.global.votesys.io",
      "clientId": "votesys_web_app",
      "icon": "🇯🇵"
    }
  ]
}
```

### Example 3: Development (NoAuth)

**Request:**
```
GET /api/config?subdomain=localhost
```

**Response:**
```json
{
  "auth": {
    "enabled": false,
    "provider": "none",
    "realmStrategy": "static"
  },
  "region": {
    "name": "Development Environment",
    "subdomain": "localhost",
    "availableGroups": [
      {
        "value": "/dev/test/votes",
        "label": "Test Votes",
        "description": "Development test voting"
      }
    ]
  }
}
```

### Example 4: Static Realm (Single Realm for All Users)

**Request:**
```
GET /api/config?subdomain=app
```

**Response:**
```json
{
  "auth": {
    "enabled": true,
    "provider": "keycloak",
    "keycloakUrl": "http://localhost:8080",
    "realm": "tfs_user",
    "clientId": "tfs_user_web_app",
    "realmStrategy": "static"
  },
  "region": {
    "name": "TFS Application",
    "subdomain": "app",
    "availableGroups": [
      {
        "value": "/default/general",
        "label": "General Voting",
        "description": "Default voting group"
      }
    ]
  }
}
```

## Backend Implementation Guidelines

### Subdomain Detection

The backend should detect the subdomain from:
1. Query parameter `subdomain` (most reliable, passed by frontend)
2. `Host` header (e.g., `ballarat.votesys.io` → `ballarat`)
3. `X-Forwarded-Host` header (if behind a proxy)

### User-Specific Filtering

When `Authorization` header is present:
1. Parse the JWT token
2. Extract user permissions/roles
3. Filter `availableGroups` based on user access
4. Only return groups the user is authorized to vote in

### Configuration Sources

The backend should determine configuration from:
1. **Environment variables** - Deployment environment, cluster name
2. **Database** - Region configs, available groups, realm mappings
3. **Keycloak admin API** - Available realms (optional)
4. **Static config files** - Default fallbacks

### Example Backend Logic (Pseudocode)

```python
def get_config(subdomain: str, auth_token: Optional[str] = None):
    # Determine cluster from environment
    cluster = os.getenv("CLUSTER_NAME", "local")

    # Get region config from database
    region = db.get_region_by_subdomain(subdomain)

    # Get auth config for cluster
    if cluster == "victoria":
        auth_config = {
            "enabled": True,
            "provider": "keycloak",
            "keycloakUrl": "https://auth.victoria.votesys.io",
            "realm": subdomain,  # realm = subdomain
            "clientId": "votesys_web_app",
            "realmStrategy": "subdomain"
        }
    elif cluster == "global":
        auth_config = {
            "enabled": True,
            "provider": "keycloak",
            "realmStrategy": "user-selected"
        }
        available_realms = db.get_available_realms()
    else:  # local development
        auth_config = {
            "enabled": False,
            "provider": "none",
            "realmStrategy": "static"
        }

    # Get available groups (filter by user if token provided)
    if auth_token:
        user = parse_jwt(auth_token)
        groups = db.get_groups_for_user(region, user)
    else:
        groups = db.get_groups_for_region(region)

    return {
        "auth": auth_config,
        "region": {
            "name": region.name,
            "subdomain": subdomain,
            "availableGroups": groups
        },
        "availableRealms": available_realms if "user-selected" else None
    }
```

## Error Responses

### 404 Not Found

When subdomain is not recognized:

```json
{
  "error": "Region not found",
  "subdomain": "unknown",
  "message": "No configuration found for subdomain 'unknown'"
}
```

### 500 Internal Server Error

When backend encounters an error:

```json
{
  "error": "Configuration error",
  "message": "Failed to load region configuration"
}
```

## Frontend Fallback Behavior

If the backend endpoint is unavailable, the frontend will fall back to environment variables:
- `VITE_BACKEND_URL`
- `VITE_USE_AUTH`
- `VITE_KEYCLOAK_URL`
- `VITE_KEYCLOAK_REALM`
- `VITE_KEYCLOAK_CLIENT_ID`
- `VITE_REALM_STRATEGY`

This allows local development without a backend.

## Migration Notes

### What Changed

**Before:**
- Frontend had static `realms.json` files for each cluster
- Environment variables determined auth configuration
- Multiple realm provider strategies hardcoded in frontend

**After:**
- Single backend endpoint provides all configuration
- Frontend is deployment-agnostic
- Backend controls all configuration logic

### Benefits

1. **No frontend rebuilds** for config changes
2. **Environment-specific** configs handled by backend
3. **User-specific filtering** of voting groups
4. **Centralized** configuration management
5. **Security** - Keycloak URLs not exposed in frontend bundles

### Backward Compatibility

The old configuration files (`cluster_configs/`, `public/realms.json`) are no longer used but kept for reference. Environment variables still work as fallback when backend is unavailable.
