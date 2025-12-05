# Keycloak Group Sync Scheduler Integration

This document explains how to integrate the Keycloak group sync scheduler into your FastAPI application.

## Overview

The Keycloak group sync scheduler automatically monitors config files and syncs group definitions to Keycloak when changes are detected. It runs as a background task integrated into the FastAPI application lifecycle.

## Components

### 1. Library Code (`src/keycloak_group_sync.py`)

Provides the core functionality:
- **ConfigFileMonitor**: Tracks file timestamps and detects changes
- **GroupExtractor**: Extracts group definitions from config files
- **KeycloakGroupSyncer**: Syncs groups to Keycloak
- **ConfigGroupSyncManager**: Coordinates the entire process

### 2. Scheduler (`src/keycloak_sync_scheduler.py`)

Background task runner that:
- Runs in a continuous loop
- Checks for config file changes at configured interval
- Syncs groups to Keycloak when changes detected
- On first run, syncs all groups

### 3. Configuration (Environment Variables)

```bash
# Enable/disable the scheduler
KEYCLOAK_SYNC_ENABLED=true

# How often to check for config changes (seconds)
KEYCLOAK_SYNC_INTERVAL_SECONDS=300  # 5 minutes

# Directory containing config files
CONFIG_DIR=config  # or /app/config in Docker
```

## Integration into FastAPI

### Option 1: Modify `src/main.py` (Recommended)

Add the scheduler to your FastAPI application startup/shutdown:

```python
from fastapi import FastAPI
from src.keycloak_sync_scheduler import (
    start_keycloak_sync_scheduler,
    stop_keycloak_sync_scheduler
)

app = FastAPI()

@app.on_event("startup")
async def startup_event():
    """Start background schedulers on application startup."""

    # Start TVS scheduler (existing)
    # await start_tvs_scheduler()

    # Start Keycloak group sync scheduler (new)
    await start_keycloak_sync_scheduler()

@app.on_event("shutdown")
async def shutdown_event():
    """Stop background schedulers on application shutdown."""

    # Stop TVS scheduler (existing)
    # await stop_tvs_scheduler()

    # Stop Keycloak group sync scheduler (new)
    await stop_keycloak_sync_scheduler()
```

### Option 2: Run as Standalone Process

You can also run the scheduler as a separate process:

```bash
# Activate venv
source venv/bin/activate

# Run scheduler
ENV_FILE=.env.local python -m src.keycloak_sync_scheduler
```

## Environment Configuration Examples

### Local Development (`.env.local`)

```bash
# Enable sync for local development
KEYCLOAK_SYNC_ENABLED=true

# Check every 5 minutes
KEYCLOAK_SYNC_INTERVAL_SECONDS=300

# Local config directory
CONFIG_DIR=config
```

### Production Docker (`.env.docker`)

```bash
# Enable sync in production
KEYCLOAK_SYNC_ENABLED=true

# Check every 10 minutes in production
KEYCLOAK_SYNC_INTERVAL_SECONDS=600

# Mounted config directory in container
CONFIG_DIR=/app/config
```

### Testing (`.env.test`)

```bash
# Disable sync during tests
KEYCLOAK_SYNC_ENABLED=false

KEYCLOAK_SYNC_INTERVAL_SECONDS=300
CONFIG_DIR=config
```

## Behavior

### First Run

On the first run after startup:
1. Scans all config files in `CONFIG_DIR`
2. Extracts all groups from `defaultGroups` fields
3. Syncs all groups to Keycloak
4. Stores file timestamps in memory

### Subsequent Runs

On each subsequent run (every `KEYCLOAK_SYNC_INTERVAL_SECONDS`):
1. Checks file modification timestamps
2. If no changes detected → skips sync
3. If changes detected → re-syncs ALL groups to Keycloak
4. Updates stored timestamps

### What Gets Synced

The scheduler looks for groups defined in config files:

```json
{
  "region": {
    "name": "Utah",
    "defaultGroups": [
      {
        "value": "/utah/general",
        "label": "General Voting"
      },
      {
        "value": "/utah/sports",
        "label": "Sports Fans"
      }
    ]
  }
}
```

Groups are normalized to Keycloak format:
- Config: `/utah/general` or `utah/general`
- Keycloak: `/utah/general` (always leading slash)

## Logging

The scheduler logs:
- Startup/shutdown events
- Config file changes detected
- Groups synced successfully
- Any errors during sync

Example logs:
```
2025-01-21 10:00:00 - src.keycloak_sync_scheduler - INFO - Keycloak Group Sync Scheduler started
2025-01-21 10:00:00 - src.keycloak_sync_scheduler - INFO - Config: KeycloakSyncConfig(enabled=True, sync_interval=300s, config_dir=config)
2025-01-21 10:00:00 - src.keycloak_group_sync - INFO - First run: syncing all groups to Keycloak
2025-01-21 10:00:00 - src.keycloak_group_sync - INFO - Found 15 unique groups across 3 files
2025-01-21 10:00:01 - src.keycloak_group_sync - INFO - ✓ Group ready: /utah/general
2025-01-21 10:00:01 - src.keycloak_sync_scheduler - INFO - Sync completed: 3 files, 15 groups, 15 synced, 0 failed
```

## Testing

### Test the Library Functions

```python
from pathlib import Path
from src.keycloak_group_sync import ConfigFileMonitor, GroupExtractor
from src.kc_admin import KeycloakAdminClient

# Test file monitoring
monitor = ConfigFileMonitor(Path("config"))
changed = monitor.get_changed_files()
print(f"Changed files: {changed}")

# Test group extraction
extractor = GroupExtractor()
groups = extractor.extract_groups_from_files(Path("config"), ["localhost@config.json"])
print(f"Groups found: {groups}")
```

### Test the Scheduler

```bash
# Enable verbose logging
export KEYCLOAK_SYNC_ENABLED=true
export KEYCLOAK_SYNC_INTERVAL_SECONDS=30

# Run scheduler
python -m src.keycloak_sync_scheduler
```

### Manually Sync Groups (One-time)

Use the existing script for manual syncs:

```bash
python bin/sync_groups_to_keycloak.py --env .env.local
```

## Disabling the Scheduler

To disable the scheduler, set in your environment file:

```bash
KEYCLOAK_SYNC_ENABLED=false
```

The scheduler will not start, and no background tasks will run.

## Docker Integration

When running in Docker with mounted config:

```yaml
# docker-compose.yml
services:
  app:
    image: tvs-vote-app:latest
    volumes:
      - ./production-config:/app/config:ro
    environment:
      KEYCLOAK_SYNC_ENABLED: "true"
      KEYCLOAK_SYNC_INTERVAL_SECONDS: "600"
      CONFIG_DIR: "/app/config"
```

The scheduler will:
1. Monitor `/app/config` inside the container
2. Detect changes to mounted config files
3. Sync groups to Keycloak automatically

## Troubleshooting

### Scheduler Not Starting

Check logs for:
```
Keycloak group sync scheduler is disabled (KEYCLOAK_SYNC_ENABLED=false)
```

Solution: Set `KEYCLOAK_SYNC_ENABLED=true`

### Failed to Connect to Keycloak

Ensure service account has proper roles:
- `manage-users` (realm-management)
- `view-users` (realm-management)

### Groups Not Syncing

Check:
1. Config files are valid JSON
2. `defaultGroups` field exists in config
3. Config directory path is correct
4. File permissions allow reading

### High CPU Usage

Increase sync interval:
```bash
KEYCLOAK_SYNC_INTERVAL_SECONDS=600  # 10 minutes
```

## Performance Considerations

- **File Scanning**: Very fast (just checks timestamps)
- **Group Sync**: Only happens when files change
- **Memory Usage**: Minimal (stores only filenames and timestamps)
- **Recommended Interval**: 300-600 seconds (5-10 minutes)

## Security Notes

- Scheduler runs with same permissions as FastAPI app
- Uses Keycloak service account for group management
- Config files should be read-only in production
- No sensitive data stored in memory (only filenames/timestamps)
