import { apiDownloadBlob, apiRequest, ensureBackendReady, TIMEOUTS } from "./api";
import type { Paper, PaperDetail, PaperListParams, PaperStatusResponse } from "../types";

export const papersApi = {
  list: (params?: PaperListParams) => {
    const qs = new URLSearchParams();
    if (params?.search) qs.set("search", params.search);
    if (params?.status && params.status !== "all") qs.set("status", params.status);
    if (params?.sort_by) qs.set("sort_by", params.sort_by);
    if (params?.sort_dir) qs.set("sort_dir", params.sort_dir);
    if (params?.limit !== undefined) qs.set("limit", String(params.limit));
    if (params?.offset !== undefined) qs.set("offset", String(params.offset));
    const query = qs.toString();
    return apiRequest<Paper[]>(`/api/papers${query ? `?${query}` : ""}`, {
      timeoutMs: TIMEOUTS.DEFAULT,
    });
  },

  upload: async (formData: FormData) => {
    await ensureBackendReady();
    return apiRequest<PaperDetail>("/api/papers/upload", {
      method: "POST",
      body: formData,
      timeoutMs: TIMEOUTS.LONG_RUNNING,
    });
  },

  get: (paperId: string) =>
    apiRequest<PaperDetail>(`/api/papers/${paperId}`, {
      timeoutMs: TIMEOUTS.DEFAULT,
    }),

  getStatus: (paperId: string) =>
    apiRequest<PaperStatusResponse>(`/api/papers/${paperId}/status`, {
      timeoutMs: TIMEOUTS.DEFAULT,
    }),

  update: (
    paperId: string,
    payload: Partial<
      Pick<Paper, "title" | "authors" | "publication_year" | "venue" | "abstract" | "tags">
    >
  ) =>
    apiRequest<Paper>(`/api/papers/${paperId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
      timeoutMs: TIMEOUTS.DEFAULT,
    }),

  reprocess: async (paperId: string, forceOcr = false) => {
    await ensureBackendReady();
    return apiRequest<PaperDetail>(
      `/api/papers/${paperId}/reprocess?force_ocr=${forceOcr}`,
      {
        method: "POST",
        timeoutMs: TIMEOUTS.LONG_RUNNING,
      }
    );
  },

  runOcr: async (payload: {
    paper_id: string;
    language: string;
    content_type: "printed" | "handwritten" | "mixed";
  }) => {
    await ensureBackendReady();
    return apiRequest<PaperDetail>("/api/ocr/process", {
      method: "POST",
      body: JSON.stringify(payload),
      timeoutMs: TIMEOUTS.LONG_RUNNING,
    });
  },

  downloadBlob: (paperId: string) =>
    apiDownloadBlob(`/api/papers/${paperId}/download`, {
      timeoutMs: TIMEOUTS.LONG_RUNNING,
    }),

  delete: (paperId: string) =>
    apiRequest<void>(`/api/papers/${paperId}`, {
      method: "DELETE",
      timeoutMs: TIMEOUTS.DEFAULT,
    }),
};
