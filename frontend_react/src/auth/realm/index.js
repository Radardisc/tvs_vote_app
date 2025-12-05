import BackendRealmProvider from './BackendRealmProvider';

// Legacy imports kept for backward compatibility
import StaticRealmProvider from './StaticRealmProvider';
import SubdomainRealmProvider from './SubdomainRealmProvider';
import UserSelectedRealmProvider from './UserSelectedRealmProvider';

/**
 * The RealmProvider now uses BackendRealmProvider which gets all configuration
 * from the unified backend config endpoint via ConfigContext.
 *
 * The backend determines which realm strategy to use (static, subdomain, user-selected)
 * based on the deployment configuration.
 *
 * Legacy providers (Static, Subdomain, UserSelected) are still available but deprecated.
 */
const RealmProvider = BackendRealmProvider;

console.log('[RealmProvider] Using BackendRealmProvider (config from backend)');

export {
  RealmProvider,
  // Legacy exports
  StaticRealmProvider,
  SubdomainRealmProvider,
  UserSelectedRealmProvider
};
export { useRealm } from './RealmContext';
