# Migration Guide: Unified Config Endpoint

## Summary of Changes

The frontend has been refactored to use a **single unified configuration endpoint** instead of multiple environment variables and static JSON files. This makes the frontend deployment-agnostic and allows the backend to control all configuration.

## What Changed

### Frontend Changes

#### 1. **New Unified Config Service** (`src/services/configService.js`)
   - New `fetchAppConfig()` method fetches complete configuration from backend
   - Endpoint: `GET /api/config?subdomain={subdomain}`
   - Returns auth config, region config, and available realms in one call

#### 2. **Enhanced ConfigContext** (`src/config/ConfigContext.jsx`)
   - Now provides `authConfig`, `regionConfig`, and `availableRealms`
   - Single source of truth for all app configuration
   - Supports config refresh via `refetchConfig()`

#### 3. **New Backend-Driven Providers**
   - `BackendAuthProvider` - Selects auth provider based on backend config
   - `BackendRealmProvider` - Gets realm config from backend
   - Replaces environment-variable-based selection

#### 4. **Simplified Environment Variables** (`.env.example`)
   - **ONLY** `VITE_BACKEND_URL` is required
   - All other env vars are now fallback-only
   - Legacy env vars still work for development without backend

### What's Deprecated

These are no longer needed (but kept for backward compatibility):

1. **Static realm configuration files:**
   - `public/realms.json`
   - `cluster_configs/global.votesys.io/realms.json`
   - `cluster_configs/victoria/realms.json`

2. **Environment variables** (now fallback-only):
   - `VITE_USE_AUTH`
   - `VITE_KEYCLOAK_URL`
   - `VITE_KEYCLOAK_REALM`
   - `VITE_KEYCLOAK_CLIENT_ID`
   - `VITE_REALM_STRATEGY`
   - `VITE_REALMS_URL`

3. **Realm provider strategies:**
   - `StaticRealmProvider`
   - `SubdomainRealmProvider`
   - `UserSelectedRealmProvider`
   (Replaced by `BackendRealmProvider`)

## Backend Requirements

### Required Endpoint

You must implement this endpoint:

```
GET /api/config?subdomain={subdomain}
```

See `UNIFIED_CONFIG_API.md` for complete specification.

### Minimal Response

```json
{
  "auth": {
    "enabled": false,
    "provider": "none",
    "realmStrategy": "static"
  },
  "region": {
    "name": "Development",
    "subdomain": "localhost",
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

### Full Response Example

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

## Migration Steps

### Step 1: Update Backend

1. Implement `GET /api/config` endpoint (see `UNIFIED_CONFIG_API.md`)
2. Migrate realm configurations from `cluster_configs/` to your backend
3. Test the endpoint returns correct config for each subdomain

### Step 2: Update Frontend Environment

1. Update `.env` or `.env.production`:
   ```bash
   # Simplified config - only backend URL needed
   VITE_BACKEND_URL=https://api.yourdomain.com
   ```

2. Remove old environment variables (they're now ignored in production)

### Step 3: Deploy Frontend

1. Build frontend: `npm run build`
2. Deploy to your hosting platform
3. Frontend will now fetch config from backend on load

### Step 4: Verify

1. Open browser console and check for:
   ```
   [ConfigProvider] Fetching unified config for subdomain: {subdomain}
   [ConfigProvider] Config loaded for region: {region_name}
   [BackendAuthProvider] Using Keycloak authentication
   [BackendRealmProvider] Using realm config from backend
   ```

2. Verify authentication works
3. Verify voting groups are displayed correctly

## Development Workflow

### With Backend Running

1. Start backend: `./run_backend.sh` (or your backend command)
2. Ensure backend serves `/api/config` endpoint
3. Start frontend: `npm run dev`
4. Frontend will fetch config from backend

### Without Backend (Fallback Mode)

1. Create `.env.local`:
   ```bash
   VITE_BACKEND_URL=http://localhost:8000
   VITE_USE_AUTH=false
   VITE_KEYCLOAK_URL=http://localhost:8080
   VITE_KEYCLOAK_REALM=tfs_user
   VITE_KEYCLOAK_CLIENT_ID=tfs_user_web_app
   VITE_REALM_STRATEGY=static
   ```

2. Start frontend: `npm run dev`
3. Frontend will use fallback config when backend is unavailable

## Testing

### Test Local Development (NoAuth)

```bash
# Terminal 1: Start backend with NoAuth config
# Backend should return:
curl http://localhost:8000/api/config?subdomain=localhost
# {"auth": {"enabled": false, "provider": "none", ...}, ...}

# Terminal 2: Start frontend
npm run dev
```

Expected: App loads without authentication

### Test Production (Keycloak)

```bash
# Backend should return:
curl https://api.victoria.votesys.io/api/config?subdomain=ballarat
# {"auth": {"enabled": true, "provider": "keycloak", ...}, ...}

# Deploy frontend
npm run build
# Deploy build/ to hosting
```

Expected: App redirects to Keycloak login

## Rollback Plan

If you need to rollback to the old system:

### Option 1: Use Git

```bash
git revert <commit-hash>
```

### Option 2: Use Legacy Providers

1. Update `src/auth/index.js`:
   ```javascript
   // Change this:
   export const AuthProvider = BackendAuthProvider;

   // To this:
   const USE_AUTH = import.meta.env.VITE_USE_AUTH === 'true';
   export const AuthProvider = USE_AUTH ? KeycloakAuthProvider : NoAuthProvider;
   ```

2. Update `src/auth/realm/index.js`:
   ```javascript
   // Change this:
   const RealmProvider = BackendRealmProvider;

   // To this:
   const REALM_STRATEGY = import.meta.env.VITE_REALM_STRATEGY || 'static';
   const RealmProvider = /* old selection logic */;
   ```

3. Restore old `.env.example`

## Troubleshooting

### Issue: "Loading configuration..." never finishes

**Cause:** Backend endpoint not responding

**Solutions:**
1. Check backend is running: `curl http://localhost:8000/api/config?subdomain=localhost`
2. Check CORS headers allow frontend origin
3. Check browser console for network errors
4. Use fallback mode (add legacy env vars)

### Issue: "Failed to load configuration"

**Cause:** Backend returns invalid response

**Solutions:**
1. Check backend response format matches spec
2. Verify required fields are present (`auth`, `region`, `region.availableGroups`)
3. Check backend logs for errors

### Issue: Authentication doesn't work

**Cause:** Incorrect Keycloak configuration from backend

**Solutions:**
1. Verify backend returns correct `keycloakUrl`, `realm`, `clientId`
2. Check Keycloak server is running
3. Verify realm and client exist in Keycloak
4. Check browser console for Keycloak errors

### Issue: No voting groups shown

**Cause:** Backend returns empty `availableGroups`

**Solutions:**
1. Check backend database has groups for the subdomain
2. Verify user has permissions (if using auth token filtering)
3. Check backend logs for filtering logic

## Benefits After Migration

### For Development

- ✅ Single `.env` file with just `VITE_BACKEND_URL`
- ✅ No need to rebuild frontend for config changes
- ✅ Easy to test different configurations

### For Production

- ✅ Same frontend build works across all environments
- ✅ Configuration managed centrally on backend
- ✅ User-specific filtering of voting groups
- ✅ Easy to add new regions without frontend changes
- ✅ Keycloak URLs not exposed in frontend bundles

### For DevOps

- ✅ Simplified deployment process
- ✅ No environment-specific builds
- ✅ Configuration changes don't require frontend redeploy
- ✅ Easier to manage multi-tenant deployments

## Questions?

See:
- `UNIFIED_CONFIG_API.md` - Complete backend API specification
- `CLAUDE.md` - General project documentation
- `BACKEND_CONFIG_ENDPOINT.md` - Legacy subdomain config docs
