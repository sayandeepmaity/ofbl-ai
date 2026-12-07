import { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { api } from '../api/client';
import { cacheService } from '../services/cacheService';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  // Load user from localStorage on mount
  useEffect(() => {
    const storedUser = localStorage.getItem('user');
    const accessToken = localStorage.getItem('accessToken');

    if (storedUser && accessToken) {
      try {
        setUser(JSON.parse(storedUser));
      } catch (e) {
        localStorage.removeItem('user');
        localStorage.removeItem('accessToken');
        localStorage.removeItem('refreshToken');
      }
    }
    setLoading(false);
  }, []);

  const login = useCallback(async (username, password) => {
    const response = await api.login(username, password);
    const { access, refresh, user: userData } = response.data;

    localStorage.setItem('accessToken', access);
    localStorage.setItem('refreshToken', refresh);
    localStorage.setItem('user', JSON.stringify(userData));

    setUser(userData);
    return userData;
  }, []);

  const logout = useCallback(() => {
    localStorage.removeItem('accessToken');
    localStorage.removeItem('refreshToken');
    localStorage.removeItem('user');
    cacheService.clearAll();
    setUser(null);
  }, []);

  const refreshUser = useCallback(async () => {
    try {
      const response = await api.getProfile();
      const userData = response.data;
      localStorage.setItem('user', JSON.stringify(userData));
      setUser(userData);
      return userData;
    } catch (error) {
      console.error('Failed to refresh user:', error);
      return null;
    }
  }, []);

  // Helper functions for role checking
  const hasRole = useCallback((roleName) => {
    if (!user?.roles) return false;
    return user.roles.some(r => r.name === roleName);
  }, [user]);

  const isAdmin = useCallback(() => hasRole('admin'), [hasRole]);

  const canManageUsers = useCallback(() => {
    return hasRole('admin') || hasRole('user_management');
  }, [hasRole]);

  const canViewWordCloud = useCallback(() => {
    return hasRole('admin') || hasRole('wordcloud_viewer');
  }, [hasRole]);

  const canViewAIChat = useCallback(() => {
    return hasRole('admin') || hasRole('ai_chat_viewer');
  }, [hasRole]);

  const canViewStatistics = useCallback(() => {
    return hasRole('admin') || hasRole('stat_viewer');
  }, [hasRole]);

  const getDepartmentalRoles = useCallback(() => {
    if (!user?.roles) return [];
    return user.roles.filter(r => r.is_departmental);
  }, [user]);

  const value = {
    user,
    loading,
    login,
    logout,
    refreshUser,
    hasRole,
    isAdmin,
    canManageUsers,
    canViewWordCloud,
    canViewAIChat,
    canViewStatistics,
    getDepartmentalRoles,
    isAuthenticated: !!user,
  };

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}

export default AuthContext;
