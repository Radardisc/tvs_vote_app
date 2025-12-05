import BackendAuthProvider from './BackendAuthProvider';
import KeycloakAuthProvider from './KeycloakAuthProvider';
import NoAuthProvider from './NoAuthProvider';

/**
 * Auth Configuration
 *
 * The AuthProvider now uses BackendAuthProvider which gets its configuration
 * from the unified backend config endpoint via ConfigContext.
 *
 * The backend determines whether to use Keycloak or NoAuth based on:
 * - authConfig.enabled (true/false)
 * - authConfig.provider ('keycloak' or 'none')
 *
 * Legacy environment variable VITE_USE_AUTH is still supported as a fallback
 * when backend is unavailable.
 */

// Use BackendAuthProvider which reads from ConfigContext
export const AuthProvider = BackendAuthProvider;

// Export individual providers for direct use if needed (legacy/testing)
export { KeycloakAuthProvider, NoAuthProvider, BackendAuthProvider };

// Export the auth hook
export { useAuth } from './AuthContext';
