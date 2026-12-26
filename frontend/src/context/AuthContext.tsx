import React, { createContext, useContext, useEffect, useState, useCallback } from 'react';
import client, { clearSession, currentSession, installSession, revokeSession } from '../api/client';
import type { User, TokenResponse } from '../types';

interface AuthContextType {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, fullName: string) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  const fetchUser = useCallback(async () => {
    const session = currentSession();
    try {
      const { data } = await client.get<User>('/auth/me');
      setUser(data);
    } catch (error) {
      if (session === currentSession()) {
        setUser(null);
        clearSession();
      }
      throw error;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const token = localStorage.getItem('access_token');
    if (token) {
      fetchUser().catch(() => {});
    } else {
      setLoading(false);
    }
  }, [fetchUser]);

  const login = async (email: string, password: string) => {
    const { data } = await client.post<TokenResponse>('/auth/login', { email, password });
    installSession(data);
    await fetchUser();
  };

  const register = async (email: string, password: string, fullName: string) => {
    await client.post('/auth/register', { email, password, full_name: fullName });
    await login(email, password);
  };

  const logout = async () => {
    const session = currentSession();
    await revokeSession();
    if (session !== currentSession()) return;
    clearSession();
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
