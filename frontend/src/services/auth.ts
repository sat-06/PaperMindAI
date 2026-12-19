import { apiRequest, ensureBackendReady, TIMEOUTS } from "./api";
import type { TokenResponse, User } from "../types";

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
