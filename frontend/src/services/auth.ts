import { apiRequest } from "./api";
import type { TokenResponse, User } from "../types";

export const authApi = {
  register: (payload: {
    email: string;
    full_name: string;
    password: string;
    institution?: string;
    research_focus?: string;
    preferred_language?: string;
  }) =>
    apiRequest<TokenResponse>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  login: (payload: { email: string; password: string }) =>
    apiRequest<TokenResponse>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  me: () => apiRequest<User>("/api/auth/me"),

  updateProfile: (payload: {
    full_name?: string;
    institution?: string;
    research_focus?: string;
    preferred_language?: string;
  }) =>
    apiRequest<User>("/api/auth/me", {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
};
