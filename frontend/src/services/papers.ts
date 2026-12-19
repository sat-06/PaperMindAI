import { apiDownloadBlob, apiRequest } from "./api";
import type { Paper, PaperDetail, PaperStatusResponse } from "../types";

export const papersApi = {
  list: (params?: {
    search?: string;
    status?: string;
    sort_by?: string;
    sort_dir?: string;
  }) => {
    const qs = new URLSearchParams();
    if (params?.search) qs.set("search", params.search);
    if (params?.status && params.status !== "all") qs.set("status", params.status);
    if (params?.sort_by) qs.set("sort_by", params.sort_by);
    if (params?.sort_dir) qs.set("sort_dir", params.sort_dir);
    const query = qs.toString();
    return apiRequest<Paper[]>(`/api/papers${query ? `?${query}` : ""}`);
  },

  upload: (formData: FormData) =>
    apiRequest<PaperDetail>("/api/papers/upload", {
      method: "POST",
      body: formData,
      timeoutMs: 90_000,
    }),

  get: (paperId: string) => apiRequest<PaperDetail>(`/api/papers/${paperId}`),

  getStatus: (paperId: string) =>
    apiRequest<PaperStatusResponse>(`/api/papers/${paperId}/status`),

  update: (
    paperId: string,
    payload: Partial<
      Pick<Paper, "title" | "authors" | "publication_year" | "venue" | "abstract" | "tags">
    >
  ) =>
    apiRequest<Paper>(`/api/papers/${paperId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  reprocess: (paperId: string, forceOcr = false) =>
    apiRequest<PaperDetail>(
      `/api/papers/${paperId}/reprocess?force_ocr=${forceOcr}`,
      { method: "POST" }
    ),

  runOcr: (payload: {
    paper_id: string;
    language: string;
    content_type: "printed" | "handwritten" | "mixed";
  }) =>
    apiRequest<PaperDetail>("/api/ocr/process", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  downloadBlob: (paperId: string) => apiDownloadBlob(`/api/papers/${paperId}/download`),

  delete: (paperId: string) =>
    apiRequest<void>(`/api/papers/${paperId}`, { method: "DELETE" }),
};
