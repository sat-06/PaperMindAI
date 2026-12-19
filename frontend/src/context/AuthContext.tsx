import React, { createContext, useCallback, useEffect, useRef, useState } from "react";
import { authApi, ensureVisitorSession } from "../services/auth";
import {
  type BackendStatusState,
  getBackendStatus,
  getVisitorId,
  probeBackendReadiness,
  resetBackendHealthCache,
  resetVisitorIdentity,
  setAuthToken,
  subscribeBackendStatus,
} from "../services/api";
import { papersApi } from "../services/papers";
import type { User } from "../types";

export type AppMode = "demo" | "live";
export type BackendAvailability =
  | "checking"
  | "waking"
  | "slow"
  | "online"
  | "unavailable";

interface AuthContextValue {
  user: User | null;
  visitorId: string;
  loading: boolean;
  appMode: AppMode;
  setAppMode: (mode: AppMode) => void;
  backendAvailability: BackendAvailability;
  backendStatus: BackendStatusState;
  hasLiveHistory: boolean;
  checkBackendHealth: (wake?: boolean) => Promise<boolean>;
  ensureLiveWorkspace: () => Promise<boolean>;
  resetVisitorWorkspace: () => void;
  updateUser: (user: User) => void;
  // Kept for compatibility with any caller references
  logout: () => void;
  refreshUser: () => Promise<void>;
}

export const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [visitorId, setVisitorId] = useState<string>(() => getVisitorId());
  const [user, setUser] = useState<User | null>(null);
  const [appMode, setAppModeState] = useState<AppMode>("demo");
  const [hasLiveHistory, setHasLiveHistory] = useState(false);
  const [backendAvailability, setBackendAvailability] =
    useState<BackendAvailability>("checking");
  const [backendStatus, setBackendStatus] = useState<BackendStatusState>(() =>
    getBackendStatus()
  );
  const userChosenModeRef = useRef<boolean>(false);

  useEffect(() => {
    return subscribeBackendStatus((status) => {
      setBackendStatus(status);
      if (status.phase === "waking") {
        setBackendAvailability("waking");
      } else if (status.phase === "slow") {
        setBackendAvailability("slow");
      } else if (status.phase === "ready") {
        setBackendAvailability("online");
      } else if (status.phase === "error") {
        setBackendAvailability("unavailable");
      }
    });
  }, []);

  const syncVisitorSessionAndHistory = useCallback(async (): Promise<boolean> => {
    try {
      const visitorUser = await ensureVisitorSession();
      setUser(visitorUser);
      setBackendAvailability("online");

      // Check if this returning visitor already has real papers in their workspace
      const papers = await papersApi.list();
      const hasRecords = papers.length > 0;
      setHasLiveHistory(hasRecords);
      if (hasRecords && !userChosenModeRef.current) {
        setAppModeState("live");
      }
      return true;
    } catch {
      return false;
    }
  }, []);

  const checkBackendHealth = useCallback(
    async (wake = false): Promise<boolean> => {
      if (wake) {
        resetBackendHealthCache();
        setBackendAvailability("waking");
        try {
          const ok = await syncVisitorSessionAndHistory();
          if (!ok) {
            setBackendAvailability("unavailable");
          }
          return ok;
        } catch {
          setBackendAvailability("unavailable");
          return false;
        }
      }

      setBackendAvailability("checking");
      const ready = await probeBackendReadiness();
      if (!ready) {
        setBackendAvailability("unavailable");
        return false;
      }
      return syncVisitorSessionAndHistory();
    },
    [syncVisitorSessionAndHistory]
  );

  // Non-blocking initial readiness check so the dashboard always loads immediately in Demo Mode
  useEffect(() => {
    let active = true;
    probeBackendReadiness(5_000)
      .then(async (ready) => {
        if (!active) return;
        if (!ready) {
          setBackendAvailability("unavailable");
          return;
        }
        await syncVisitorSessionAndHistory();
      })
      .catch(() => {
        if (active) setBackendAvailability("unavailable");
      });

    return () => {
      active = false;
    };
  }, [syncVisitorSessionAndHistory]);

  // Periodically check backend availability while offline so users can switch to Live Mode without reloading
  useEffect(() => {
    if (backendAvailability !== "unavailable") return;
    const timer = window.setInterval(() => {
      probeBackendReadiness(5_000)
        .then((ready) => {
          if (ready) {
            syncVisitorSessionAndHistory();
          }
        })
        .catch(() => {});
    }, 30_000);
    return () => window.clearInterval(timer);
  }, [backendAvailability, syncVisitorSessionAndHistory]);

  // If a JWT expires, silently refresh the anonymous visitor session on next auth:unauthorized
  useEffect(() => {
    const handler = () => {
      setAuthToken(null);
      ensureVisitorSession({ forceRefresh: true })
        .then((u) => setUser(u))
        .catch(() => {});
    };
    window.addEventListener("auth:unauthorized", handler);
    return () => window.removeEventListener("auth:unauthorized", handler);
  }, []);

  const setAppMode = useCallback((mode: AppMode) => {
    userChosenModeRef.current = true;
    setAppModeState(mode);
  }, []);

  const ensureLiveWorkspace = useCallback(async (): Promise<boolean> => {
    userChosenModeRef.current = true;
    const ok = await checkBackendHealth(true);
    if (ok) {
      setAppModeState("live");
    }
    return ok;
  }, [checkBackendHealth]);

  const resetVisitorWorkspace = useCallback(() => {
    const next = resetVisitorIdentity();
    setVisitorId(next.visitorId);
    setUser(null);
    setHasLiveHistory(false);
    userChosenModeRef.current = false;
    setAppModeState("demo");
    if (backendAvailability === "online") {
      syncVisitorSessionAndHistory();
    }
  }, [backendAvailability, syncVisitorSessionAndHistory]);

  const refreshUser = useCallback(async () => {
    try {
      const me = await authApi.me();
      setUser(me);
    } catch {
      // Non-fatal in public workspace
    }
  }, []);

  const logout = useCallback(() => {
    resetVisitorWorkspace();
  }, [resetVisitorWorkspace]);

  return (
    <AuthContext.Provider
      value={{
        user,
        visitorId,
        loading: false,
        appMode,
        setAppMode,
        backendAvailability,
        backendStatus,
        hasLiveHistory,
        checkBackendHealth,
        ensureLiveWorkspace,
        resetVisitorWorkspace,
        updateUser: setUser,
        logout,
        refreshUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}
