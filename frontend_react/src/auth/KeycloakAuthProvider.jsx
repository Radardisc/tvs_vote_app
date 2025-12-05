import React, { useState, useEffect, useMemo, useRef } from 'react';
import Keycloak from 'keycloak-js';
import AuthContext from './AuthContext';
import { useRealm } from './realm';

export const KeycloakAuthProvider = ({ children }) => {
  const { realm, keycloakUrl, clientId } = useRealm();
  const [authenticated, setAuthenticated] = useState(false);
  const [loading, setLoading] = useState(true);
  const [user, setUser] = useState(null);
  const isInitialized = useRef(false);

  // Create Keycloak instance with realm configuration from context
  const keycloak = useMemo(() => {
    console.log(`[KeycloakAuthProvider] Initializing with realm: ${realm}, URL: ${keycloakUrl}, clientId: ${clientId}`);
    return new Keycloak({
      url: keycloakUrl,
      realm: realm,
      clientId: clientId
    });
  }, [realm, keycloakUrl, clientId]);

  useEffect(() => {
    // Prevent double initialization in React StrictMode
    if (isInitialized.current) {
      return;
    }
    isInitialized.current = true;

    keycloak
      .init({
        onLoad: 'login-required',
        pkceMethod: 'S256'
      })
      .then(auth => {
        setAuthenticated(auth);
        if (auth) {
          // Extract roles from Keycloak token
          const realmRoles = keycloak.tokenParsed?.realm_access?.roles || [];
          const clientRoles = keycloak.tokenParsed?.resource_access?.[clientId]?.roles || [];
          const allRoles = [...new Set([...realmRoles, ...clientRoles])];

          console.log('[KeycloakAuthProvider] User roles:', allRoles);

          setUser({
            username: keycloak.tokenParsed?.preferred_username,
            email: keycloak.tokenParsed?.email,
            name: keycloak.tokenParsed?.name,
            roles: allRoles,
          });
        } else {
          keycloak.login();
        }
        setLoading(false);
      })
      .catch(error => {
        console.error('Keycloak init error:', error);
        setLoading(false);
      });
  }, [keycloak]);

  const login = async () => {
    await keycloak.login();
  };

  const logout = async () => {
    await keycloak.logout();
  };

  const getToken = () => {
    return keycloak.token;
  };

  const getUserInfo = () => {
    return user;
  };

  const value = {
    authenticated,
    loading,
    user,
    login,
    logout,
    getToken,
    getUserInfo,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

export default KeycloakAuthProvider;
