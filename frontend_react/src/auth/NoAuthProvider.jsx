import React, { useState, useEffect } from 'react';
import AuthContext from './AuthContext';

/**
 * NoAuth Provider - Mock authentication for development
 * Automatically authenticates as a mock user
 */
export const NoAuthProvider = ({ children }) => {
  const [authenticated, setAuthenticated] = useState(false);
  const [loading, setLoading] = useState(true);
  const [user] = useState({
    username: 'dev-user',
    email: 'dev@localhost',
    name: 'Development User',
    roles: ['vote-creator'], // Give dev user vote-creator role by default
  });

  useEffect(() => {
    // Simulate async auth initialization
    const timer = setTimeout(() => {
      setAuthenticated(true);
      setLoading(false);
    }, 500);

    return () => clearTimeout(timer);
  }, []);

  const login = async () => {
    setAuthenticated(true);
  };

  const logout = async () => {
    setAuthenticated(false);
  };

  const getToken = () => {
    // Return a mock token for development
    return 'mock-dev-token';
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

export default NoAuthProvider;
