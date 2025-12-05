import { useConfig } from '../config/ConfigContext';
import KeycloakAuthProvider from './KeycloakAuthProvider';
import NoAuthProvider from './NoAuthProvider';

/**
 * Backend-Driven Auth Provider
 * Selects the appropriate auth provider based on backend configuration
 *
 * If authConfig.enabled is true and provider is 'keycloak', uses KeycloakAuthProvider
 * Otherwise uses NoAuthProvider for development/testing
 */
const BackendAuthProvider = ({ children }) => {
  const { authConfig, loading } = useConfig();

  // If config is still loading, show loading state
  if (loading || !authConfig) {
    return (
      <div style={{
        display: 'flex',
        justifyContent: 'center',
        alignItems: 'center',
        height: '100vh',
        fontSize: '1.2rem',
        color: '#666'
      }}>
        Loading authentication...
      </div>
    );
  }

  // Select auth provider based on backend config
  const useKeycloak = authConfig.enabled && authConfig.provider === 'keycloak';

  if (useKeycloak) {
    console.log('[BackendAuthProvider] Using Keycloak authentication');
    return <KeycloakAuthProvider>{children}</KeycloakAuthProvider>;
  } else {
    console.log('[BackendAuthProvider] Using NoAuth (development mode)');
    return <NoAuthProvider>{children}</NoAuthProvider>;
  }
};

export default BackendAuthProvider;
