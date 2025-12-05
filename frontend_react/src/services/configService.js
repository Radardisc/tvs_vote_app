/**
 * Service for fetching unified application configuration from the backend
 *
 * This service provides a single endpoint that returns ALL configuration needed by the frontend:
 * - Authentication configuration (Keycloak URL, realm, client ID)
 * - Region/subdomain configuration
 * - Available voting groups
 * - Available realms (for user-selected strategy)
 *
 * This approach ensures:
 * - Frontend is deployment-agnostic (no environment-specific builds)
 * - Configuration is centralized on the backend
 * - Single source of truth for all config
 */

const BACKEND_URL = import.meta.env.VITE_BACKEND_URL || 'http://localhost:8000';

/**
 * Fetch complete application configuration from backend
 *
 * The backend should return a unified JSON response like:
 * {
 *   "auth": {
 *     "enabled": true,
 *     "provider": "keycloak",  // or "none" for NoAuth
 *     "keycloakUrl": "https://auth.victoria.votesys.io",
 *     "realm": "ballarat",
 *     "clientId": "votesys_web_app",
 *     "realmStrategy": "subdomain"  // "static", "subdomain", or "user-selected"
 *   },
 *   "region": {
 *     "name": "City of Ballarat",
 *     "subdomain": "ballarat",
 *     "availableGroups": [
 *       {
 *         "value": "/australia/victoria/ballarat/council/elections",
 *         "label": "Council Elections",
 *         "description": "Ballarat City Council elections"
 *       }
 *     ]
 *   },
 *   "availableRealms": [
 *     // Only included if realmStrategy is "user-selected"
 *     {
 *       "id": "ballarat",
 *       "name": "City of Ballarat",
 *       "description": "Ballarat City Council",
 *       "keycloakUrl": "https://auth.victoria.votesys.io",
 *       "clientId": "votesys_web_app",
 *       "icon": "🏙️"
 *     }
 *   ]
 * }
 *
 * @param {string} subdomain - The detected subdomain
 * @param {string|null} token - Optional auth token for user-specific filtering
 * @returns {Promise<Object>} Complete configuration object
 * @throws {Error} If the request fails
 */
export const fetchAppConfig = async (subdomain, token = null) => {
  try {
    const url = `${BACKEND_URL}/api/config?subdomain=${encodeURIComponent(subdomain)}`;

    const headers = {
      'Content-Type': 'application/json',
    };

    // Include auth token if available for user-specific filtering
    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }

    const response = await fetch(url, {
      method: 'GET',
      headers,
    });

    if (!response.ok) {
      throw new Error(`Failed to fetch config: ${response.status} ${response.statusText}`);
    }

    const config = await response.json();

    // Validate response structure
    if (!config.auth || !config.region) {
      throw new Error('Invalid config response: missing required fields (auth, region)');
    }

    if (!config.region.availableGroups || !Array.isArray(config.region.availableGroups)) {
      throw new Error('Invalid config response: missing availableGroups array');
    }

    return config;
  } catch (error) {
    console.error('[ConfigService] Error fetching app config:', error);
    throw error;
  }
};

/**
 * Legacy method for backward compatibility
 * @deprecated Use fetchAppConfig instead
 */
export const fetchSubdomainConfig = async (subdomain, token = null) => {
  const config = await fetchAppConfig(subdomain, token);
  return config.region;
};

/**
 * Fallback configuration for when the backend is unavailable
 * This allows the app to function in development/testing without the backend
 *
 * @param {string} subdomain - The detected subdomain
 * @returns {Object} Complete fallback configuration
 */
export const getFallbackConfig = (subdomain) => {
  console.warn('[ConfigService] Using fallback config for subdomain:', subdomain);

  // Use environment variables if available, otherwise use sensible defaults
  const useAuth = import.meta.env.VITE_USE_AUTH === 'true';
  const keycloakUrl = import.meta.env.VITE_KEYCLOAK_URL || 'http://localhost:8080';
  const realm = import.meta.env.VITE_KEYCLOAK_REALM || subdomain || 'tfs_user';
  const clientId = import.meta.env.VITE_KEYCLOAK_CLIENT_ID || 'tfs_user_web_app';
  const realmStrategy = import.meta.env.VITE_REALM_STRATEGY || 'static';

  // Development fallback - complete config structure
  return {
    auth: {
      enabled: useAuth,
      provider: useAuth ? 'keycloak' : 'none',
      keycloakUrl,
      realm,
      clientId,
      realmStrategy
    },
    region: {
      name: subdomain === 'localhost' || !subdomain
        ? 'Development (Fallback)'
        : `${subdomain} (Fallback)`,
      subdomain: subdomain || 'localhost',
      availableGroups: [
        {
          value: '/' + (subdomain || 'default') + '/general',
          label: 'General Voting',
          description: 'Default voting group (backend unavailable)'
        }
      ]
    },
    availableRealms: realmStrategy === 'user-selected' ? [
      {
        id: realm,
        name: 'Default Realm',
        description: 'Fallback realm configuration',
        keycloakUrl,
        clientId,
        icon: '🔧'
      }
    ] : undefined
  };
};
