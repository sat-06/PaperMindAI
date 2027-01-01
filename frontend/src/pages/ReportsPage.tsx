import React, { useEffect, useState } from "react";
import { Download, FileDown, FileText, Trash2 } from "lucide-react";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, CardHeader } from "../components/ui/Card";
import { EmptyState } from "../components/ui/EmptyState";
import { Input } from "../components/ui/Input";
import { Skeleton } from "../components/ui/Skeleton";
import { DEMO_COMPARISONS, DEMO_REPORTS, DEMO_RESEARCH_GAPS, DEMO_SUMMARIES } from "../data/demoData";
import { useAuth, useToast } from "../hooks/useAuth";
import { analysisApi } from "../services/analysis";
import { ensureVisitorSession } from "../services/auth";
import { reportsApi } from "../services/reports";
import type {
  Comparison,
  GeneratedReport,
  ResearchGapAnalysis,
  Summary,
} from "../types";
import { formatBytes, formatDateTime } from "../utils/format";

import { sortReports, type ReportOrder } from "../utils/sortReports";

export function ReportsPage() {
  const { showToast } = useToast();
  const { appMode, backendAvailability } = useAuth();
  const [order, setOrder] = useState<ReportOrder>("newest");
  const [reports, setReports] = useState<GeneratedReport[]>([]);
  const [summaries, setSummaries] = useState<Summary[]>([]);
  const [comparisons, setComparisons] = useState<Comparison[]>([]);
  const [gaps, setGaps] = useState<ResearchGapAnalysis[]>([]);
  const [reportType, setReportType] = useState<"summary" | "comparison" | "research_gaps">("summary");
  const [sourceId, setSourceId] = useState("");
  const [fileFormat, setFileFormat] = useState<"pdf" | "docx">("pdf");
  const [customTitle, setCustomTitle] = useState("");
  const [loading, setLoading] = useState(false);
  const [generating, setGenerating] = useState(false);

  const isDemoMode = appMode === "demo";

  useEffect(() => {
    if (isDemoMode) {
      setReports(DEMO_REPORTS);
      setSummaries(DEMO_SUMMARIES);
      setComparisons(DEMO_COMPARISONS);
      setGaps(DEMO_RESEARCH_GAPS);
      setSourceId(DEMO_SUMMARIES[0].id);
      setLoading(false);
      return;
    }
    if (backendAvailability !== "online") {
      setLoading(false);
      return;
    }
    setLoading(true);
    ensureVisitorSession()
      .then(() =>
        Promise.all([
          reportsApi.list(),
          analysisApi.listSummaries(),
          analysisApi.listComparisons(),
          analysisApi.listResearchGaps(),
        ])
      )
      .then(([rList, sList, cList, gList]) => {
        setReports(rList);
        setSummaries(sList);
        setComparisons(cList);
        setGaps(gList);
        setSourceId(sList[0]?.id || "");
      })
      .catch((err) =>
        showToast(err instanceof Error ? err.message : "Failed to load reports.", "error")
      )
      .finally(() => setLoading(false));
  }, [isDemoMode, backendAvailability, showToast]);

  const sourceOptions =
    reportType === "summary"
      ? summaries.map((s) => ({ id: s.id, label: `${s.paper_title} (${s.detail_level})` }))
      : reportType === "comparison"
      ? comparisons.map((c) => ({ id: c.id, label: c.title }))
      : gaps.map((g) => ({ id: g.id, label: g.title }));

  function handleTypeChange(nextType: "summary" | "comparison" | "research_gaps") {
    setReportType(nextType);
    if (nextType === "summary") setSourceId(summaries[0]?.id || "");
    else if (nextType === "comparison") setSourceId(comparisons[0]?.id || "");
    else setSourceId(gaps[0]?.id || "");
  }

  async function handleGenerate(e: React.FormEvent) {
    e.preventDefault();
    if (isDemoMode) {
      showToast("Switch to Live AI Mode to generate & export real PDF/DOCX reports.", "info");
      return;
    }
    if (backendAvailability !== "online") {
      showToast("Report generation is temporarily unavailable while the backend is offline.", "error");
      return;
    }
    if (!sourceId) {
      showToast("No source analysis available for this report type.", "error");
      return;
    }
    setGenerating(true);
    try {
      await ensureVisitorSession();
      const created = await reportsApi.generate({
        report_type: reportType,
        source_id: sourceId,
        file_format: fileFormat,
        title: customTitle.trim() || undefined,
      });
      setReports((prev) => [created, ...prev]);
      setCustomTitle("");
      showToast("Report generated and persisted.", "success");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Report generation failed.", "error");
    } finally {
      setGenerating(false);
    }
  }

  async function handleDownload(rep: GeneratedReport) {
    if (isDemoMode || rep.id.startsWith("demo-")) {
      showToast("Sample report preview — generate a real PDF/DOCX report in Live AI Mode.", "info");
      return;
    }
    try {
      const blob = await reportsApi.downloadBlob(rep.id);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${(rep.title || "report").replace(/[^a-zA-Z0-9_-]/g, "_")}.${rep.file_format}`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Download failed.", "error");
    }
  }

  async function handleDelete(id: string) {
    if (isDemoMode || id.startsWith("demo-")) return;
    try {
      await reportsApi.delete(id);
      setReports((prev) => prev.filter((r) => r.id !== id));
      showToast("Report deleted.", "info");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Delete failed.", "error");
    }
  }

  if (loading) return <Skeleton className="h-80 w-full" />;

  return (
    <div className="space-y-6">
      <div>
        <div className="flex flex-wrap items-center gap-2.5">
          <h1 className="font-serif text-2xl sm:text-3xl font-semibold text-ink">
            Academic Reports
          </h1>
          <Badge tone={isDemoMode ? "brand" : "success"}>
            {isDemoMode ? "Sample / Demo Data" : "Live Visitor History"}
          </Badge>
        </div>
        <p className="text-sm text-ink-secondary mt-1">
          Export formatted PDF and DOCX reports from your summaries, multi-paper comparisons, and research gap analyses.
        </p>
      </div>

      <Card>
        <form onSubmit={handleGenerate} className="grid grid-cols-1 md:grid-cols-12 gap-4 items-end">
          <div className="md:col-span-3">
            <label className="block text-xs font-medium text-ink-secondary mb-1.5">
              Report Type
            </label>
            <select
              value={reportType}
              onChange={(e) =>
                handleTypeChange(e.target.value as "summary" | "comparison" | "research_gaps")
              }
              className="w-full h-10 px-3 text-sm bg-white border border-zinc-200 rounded-lg"
            >
              <option value="summary">Summary Report</option>
              <option value="comparison">Comparison Report</option>
              <option value="research_gaps">Research Gap Report</option>
            </select>
          </div>

          <div className="md:col-span-4">
            <label className="block text-xs font-medium text-ink-secondary mb-1.5">
              Source Analysis
            </label>
            <select
              value={sourceId}
              onChange={(e) => setSourceId(e.target.value)}
              className="w-full h-10 px-3 text-sm bg-white border border-zinc-200 rounded-lg"
            >
              {sourceOptions.length === 0 && <option value="">None available</option>}
              {sourceOptions.map((opt) => (
                <option key={opt.id} value={opt.id}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-2">
            <label className="block text-xs font-medium text-ink-secondary mb-1.5">
              Format
            </label>
            <select
              value={fileFormat}
              onChange={(e) => setFileFormat(e.target.value as "pdf" | "docx")}
              className="w-full h-10 px-3 text-sm bg-white border border-zinc-200 rounded-lg"
            >
              <option value="pdf">PDF (.pdf)</option>
              <option value="docx">Word (.docx)</option>
            </select>
          </div>

          <div className="md:col-span-3">
            <Button
              type="submit"
              loading={generating}
              disabled={!sourceId}
              className="w-full"
              icon={<FileDown className="w-4 h-4" />}
            >
              Generate Report
            </Button>
          </div>

          <div className="md:col-span-12">
            <Input
              label="Custom Report Title (optional)"
              value={customTitle}
              onChange={(e) => setCustomTitle(e.target.value)}
              placeholder="Leave blank to auto-generate from source title"
            />
          </div>
        </form>
      </Card>

      <Card>
        <CardHeader title="Report History" subtitle={`${reports.length} exported report(s)`} />
        {reports.length > 0 && (
          <label className="flex items-center gap-2 text-sm mb-3">
            Sort reports
            <select
              className="h-10 px-3 text-sm bg-white border border-zinc-200 rounded-lg"
              value={order}
              onChange={(event) => setOrder(event.target.value as ReportOrder)}
            >
              <option value="newest">Newest first</option>
              <option value="oldest">Oldest first</option>
              <option value="title">Title (A–Z)</option>
            </select>
          </label>
        )}
        {reports.length === 0 ? (
          <EmptyState
            icon={<FileText className="w-5 h-5" />}
            title="No reports generated yet"
            description="Select a summary, comparison, or research gap analysis above to export a publication-ready PDF or DOCX."
          />
        ) : (
          <div className="divide-y divide-zinc-100">
            {sortReports(reports, order).map((rep) => (
              <div
                key={rep.id}
                className="py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
              >
                <div className="min-w-0">
                  <p className="text-sm font-semibold text-ink truncate">{rep.title || "Untitled report"}</p>
                  <div className="flex flex-wrap items-center gap-2 mt-1">
                    <Badge tone="brand">{rep.file_format.toUpperCase()}</Badge>
                    <Badge>{rep.report_type.replace("_", " ")}</Badge>
                    <span className="text-xs text-ink-muted">
                      {formatBytes(rep.file_size_bytes)} • {formatDateTime(rep.created_at)}
                    </span>
                  </div>
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => handleDownload(rep)}
                    icon={<Download className="w-3.5 h-3.5" />}
                  >
                    Download
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    className="text-red-600 hover:bg-red-50"
                    onClick={() => handleDelete(rep.id)}
                    icon={<Trash2 className="w-3.5 h-3.5" />}
                  />
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
