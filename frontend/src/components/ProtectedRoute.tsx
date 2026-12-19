import React from "react";
import { Navigate, useLocation } from "react-router-dom";
import { Loader2, RefreshCw } from "lucide-react";
import { useAuth } from "../hooks/useAuth";
import { Button } from "./ui/Button";
import { Skeleton } from "./ui/Skeleton";

export function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { user, loading, connectionError, backendStatus, refreshUser, logout } = useAuth();
  const location = useLocation();

  if (loading) {
    const isColdStart =
      backendStatus.phase === "waking" || backendStatus.phase === "slow";
    return (
      <div className="min-h-screen bg-canvas flex items-center justify-center p-6">
        <div className="max-w-sm w-full space-y-4 text-center">
          <Skeleton className="h-6 w-40 mx-auto" />
          <Skeleton className="h-32 w-full" />
          {isColdStart && (
            <div className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2.5 text-xs text-amber-900 flex items-center justify-center gap-2">
              <Loader2 className="w-3.5 h-3.5 animate-spin shrink-0" />
              <span>{backendStatus.message}</span>
            </div>
          )}
        </div>
      </div>
    );
  }

  if (!user && connectionError) {
    return (
      <div className="min-h-screen bg-canvas flex items-center justify-center p-6">
        <div className="max-w-md w-full rounded-2xl border border-zinc-200 bg-white p-6 shadow-card text-center space-y-4">
          <h2 className="font-serif text-xl font-semibold text-ink">
            Backend Connection Interrupted
          </h2>
          <p className="text-sm text-ink-secondary">{connectionError}</p>
          <div className="flex flex-wrap items-center justify-center gap-2 pt-1">
            <Button
              onClick={() => refreshUser()}
              icon={<RefreshCw className="w-4 h-4" />}
            >
              Retry Connection
            </Button>
            <Button variant="outline" onClick={() => logout()}>
              Sign in again
            </Button>
          </div>
        </div>
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  return <>{children}</>;
}
