import { RealmContext } from './RealmContext';
import { useConfig } from '../../config/ConfigContext';
import RealmPicker from '../../components/RealmPicker';

/**
 * Backend-Driven Realm Provider
 * Gets realm configuration from the unified backend config endpoint
 * This provider works with all realm strategies (static, subdomain, user-selected)
 * as the backend determines which strategy to use
 */
const BackendRealmProvider = ({ children }) => {
  const { authConfig, availableRealms, loading } = useConfig();

  // If config is still loading, show loading state
  if (loading) {
    return (
      <RealmContext.Provider value={null}>
        <div style={{
          display: 'flex',
          justifyContent: 'center',
          alignItems: 'center',
          height: '100vh',
          fontSize: '1.2rem',
          color: '#666'
        }}>
          Loading configuration...
        </div>
      </RealmContext.Provider>
    );
  }

  // If no auth config, something went wrong
  if (!authConfig) {
    return (
      <RealmContext.Provider value={null}>
        <div style={{
          display: 'flex',
          justifyContent: 'center',
          alignItems: 'center',
          height: '100vh',
          flexDirection: 'column',
          fontSize: '1.2rem',
          color: '#d00'
        }}>
          <p>Failed to load configuration</p>
          <p style={{ fontSize: '0.9rem', color: '#666' }}>
            Please check backend connection
          </p>
        </div>
      </RealmContext.Provider>
    );
  }

  // For user-selected strategy, show realm picker if we have multiple realms
  if (authConfig.realmStrategy === 'user-selected' && availableRealms?.length > 0) {
    // We'll handle realm selection differently - the realm picker should update
    // the config context, not manage its own state
    // For now, we'll use the first realm if auth config has a realm already set
    if (!authConfig.realm) {
      const handleRealmSelect = (realm) => {
        console.log('[BackendRealmProvider] Realm selection not yet implemented:', realm.id);
        // TODO: Update config context with selected realm
      };

      return <RealmPicker onRealmSelect={handleRealmSelect} />;
    }
  }

  // Provide realm configuration to children
  const realmConfig = {
    realm: authConfig.realm,
    keycloakUrl: authConfig.keycloakUrl,
    clientId: authConfig.clientId,
    strategy: authConfig.realmStrategy || 'backend'
  };

  console.log('[BackendRealmProvider] Using realm config from backend:', realmConfig);

  return (
    <RealmContext.Provider value={realmConfig}>
      {children}
    </RealmContext.Provider>
  );
};

export default BackendRealmProvider;
