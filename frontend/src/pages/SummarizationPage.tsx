import { useEffect, useState } from "react";
import { FileDown, FileText, Sparkles, Trash2 } from "lucide-react";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, CardHeader } from "../components/ui/Card";
import { EmptyState } from "../components/ui/EmptyState";
import { Skeleton } from "../components/ui/Skeleton";
import { DEMO_PAPERS, DEMO_SUMMARIES } from "../data/demoData";
import { useAuth, useToast } from "../hooks/useAuth";
import { analysisApi } from "../services/analysis";
import { ensureVisitorSession } from "../services/auth";
import { papersApi } from "../services/papers";
import { reportsApi } from "../services/reports";
import type { Paper, Summary } from "../types";
import { formatDate } from "../utils/format";

export function SummarizationPage() {
  const { showToast } = useToast();
  const { appMode, backendAvailability } = useAuth();
  const [papers, setPapers] = useState<Paper[]>([]);
  const [summaries, setSummaries] = useState<Summary[]>([]);
  const [selectedPaperId, setSelectedPaperId] = useState("");
  const [detailLevel, setDetailLevel] = useState<"concise" | "detailed">("detailed");
  const [activeSummary, setActiveSummary] = useState<Summary | null>(null);
  const [loading, setLoading] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [exporting, setExporting] = useState(false);

  const isDemoMode = appMode === "demo";

  useEffect(() => {
    if (isDemoMode) {
      setPapers(DEMO_PAPERS);
      setSummaries(DEMO_SUMMARIES);
      setSelectedPaperId(DEMO_PAPERS[0].id);
      setActiveSummary(DEMO_SUMMARIES[0]);
      setLoading(false);
      return;
    }
    if (backendAvailability !== "online") {
      setLoading(false);
      return;
    }
    setLoading(true);
    ensureVisitorSession()
      .then(() => Promise.all([papersApi.list({ status: "completed" }), analysisApi.listSummaries()]))
      .then(([pList, sList]) => {
        setPapers(pList);
        setSummaries(sList);
        setSelectedPaperId(pList[0]?.id || "");
        setActiveSummary(sList[0] || null);
      })
      .catch((err) =>
        showToast(err instanceof Error ? err.message : "Failed to load summaries.", "error")
      )
      .finally(() => setLoading(false));
  }, [isDemoMode, backendAvailability, showToast]);

  async function handleGenerate() {
    if (isDemoMode) {
      showToast("Demo Mode shows sample summaries. Upload a PDF in Live Mode to generate new summaries.", "info");
      return;
    }
    if (backendAvailability !== "online") {
      showToast("AI summarization is temporarily unavailable while the backend is offline.", "error");
      return;
    }
    if (!selectedPaperId) {
      showToast("Select a completed paper first.", "error");
      return;
    }
    setGenerating(true);
    try {
      await ensureVisitorSession();
      const created = await analysisApi.generateSummary({
        paper_id: selectedPaperId,
        detail_level: detailLevel,
      });
      setSummaries((prev) => [created, ...prev]);
      setActiveSummary(created);
      showToast("Structured research summary generated.", "success");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Summary generation failed.", "error");
    } finally {
      setGenerating(false);
    }
  }

  async function handleExport(format: "pdf" | "docx") {
    if (!activeSummary) return;
    if (isDemoMode || activeSummary.id.startsWith("demo-")) {
      showToast("Switch to Live AI Mode to generate & export downloadable PDF/DOCX reports.", "info");
      return;
    }
    if (backendAvailability !== "online") {
      showToast("Report export is temporarily unavailable while the backend is offline.", "error");
      return;
    }
    setExporting(true);
    try {
      const rep = await reportsApi.generate({
        report_type: "summary",
        source_id: activeSummary.id,
        file_format: format,
      });
      const blob = await reportsApi.downloadBlob(rep.id);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${rep.title.replace(/[^a-zA-Z0-9_-]/g, "_")}.${format}`;
      a.click();
      URL.revokeObjectURL(url);
      showToast(`Exported ${format.toUpperCase()} report.`, "success");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Export failed.", "error");
    } finally {
      setExporting(false);
    }
  }

  async function handleDelete(id: string) {
    if (isDemoMode || id.startsWith("demo-")) return;
    try {
      await analysisApi.deleteSummary(id);
      const next = summaries.filter((s) => s.id !== id);
      setSummaries(next);
      if (activeSummary?.id === id) setActiveSummary(next[0] || null);
      showToast("Summary removed.", "info");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Delete failed.", "error");
    }
  }

  if (loading) {
    return <Skeleton className="h-96 w-full" />;
  }

  return (
    <div className="space-y-6">
      <div>
        <div className="flex flex-wrap items-center gap-2.5">
          <h1 className="font-serif text-2xl sm:text-3xl font-semibold text-ink">
            Structured Summarization
          </h1>
          <Badge tone={isDemoMode ? "brand" : "success"}>
            {isDemoMode ? "Sample / Demo Data" : "Live Visitor History"}
          </Badge>
        </div>
        <p className="text-sm text-ink-secondary mt-1">
          Generate concise & deep academic briefs organized into objectives, methodology, findings, limitations, and conclusions.
        </p>
      </div>

      {/* Generator Bar */}
      <Card>
        <div className="grid grid-cols-1 md:grid-cols-12 gap-3 items-end">
          <div className="md:col-span-6">
            <label className="block text-xs font-medium text-ink-secondary mb-1.5">
              Select Research Paper
            </label>
            <select
              value={selectedPaperId}
              onChange={(e) => setSelectedPaperId(e.target.value)}
              className="w-full h-10 px-3 text-sm bg-white border border-zinc-200 rounded-lg"
            >
              {papers.length === 0 && <option value="">No completed papers</option>}
              {papers.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.title}
                </option>
              ))}
            </select>
          </div>
          <div className="md:col-span-3">
            <label className="block text-xs font-medium text-ink-secondary mb-1.5">
              Detail Level
            </label>
            <select
              value={detailLevel}
              onChange={(e) => setDetailLevel(e.target.value as "concise" | "detailed")}
              className="w-full h-10 px-3 text-sm bg-white border border-zinc-200 rounded-lg"
            >
              <option value="detailed">Detailed Academic Analysis</option>
              <option value="concise">Concise Executive Brief</option>
            </select>
          </div>
          <div className="md:col-span-3">
            <Button
              onClick={handleGenerate}
              loading={generating}
              disabled={!selectedPaperId}
              className="w-full"
              icon={<Sparkles className="w-4 h-4" />}
            >
              Generate Summary
            </Button>
          </div>
        </div>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Saved Summaries List */}
        <Card className="lg:col-span-4">
          <CardHeader title="Saved Summaries" subtitle={`${summaries.length} generated`} />
          {summaries.length === 0 ? (
            <p className="text-xs text-ink-muted">No summaries generated yet.</p>
          ) : (
            <div className="space-y-2 max-h-[540px] overflow-y-auto pr-1">
              {summaries.map((s) => (
                <div
                  key={s.id}
                  className={`p-3 rounded-xl border transition-colors cursor-pointer ${
                    activeSummary?.id === s.id
                      ? "bg-brand-50 border-brand-200"
                      : "bg-white border-zinc-200/80 hover:bg-zinc-50"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <button
                      onClick={() => setActiveSummary(s)}
                      className="text-left flex-1 min-w-0"
                    >
                      <p className="text-xs font-semibold text-ink line-clamp-2">
                        {s.paper_title || "Untitled Paper"}
                      </p>
                      <div className="flex items-center gap-2 mt-1.5">
                        <Badge tone="brand">{s.detail_level}</Badge>
                        <span className="text-[11px] text-ink-muted">
                          {formatDate(s.created_at)}
                        </span>
                      </div>
                    </button>
                    <button
                      onClick={() => handleDelete(s.id)}
                      className="text-zinc-400 hover:text-red-600 p-1"
                      aria-label="Delete summary"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>

        {/* Active Summary View */}
        <div className="lg:col-span-8">
          {!activeSummary ? (
            <EmptyState
              icon={<FileText className="w-5 h-5" />}
              title="No summary selected"
              description="Choose a paper above and click Generate Summary to inspect objectives, methodology, findings, and limitations."
            />
          ) : (
            <Card className="space-y-6">
              <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4 pb-4 border-b border-zinc-100">
                <div>
                  <Badge tone="brand">{activeSummary.detail_level}</Badge>
                  <h2 className="font-serif text-xl font-semibold text-ink mt-2">
                    {activeSummary.paper_title}
                  </h2>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <Button
                    size="sm"
                    variant="outline"
                    loading={exporting}
                    onClick={() => handleExport("pdf")}
                    icon={<FileDown className="w-3.5 h-3.5" />}
                  >
                    Export PDF
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    loading={exporting}
                    onClick={() => handleExport("docx")}
                    icon={<FileDown className="w-3.5 h-3.5" />}
                  >
                    Export DOCX
                  </Button>
                </div>
              </div>

              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wider text-brand-700 mb-2">
                  Concise Summary
                </h3>
                <p className="text-sm text-ink leading-relaxed bg-canvas p-4 rounded-xl border border-zinc-200/70">
                  {activeSummary.concise_summary}
                </p>
              </div>

              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wider text-brand-700 mb-2">
                  Detailed Summary
                </h3>
                <p className="text-sm text-ink-secondary leading-relaxed whitespace-pre-wrap">
                  {activeSummary.detailed_summary}
                </p>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
                <div className="p-4 rounded-xl bg-zinc-50 border border-zinc-200/70">
                  <h4 className="text-xs font-semibold uppercase tracking-wider text-ink-muted mb-2">
                    Research Objectives
                  </h4>
                  <ul className="list-disc pl-4 space-y-1.5 text-sm text-ink-secondary">
                    {activeSummary.objectives.map((obj, idx) => (
                      <li key={idx}>{obj}</li>
                    ))}
                  </ul>
                </div>

                <div className="p-4 rounded-xl bg-zinc-50 border border-zinc-200/70">
                  <h4 className="text-xs font-semibold uppercase tracking-wider text-ink-muted mb-2">
                    Key Findings
                  </h4>
                  <ul className="list-disc pl-4 space-y-1.5 text-sm text-ink-secondary">
                    {activeSummary.findings.map((f, idx) => (
                      <li key={idx}>{f}</li>
                    ))}
                  </ul>
                </div>
              </div>

              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wider text-brand-700 mb-2">
                  Methodology
                </h3>
                <p className="text-sm text-ink-secondary leading-relaxed">
                  {activeSummary.methodology}
                </p>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
                <div className="p-4 rounded-xl bg-amberwarm-50/50 border border-amber-200/70">
                  <h4 className="text-xs font-semibold uppercase tracking-wider text-amberwarm-700 mb-2">
                    Limitations
                  </h4>
                  <ul className="list-disc pl-4 space-y-1.5 text-sm text-ink-secondary">
                    {activeSummary.limitations.map((lim, idx) => (
                      <li key={idx}>{lim}</li>
                    ))}
                  </ul>
                </div>

                <div className="p-4 rounded-xl bg-brand-50/40 border border-brand-200/70">
                  <h4 className="text-xs font-semibold uppercase tracking-wider text-brand-800 mb-2">
                    Conclusions
                  </h4>
                  <p className="text-sm text-ink-secondary leading-relaxed">
                    {activeSummary.conclusions}
                  </p>
                </div>
              </div>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}
