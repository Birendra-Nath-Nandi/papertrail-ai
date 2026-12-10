import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

import { api, ApiError } from "../services/api";
import type { User } from "../types/api";

const TOKEN_KEY = "papertrail_token";

interface AuthContextValue {
  token: string | null;
  user: User | null;
  initialising: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem(TOKEN_KEY));
  const [user, setUser] = useState<User | null>(null);
  const [initialising, setInitialising] = useState(Boolean(token));

  const logout = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY);
    setToken(null);
    setUser(null);
  }, []);

  useEffect(() => {
    if (!token) {
      setInitialising(false);
      return;
    }
    let cancelled = false;
    api.auth
      .me(token)
      .then((profile) => {
        if (!cancelled) setUser(profile);
      })
      .catch((error: unknown) => {
        if (!cancelled) {
          if (error instanceof ApiError && error.status === 401) logout();
          else setUser(null);
        }
      })
      .finally(() => {
        if (!cancelled) setInitialising(false);
      });
    return () => {
      cancelled = true;
    };
  }, [token, logout]);

  const applyAuth = useCallback((accessToken: string, profile: User) => {
    localStorage.setItem(TOKEN_KEY, accessToken);
    setToken(accessToken);
    setUser(profile);
  }, []);

  const login = useCallback(
    async (email: string, password: string) => {
      const result = await api.auth.login(email, password);
      applyAuth(result.access_token, result.user);
    },
    [applyAuth],
  );

  const register = useCallback(
    async (email: string, password: string) => {
      const result = await api.auth.register(email, password);
      applyAuth(result.access_token, result.user);
    },
    [applyAuth],
  );

  const value = useMemo(
    () => ({ token, user, initialising, login, register, logout }),
    [token, user, initialising, login, register, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside AuthProvider");
  return context;
}
