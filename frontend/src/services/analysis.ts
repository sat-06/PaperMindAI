import { apiRequest, TIMEOUTS } from "./api";
import type {
  Comparison,
  ResearchGapAnalysis,
  SemanticSearchResponse,
  Summary,
} from "../types";

export const analysisApi = {
  // Summaries
  listSummaries: (paperId?: string) =>
    apiRequest<Summary[]>(
      `/api/summaries${paperId ? `?paper_id=${encodeURIComponent(paperId)}` : ""}`
    ),
  generateSummary: (payload: {
    paper_id: string;
    detail_level: "concise" | "detailed";
  }) =>
    apiRequest<Summary>("/api/summaries/generate", {
      method: "POST",
      body: JSON.stringify(payload),
      timeoutMs: TIMEOUTS.LONG_RUNNING,
    }),
  deleteSummary: (summaryId: string) =>
    apiRequest<void>(`/api/summaries/${summaryId}`, { method: "DELETE" }),

  // Comparisons
  listComparisons: () => apiRequest<Comparison[]>("/api/comparisons"),
  generateComparison: (payload: { title?: string; paper_ids: string[] }) =>
    apiRequest<Comparison>("/api/comparisons/generate", {
      method: "POST",
      body: JSON.stringify(payload),
      timeoutMs: TIMEOUTS.LONG_RUNNING,
    }),
  deleteComparison: (comparisonId: string) =>
    apiRequest<void>(`/api/comparisons/${comparisonId}`, { method: "DELETE" }),

  // Research Gaps
  listResearchGaps: () => apiRequest<ResearchGapAnalysis[]>("/api/research-gaps"),
  generateResearchGaps: (payload: { title?: string; paper_ids: string[] }) =>
    apiRequest<ResearchGapAnalysis>("/api/research-gaps/generate", {
      method: "POST",
      body: JSON.stringify(payload),
      timeoutMs: TIMEOUTS.LONG_RUNNING,
    }),
  deleteResearchGap: (analysisId: string) =>
    apiRequest<void>(`/api/research-gaps/${analysisId}`, { method: "DELETE" }),

  // Semantic Search
  semanticSearch: (payload: {
    query: string;
    paper_ids?: string[];
    top_k?: number;
    min_score?: number;
  }) =>
    apiRequest<SemanticSearchResponse>("/api/search", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  rebuildIndex: () =>
    apiRequest<{ status: string; indexed_chunks: number }>("/api/search/rebuild-index", {
      method: "POST",
    }),
};
