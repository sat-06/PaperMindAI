import { apiDownloadBlob, apiRequest } from "./api";
import type { DashboardStats, GeneratedReport } from "../types";

export const reportsApi = {
  list: () => apiRequest<GeneratedReport[]>("/api/reports"),

  generate: (payload: {
    report_type: "summary" | "comparison" | "research_gaps";
    source_id: string;
    file_format: "pdf" | "docx";
    title?: string;
  }) =>
    apiRequest<GeneratedReport>("/api/reports/generate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  downloadBlob: (reportId: string) =>
    apiDownloadBlob(`/api/reports/${reportId}/download`),

  delete: (reportId: string) =>
    apiRequest<void>(`/api/reports/${reportId}`, { method: "DELETE" }),
};

export const dashboardApi = {
  stats: () => apiRequest<DashboardStats>("/api/dashboard/stats"),
};
