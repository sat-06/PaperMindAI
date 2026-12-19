import {
  apiRequest,
  ensureBackendReady,
  getAuthToken,
  getOrCreateVisitorIdentity,
  setAuthToken,
  TIMEOUTS,
} from "./api";
import type { TokenResponse, User } from "../types";

let activeVisitorAuthPromise: Promise<User> | null = null;

export const authApi = {
  register: async (payload: {
    email: string;
    full_name: string;
    password: string;
    institution?: string;
    research_focus?: string;
    preferred_language?: string;
  }) => {
    await ensureBackendReady();
    return apiRequest<TokenResponse>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
      timeoutMs: TIMEOUTS.AUTH,
    });
  },

  login: async (payload: { email: string; password: string }) => {
    await ensureBackendReady();
    return apiRequest<TokenResponse>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
      timeoutMs: TIMEOUTS.AUTH,
    });
  },

  visitorSession: (payload: {
    visitor_id: string;
    visitor_secret: string;
    preferred_language?: string;
  }) =>
    apiRequest<TokenResponse>("/api/auth/visitor", {
      method: "POST",
      body: JSON.stringify(payload),
      timeoutMs: TIMEOUTS.AUTH,
    }),

  me: async (signal?: AbortSignal) => {
    await ensureBackendReady({ signal });
    return apiRequest<User>("/api/auth/me", {
      timeoutMs: TIMEOUTS.AUTH,
      signal,
    });
  },

  updateProfile: (payload: {
    full_name?: string;
    institution?: string;
    research_focus?: string;
    preferred_language?: string;
  }) =>
    apiRequest<User>("/api/auth/me", {
      method: "PATCH",
      body: JSON.stringify(payload),
      timeoutMs: TIMEOUTS.AUTH,
    }),
};

/**
 * Ensure the browser's anonymous visitor identity has a valid backend-issued JWT.
 * Deduplicated across concurrent callers; never requires user registration.
 */
export async function ensureVisitorSession(options?: {
  forceRefresh?: boolean;
  signal?: AbortSignal;
}): Promise<User> {
  if (activeVisitorAuthPromise && !options?.forceRefresh) {
    return activeVisitorAuthPromise;
  }

  const promise = (async () => {
    await ensureBackendReady({ signal: options?.signal });
    const existingToken = getAuthToken();
    const { visitorId, visitorSecret } = getOrCreateVisitorIdentity();

    if (existingToken && !options?.forceRefresh) {
      try {
        return await apiRequest<User>("/api/auth/me", {
          timeoutMs: TIMEOUTS.AUTH,
          signal: options?.signal,
        });
      } catch {
        setAuthToken(null);
      }
    }

    const res = await authApi.visitorSession({
      visitor_id: visitorId,
      visitor_secret: visitorSecret,
    });
    setAuthToken(res.access_token);
    return res.user;
  })().finally(() => {
    activeVisitorAuthPromise = null;
  });

  activeVisitorAuthPromise = promise;
  return promise;
}
