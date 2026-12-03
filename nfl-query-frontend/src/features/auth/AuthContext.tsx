import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';

import * as api from '@/api/endpoints';
import type { User } from '@/api/endpoints';

interface AuthContextValue {
  user: User | null;
  token: string | null;
  ready: boolean;
  login: (username: string, password: string) => Promise<void>;
  register: (username: string, email: string, password: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);
const STORAGE_KEY = 'token';

function readStoredToken(): string | null {
  try {
    return sessionStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}

function storeToken(token: string | null): void {
  try {
    if (token) sessionStorage.setItem(STORAGE_KEY, token);
    else sessionStorage.removeItem(STORAGE_KEY);
  } catch {
    // Without storage the login simply lasts until reload.
  }
}

// Holds the signed-in user. A stored token is verified against /auth/profile once on load before it is trusted.
export function AuthProvider({ children }: { children: ReactNode }) {
  const [stored] = useState(readStoredToken);
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [ready, setReady] = useState(stored === null);

  useEffect(() => {
    if (!stored) return;

    api
      .getProfile(stored)
      .then((profile) => {
        setToken(stored);
        setUser(profile);
      })
      .catch(() => storeToken(null))
      .finally(() => setReady(true));
  }, [stored]);

  const accept = useCallback((response: api.AuthResponse) => {
    if (!response.token || !response.user) throw new Error('The server did not return a session.');
    storeToken(response.token);
    setToken(response.token);
    setUser(response.user);
  }, []);

  const login = useCallback(
    async (username: string, password: string) => accept(await api.login(username, password)),
    [accept],
  );

  const register = useCallback(
    async (username: string, email: string, password: string) => accept(await api.register(username, email, password)),
    [accept],
  );

  const logout = useCallback(() => {
    storeToken(null);
    setToken(null);
    setUser(null);
  }, []);

  const value = useMemo(
    () => ({ user, token, ready, login, register, logout }),
    [user, token, ready, login, register, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth must be used inside AuthProvider');
  return context;
}
