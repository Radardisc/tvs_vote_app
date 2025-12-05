import { useMemo } from 'react';
import { RealmContext } from './RealmContext';

/**
 * Subdomain Realm Provider
 * Extracts realm name from subdomain of the current hostname
 *
 * Examples:
 *   - tfs_app_user.localhost:3000 → realm: tfs_app_user
 *   - admin_realm.example.com → realm: admin_realm
 *   - localhost:3000 → realm: (default fallback)
 */
const SubdomainRealmProvider = ({ children }) => {
  const realmConfig = useMemo(() => {
    const hostname = window.location.hostname;
    const defaultRealm = import.meta.env.VITE_KEYCLOAK_REALM || 'tfs_user';

    // Extract subdomain
    let realm = defaultRealm;

    // Remove port if present (shouldn't be in hostname, but just in case)
    const cleanHostname = hostname.split(':')[0];

    // Split by dots
    const parts = cleanHostname.split('.');

    // If we have more than 1 part, first part is potentially a subdomain
    // Handle cases like:
    //   - tfs_app_user.localhost (2 parts) → subdomain: tfs_app_user
    //   - tfs_app_user.example.com (3 parts) → subdomain: tfs_app_user
    //   - localhost (1 part) → no subdomain
    //   - example.com (2 parts) → no subdomain (treat as base domain)

    if (parts.length >= 2) {
      const potentialSubdomain = parts[0];
      const baseDomain = parts.slice(1).join('.');

      // Check if base domain is 'localhost' or a real TLD
      // For localhost: any subdomain is valid
      // For real domains: only use subdomain if we have 3+ parts (subdomain.domain.tld)
      const isLocalhost = baseDomain === 'localhost';
      const hasMultipleParts = parts.length >= 3;

      if (isLocalhost || hasMultipleParts) {
        // Validate subdomain (alphanumeric, underscores, hyphens)
        if (/^[a-zA-Z0-9_-]+$/.test(potentialSubdomain)) {
          realm = potentialSubdomain;
        }
      }
    }

    console.log(`[SubdomainRealmProvider] Hostname: ${hostname} → Realm: ${realm}`);

    return {
      realm,
      keycloakUrl: import.meta.env.VITE_KEYCLOAK_URL || 'http://localhost:8080',
      clientId: import.meta.env.VITE_KEYCLOAK_CLIENT_ID || 'tfs_user_web_app',
      strategy: 'subdomain'
    };
  }, []); // Only compute once on mount

  return (
    <RealmContext.Provider value={realmConfig}>
      {children}
    </RealmContext.Provider>
  );
};

export default SubdomainRealmProvider;
