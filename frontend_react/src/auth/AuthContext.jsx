import { createContext, useContext } from 'react';

/**
 * Auth Context Interface
 * All auth providers must implement this interface
 */
const AuthContext = createContext({
  // Auth state
  authenticated: false,
  loading: true,
  user: null,

  // Auth methods
  login: async () => {},
  logout: async () => {},
  getToken: () => null,

  // User info
  getUserInfo: () => null,
});

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};

export default AuthContext;
