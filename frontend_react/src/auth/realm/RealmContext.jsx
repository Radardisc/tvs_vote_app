import { createContext, useContext } from 'react';

/**
 * Realm Context
 * Provides realm configuration to the application
 */
export const RealmContext = createContext(null);

/**
 * Hook to access realm configuration
 * @returns {Object} Realm configuration
 * @returns {string} realm - The Keycloak realm name
 * @returns {string} keycloakUrl - The Keycloak server URL
 * @returns {string} clientId - The Keycloak client ID
 * @returns {string} strategy - The realm provider strategy being used
 */
export const useRealm = () => {
  const context = useContext(RealmContext);
  if (!context) {
    throw new Error('useRealm must be used within a RealmProvider');
  }
  return context;
};
