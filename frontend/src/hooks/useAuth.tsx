import React, { createContext, useContext, useEffect, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ApiError, apiRequest, setCsrfToken } from '@/lib/api';
import type { AuthResponse, User } from '@/types/api';

interface AuthContextValue {
  user: User | null;
  isLoading: boolean;
  sessionExpired: boolean;
  clearSessionExpired: () => void;
  setSession: (auth: AuthResponse) => void;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const qc = useQueryClient();
  const [sessionExpired, setSessionExpired] = useState(false);

  const { data, isLoading, refetch } = useQuery({
    queryKey: ['auth', 'me'],
    queryFn: async ({ signal }) => {
      const res = await apiRequest<{ user: User | null; csrf_token: string | null }>('/api/v1/auth/session', { signal });
      if (signal.aborted) return null;
      setCsrfToken(res.csrf_token);
      return res.user;
    },
    retry: false,
    staleTime: 60_000,
  });

  const clearPrivateData = () => {
    void qc.cancelQueries({ queryKey: ['auth', 'me'] });
    qc.removeQueries({ predicate: query => query.queryKey[0] !== 'auth' });
    qc.getMutationCache().clear();
  };

  useEffect(() => {
    const onExpired = () => {
      clearPrivateData();
      setSessionExpired(true);
      setCsrfToken(null);
      qc.setQueryData(['auth', 'me'], null);
    };
    window.addEventListener('bm:session-expired', onExpired);
    return () => window.removeEventListener('bm:session-expired', onExpired);
  }, [qc]);

  const setSession = (auth: AuthResponse) => {
    clearPrivateData();
    setCsrfToken(auth.csrf_token);
    setSessionExpired(false);
    qc.setQueryData(['auth', 'me'], auth.user);
    qc.invalidateQueries({ queryKey: ['cart'] });
  };

  const logout = async () => {
    try {
      await apiRequest('/api/v1/auth/logout', { method: 'POST' });
    } catch (error) {
      if (!(error instanceof ApiError && error.status === 401)) throw error;
    }
    setCsrfToken(null);
    clearPrivateData();
    qc.setQueryData(['auth', 'me'], null);
  };

  const refreshUser = async () => {
    await refetch();
  };

  return (
    <AuthContext.Provider
      value={{
        user: data ?? null,
        isLoading,
        sessionExpired,
        clearSessionExpired: () => setSessionExpired(false),
        setSession,
        logout,
        refreshUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
