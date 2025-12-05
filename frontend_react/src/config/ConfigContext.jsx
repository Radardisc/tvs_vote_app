import React, { createContext, useContext, useState, useEffect } from 'react';
import { getSubdomain } from '../utils/subdomain';
import { fetchAppConfig, getFallbackConfig } from '../services/configService';

/**
 * Context for unified application configuration
 *
 * Provides:
 * - subdomain: Current detected subdomain
 * - appConfig: Complete configuration from backend (auth + region + availableRealms)
 * - authConfig: Auth configuration (Keycloak URL, realm, client ID, etc.)
 * - regionConfig: Region configuration (name, availableGroups)
 * - availableGroups: Quick access to available voting groups
 * - availableRealms: Available realms for user-selected strategy
 * - loading: Whether config is being fetched
 * - error: Error message if config fetch failed
 * - refetchConfig: Function to reload configuration
 */
const ConfigContext = createContext(null);

/**
 * ConfigProvider component that detects subdomain and fetches unified configuration from backend
 *
 * This provider:
 * 1. Detects the subdomain from window.location on mount
 * 2. Fetches complete app config from backend API (auth + region + realms)
 * 3. Falls back to environment-based config if backend is unavailable
 * 4. Makes config available to all child components via useConfig hook
 *
 * @param {Object} props
 * @param {React.ReactNode} props.children - Child components
 */
export const ConfigProvider = ({ children }) => {
  const [subdomain] = useState(() => getSubdomain());
  const [appConfig, setAppConfig] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadConfig = async (token = null) => {
    try {
      console.log(`[ConfigProvider] Fetching unified config for subdomain: ${subdomain}`);
      const fetchedConfig = await fetchAppConfig(subdomain, token);
      setAppConfig(fetchedConfig);
      console.log(`[ConfigProvider] Config loaded for region: ${fetchedConfig.region.name}`);
      setError(null);
    } catch (err) {
      console.error('[ConfigProvider] Failed to fetch config, using fallback:', err);
      setError(err.message);
      // Use fallback config if backend is unavailable
      setAppConfig(getFallbackConfig(subdomain));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadConfig();
  }, [subdomain]);

  const value = {
    subdomain,
    appConfig,
    authConfig: appConfig?.auth || null,
    regionConfig: appConfig?.region || null,
    availableGroups: appConfig?.region?.availableGroups || [],
    availableRealms: appConfig?.availableRealms || [],
    regionName: appConfig?.region?.name || 'Loading...',
    loading,
    error,
    refetchConfig: loadConfig
  };

  return (
    <ConfigContext.Provider value={value}>
      {children}
    </ConfigContext.Provider>
  );
};

/**
 * Hook to access unified application configuration
 *
 * @returns {Object} Configuration object
 * @returns {string} .subdomain - Detected subdomain
 * @returns {Object} .appConfig - Complete config object
 * @returns {Object} .authConfig - Auth configuration
 * @returns {Object} .regionConfig - Region configuration
 * @returns {Array} .availableGroups - Available voting groups
 * @returns {Array} .availableRealms - Available realms (for user-selected strategy)
 * @returns {string} .regionName - Human-readable region name
 * @returns {boolean} .loading - Whether config is being fetched
 * @returns {string|null} .error - Error message if any
 * @returns {Function} .refetchConfig - Function to reload config (optionally with token)
 *
 * @example
 * const { subdomain, authConfig, availableGroups, regionName } = useConfig();
 */
export const useConfig = () => {
  const context = useContext(ConfigContext);
  if (!context) {
    throw new Error('useConfig must be used within a ConfigProvider');
  }
  return context;
};

export default ConfigContext;
