# Cluster Configuration Files

This directory contains static configuration files for different voting system deployments/clusters.

## File Naming Convention

```
{subdomain}@config.json
```

Examples:
- `localhost@config.json` - Local development
- `utah.us@config.json` - Utah state cluster
- `victoria@config.json` - Victoria, Australia cluster
- `global@config.json` - Global multi-realm cluster

## Configuration Schema

```json
{
  "auth": {
    "enabled": true|false,
    "provider": "keycloak"|"none",
    "keycloakUrl": "https://auth.example.com",
    "realm": "realm_name",
    "clientId": "client_id",
    "realmStrategy": "static"|"subdomain"|"user-selected"
  },
  "region": {
    "name": "Human Readable Name",
    "subdomain": "subdomain",
    "defaultGroups": [
      {
        "value": "node@/group/path",
        "label": "Display Label",
        "description": "Optional description"
      }
    ]
  },
  "userGroupMapping": {
    "enabled": true|false,
    "mapFromKeycloakGroups": true|false,
    "groupPrefix": "optional/prefix"
  },
  "availableRealms": [
    {
      "id": "realm_id",
      "name": "Realm Name",
      "description": "Description",
      "keycloakUrl": "https://auth.example.com",
      "clientId": "client_id",
      "icon": "🌎"
    }
  ]
}
```

## Field Descriptions

### `auth` object

Authentication configuration for this cluster.

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `enabled` | boolean | Yes | Enable/disable authentication |
| `provider` | string | Yes | Auth provider: "keycloak" or "none" |
| `keycloakUrl` | string | Conditional | Keycloak server URL (required if provider="keycloak") |
| `realm` | string | Conditional | Keycloak realm name (required for "static" strategy) |
| `clientId` | string | Conditional | Keycloak client ID (required if provider="keycloak") |
| `realmStrategy` | string | Yes | How realm is determined: "static", "subdomain", or "user-selected" |

**Realm Strategies:**
- `static` - Single realm for all users (specified in `realm` field)
- `subdomain` - Realm determined by subdomain (e.g., `ballarat.example.com` → realm: `ballarat`)
- `user-selected` - User chooses from `availableRealms` list (show realm picker UI)

### `region` object

Regional/cluster information.

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `name` | string | Yes | Human-readable region name |
| `subdomain` | string | Yes | Subdomain identifier |
| `defaultGroups` | array | Yes | Default voting groups available to users |

**defaultGroups items:**

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `value` | string | Yes | Group ID in `node@/group/path` format |
| `label` | string | Yes | Display name for dropdown/UI |
| `description` | string | No | Longer description shown in UI |

### `userGroupMapping` object

Controls how user's Keycloak groups map to available voting groups.

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `enabled` | boolean | Yes | Enable user-specific group filtering |
| `mapFromKeycloakGroups` | boolean | No | Convert user's Keycloak groups to voting groups |
| `groupPrefix` | string | No | Only include Keycloak groups with this prefix |

**Behavior:**
- If `enabled: false` - All users see `defaultGroups`
- If `enabled: true` and user authenticated - Filter groups based on user's Keycloak groups
- If `mapFromKeycloakGroups: true` - Convert Keycloak groups like `brazil@/sports` to voting groups

### `availableRealms` array

List of selectable realms. Only include if `realmStrategy: "user-selected"`.

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `id` | string | Yes | Realm identifier |
| `name` | string | Yes | Display name |
| `description` | string | No | Description shown in realm picker |
| `keycloakUrl` | string | Yes | Keycloak server for this realm |
| `clientId` | string | Yes | Client ID for this realm |
| `icon` | string | No | Emoji or icon for UI |

## Example Use Cases

### Single Realm (Development)

```json
{
  "auth": {
    "enabled": true,
    "provider": "keycloak",
    "keycloakUrl": "http://localhost:8080",
    "realm": "tfs_user",
    "clientId": "tfs_python_backend",
    "realmStrategy": "static"
  },
  "region": {
    "name": "Development",
    "subdomain": "localhost",
    "defaultGroups": [...]
  },
  "userGroupMapping": {
    "enabled": true,
    "mapFromKeycloakGroups": true
  }
}
```

All users authenticate to the same `tfs_user` realm. Available groups are filtered by user's Keycloak group membership.

### Multi-Node Regional Cluster

```json
{
  "auth": {
    "enabled": true,
    "provider": "keycloak",
    "keycloakUrl": "https://auth.utah.votesys.io",
    "realm": "utah",
    "clientId": "votesys_web_app",
    "realmStrategy": "static"
  },
  "region": {
    "name": "State of Utah",
    "subdomain": "utah.us",
    "defaultGroups": [
      {
        "value": "united_states/utah@/state/elections",
        "label": "State Elections"
      },
      {
        "value": "united_states/utah/salt_lake_city@/city/elections",
        "label": "Salt Lake City Elections"
      }
    ]
  },
  "userGroupMapping": {
    "enabled": true,
    "mapFromKeycloakGroups": true,
    "groupPrefix": "united_states/utah"
  }
}
```

Users authenticate to `utah` realm. Only Keycloak groups starting with `united_states/utah` are mapped to voting groups.

### Global Cluster with User-Selected Realms

```json
{
  "auth": {
    "enabled": true,
    "provider": "keycloak",
    "realmStrategy": "user-selected"
  },
  "region": {
    "name": "Global",
    "subdomain": "global",
    "defaultGroups": []
  },
  "availableRealms": [
    {
      "id": "united_states",
      "name": "United States",
      "keycloakUrl": "https://auth.global.votesys.io",
      "clientId": "votesys_web_app",
      "icon": "🇺🇸"
    },
    {
      "id": "japan",
      "name": "Japan",
      "keycloakUrl": "https://auth.global.votesys.io",
      "clientId": "votesys_web_app",
      "icon": "🇯🇵"
    }
  ],
  "userGroupMapping": {
    "enabled": false
  }
}
```

User selects their country/realm before logging in. Each realm may have different users and groups.

## Creating a New Cluster Config

1. **Copy an example config:**
   ```bash
   cp localhost@config.json mycity@config.json
   ```

2. **Edit the configuration:**
   - Update `auth` section with your Keycloak details
   - Set `region.name` and `region.subdomain`
   - Add your voting groups to `region.defaultGroups`
   - Configure `userGroupMapping` if needed

3. **Validate JSON:**
   ```bash
   cat mycity@config.json | python -m json.tool
   ```

4. **Test the endpoint:**
   ```bash
   curl http://localhost:8000/api/config?subdomain=mycity
   ```

5. **Deploy:**
   - Include this config file in your deployment package
   - Set `CONFIG_DIR` environment variable if using a custom location

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `CONFIG_DIR` | `config` | Directory containing config files |

## Packaging for Deployment

For different node deployments, you can package cluster-specific configs:

```
node-utah/
  └── config/
      └── utah.us@config.json

node-victoria/
  └── config/
      └── victoria@config.json

node-global/
  └── config/
      ├── global@config.json
      └── localhost@config.json  (for local testing)
```

Each package only contains the config files relevant to that deployment.
