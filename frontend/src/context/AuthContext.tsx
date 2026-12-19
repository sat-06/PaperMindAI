import React, { createContext, useCallback, useEffect, useState } from "react";
import { authApi } from "../services/auth";
import {
  ApiError,
  type BackendStatusState,
  getAuthToken,
  getBackendStatus,
  setAuthToken,
  subscribeBackendStatus,
} from "../services/api";
import type { User } from "../types";

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  connectionError: string | null;
  backendStatus: BackendStatusState;
  login: (email: string, password: string) => Promise<void>;
  register: (payload: {
    email: string;
    full_name: string;
    password: string;
    institution?: string;
    research_focus?: string;
    preferred_language?: string;
  }) => Promise<void>;
  logout: () => void;
  refreshUser: () => Promise<void>;
  updateUser: (user: User) => void;
}

export const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [connectionError, setConnectionError] = useState<string | null>(null);
  const [backendStatus, setBackendStatus] = useState<BackendStatusState>(() =>
    getBackendStatus()
  );

  useEffect(() => {
    return subscribeBackendStatus(setBackendStatus);
  }, []);

  const logout = useCallback(() => {
    setAuthToken(null);
    setUser(null);
    setConnectionError(null);
  }, []);

  const refreshUser = useCallback(async () => {
    const token = getAuthToken();
    if (!token) {
      setUser(null);
      setConnectionError(null);
      setLoading(false);
      return;
    }
    setLoading(true);
    setConnectionError(null);
    try {
      const me = await authApi.me();
      setUser(me);
      setConnectionError(null);
    } catch (err) {
      if (err instanceof ApiError && (err.status === 401 || err.status === 403)) {
        setAuthToken(null);
        setUser(null);
        setConnectionError(null);
      } else {
        // Keep token on transient/cold-start errors so user can retry without re-authenticating
        setUser(null);
        setConnectionError(
          err instanceof Error
            ? err.message
            : "Unable to reach the backend service. Please retry."
        );
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  useEffect(() => {
    const handler = () => logout();
    window.addEventListener("auth:unauthorized", handler);
    return () => window.removeEventListener("auth:unauthorized", handler);
  }, [logout]);

  const login = useCallback(async (email: string, password: string) => {
    setConnectionError(null);
    const res = await authApi.login({ email, password });
    setAuthToken(res.access_token);
    setUser(res.user);
  }, []);

  const register = useCallback(
    async (payload: {
      email: string;
      full_name: string;
      password: string;
      institution?: string;
      research_focus?: string;
      preferred_language?: string;
    }) => {
      setConnectionError(null);
      const res = await authApi.register(payload);
      setAuthToken(res.access_token);
      setUser(res.user);
    },
    []
  );

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        connectionError,
        backendStatus,
        login,
        register,
        logout,
        refreshUser,
        updateUser: setUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}
