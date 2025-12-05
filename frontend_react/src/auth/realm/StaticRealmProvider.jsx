import { RealmContext } from './RealmContext';

/**
 * Static Realm Provider
 * Returns a static realm configuration from environment variables
 * This is the default strategy matching the original behavior
 */
const StaticRealmProvider = ({ children }) => {
  const realmConfig = {
    realm: import.meta.env.VITE_KEYCLOAK_REALM || 'tvs_vote_app',
    keycloakUrl: import.meta.env.VITE_KEYCLOAK_URL || 'http://localhost:8080',
    clientId: import.meta.env.VITE_KEYCLOAK_CLIENT_ID || 'tvs_vote_app_client',
    strategy: 'static'
  };

  return (
    <RealmContext.Provider value={realmConfig}>
      {children}
    </RealmContext.Provider>
  );
};

export default StaticRealmProvider;
