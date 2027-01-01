import { apiDownloadBlob, apiRequest, ensureBackendReady, TIMEOUTS } from "./api";
import type { DashboardStats, GeneratedReport, ReportListParams } from "../types";

export const reportsApi = {
  list: (params?: ReportListParams) => {
    const qs = new URLSearchParams();
    if (params?.limit !== undefined) qs.set("limit", String(params.limit));
    if (params?.offset !== undefined) qs.set("offset", String(params.offset));
    const query = qs.toString();
    return apiRequest<GeneratedReport[]>(`/api/reports${query ? `?${query}` : ""}`);
  },

  generate: (payload: {
    report_type: "summary" | "comparison" | "research_gaps";
    source_id: string;
    file_format: "pdf" | "docx";
    title?: string;
  }) =>
    apiRequest<GeneratedReport>("/api/reports/generate", {
      method: "POST",
      body: JSON.stringify(payload),
      timeoutMs: TIMEOUTS.LONG_RUNNING,
    }),

  downloadBlob: (reportId: string) =>
    apiDownloadBlob(`/api/reports/${reportId}/download`, {
      timeoutMs: TIMEOUTS.LONG_RUNNING,
    }),

  delete: (reportId: string) =>
    apiRequest<void>(`/api/reports/${reportId}`, { method: "DELETE" }),
};

export const dashboardApi = {
  stats: async () => {
    await ensureBackendReady();
    return apiRequest<DashboardStats>("/api/dashboard/stats", {
      timeoutMs: TIMEOUTS.DEFAULT,
    });
  },
};
