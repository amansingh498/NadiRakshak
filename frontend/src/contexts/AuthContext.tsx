import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';

export type UserRole = 'citizen' | 'data_contributor' | 'officer' | 'supervisor' | 'admin';

export interface AuthUser {
  id: number;
  email: string;
  full_name: string;
  role: UserRole;
  auth_provider?: string;
  organization?: string | null;
  agency_id?: number | null;
  is_active: boolean;
  is_approved: boolean;
  is_demo: boolean;
}

interface RegisterPayload {
  email: string;
  full_name: string;
  password: string;
  organization?: string;
  account_type: 'citizen' | 'data_contributor';
}

interface GoogleLoginOptions {
  account_type?: 'citizen' | 'data_contributor';
  organization?: string;
}

interface GoogleLoginResult {
  pendingApproval: boolean;
  user: AuthUser;
}

interface AuthContextValue {
  user: AuthUser | null;
  accessToken: string | null;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  loginWithGoogle: (
    idToken: string,
    options?: GoogleLoginOptions
  ) => Promise<GoogleLoginResult>;
  register: (payload: RegisterPayload) => Promise<AuthUser>;
  logout: () => Promise<void>;
  refreshSession: () => Promise<string | null>;
  authFetch: (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const tokenRef = useRef<string | null>(null);

  const updateToken = useCallback((token: string | null) => {
    tokenRef.current = token;
    setAccessToken(token);
  }, []);

  const refreshSession = useCallback(async (): Promise<string | null> => {
    try {
      const res = await fetch('/api/auth/refresh', {
        method: 'POST',
        credentials: 'include',
      });
      if (!res.ok) {
        setUser(null);
        updateToken(null);
        return null;
      }
      const data = await res.json();
      setUser(data.user);
      updateToken(data.access_token);
      return data.access_token as string;
    } catch {
      setUser(null);
      updateToken(null);
      return null;
    }
  }, [updateToken]);

  useEffect(() => {
    let active = true;
    refreshSession().finally(() => {
      if (active) setIsLoading(false);
    });
    return () => {
      active = false;
    };
  }, [refreshSession]);

  const login = useCallback(
    async (email: string, password: string) => {
      const res = await fetch('/api/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({ email, password }),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || 'Authentication failed.');
      }
      setUser(data.user);
      updateToken(data.access_token);
    },
    [updateToken]
  );

  const loginWithGoogle = useCallback(
    async (idToken: string, options: GoogleLoginOptions = {}): Promise<GoogleLoginResult> => {
      const res = await fetch('/api/auth/google', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({
          id_token: idToken,
          account_type: options.account_type ?? 'citizen',
          organization: options.organization,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || 'Google authentication failed.');
      }
      if (data.pending_approval) {
        return { pendingApproval: true, user: data.user as AuthUser };
      }
      setUser(data.user);
      updateToken(data.access_token);
      return { pendingApproval: false, user: data.user as AuthUser };
    },
    [updateToken]
  );

  const register = useCallback(async (payload: RegisterPayload): Promise<AuthUser> => {
    const res = await fetch('/api/auth/register', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.detail || 'Registration failed.');
    }
    return data.user as AuthUser;
  }, []);

  const logout = useCallback(async () => {
    try {
      await fetch('/api/auth/logout', {
        method: 'POST',
        credentials: 'include',
      });
    } finally {
      setUser(null);
      updateToken(null);
    }
  }, [updateToken]);

  const authFetch = useCallback(
    async (input: RequestInfo | URL, init: RequestInit = {}): Promise<Response> => {
      const headers = new Headers(init.headers);
      if (tokenRef.current) {
        headers.set('Authorization', `Bearer ${tokenRef.current}`);
      }
      let res = await fetch(input, { ...init, headers, credentials: 'include' });
      if (res.status === 401) {
        const refreshed = await refreshSession();
        if (refreshed) {
          headers.set('Authorization', `Bearer ${refreshed}`);
          res = await fetch(input, { ...init, headers, credentials: 'include' });
        }
      }
      return res;
    },
    [refreshSession]
  );

  return (
    <AuthContext.Provider
      value={{
        user,
        accessToken,
        isLoading,
        login,
        loginWithGoogle,
        register,
        logout,
        refreshSession,
        authFetch,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used inside AuthProvider');
  }
  return ctx;
}
