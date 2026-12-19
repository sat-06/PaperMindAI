import { useEffect, useState } from "react";
import { Compass, FileDown, Lightbulb, ShieldCheck, Sparkles, Trash2 } from "lucide-react";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { EmptyState } from "../components/ui/EmptyState";
import { Input } from "../components/ui/Input";
import { Skeleton } from "../components/ui/Skeleton";
import { DEMO_PAPERS, DEMO_RESEARCH_GAPS } from "../data/demoData";
import { useAuth, useToast } from "../hooks/useAuth";
import { analysisApi } from "../services/analysis";
import { ensureVisitorSession } from "../services/auth";
import { papersApi } from "../services/papers";
import { reportsApi } from "../services/reports";
import type { Paper, ResearchGapAnalysis } from "../types";

export function ResearchGapsPage() {
  const { showToast } = useToast();
  const { appMode, backendAvailability } = useAuth();
  const [papers, setPapers] = useState<Paper[]>([]);
  const [analyses, setAnalyses] = useState<ResearchGapAnalysis[]>([]);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [title, setTitle] = useState("");
  const [active, setActive] = useState<ResearchGapAnalysis | null>(null);
  const [loading, setLoading] = useState(false);
  const [generating, setGenerating] = useState(false);

  const isDemoMode = appMode === "demo";

  useEffect(() => {
    if (isDemoMode) {
      setPapers(DEMO_PAPERS);
      setAnalyses(DEMO_RESEARCH_GAPS);
      setActive(DEMO_RESEARCH_GAPS[0]);
      setSelectedIds(DEMO_RESEARCH_GAPS[0].paper_ids);
      setLoading(false);
      return;
    }
    if (backendAvailability !== "online") {
      setLoading(false);
      return;
    }
    setLoading(true);
    ensureVisitorSession()
      .then(() => Promise.all([papersApi.list({ status: "completed" }), analysisApi.listResearchGaps()]))
      .then(([pList, gList]) => {
        setPapers(pList);
        setAnalyses(gList);
        setActive(gList[0] || null);
        setSelectedIds([]);
      })
      .catch((err) =>
        showToast(err instanceof Error ? err.message : "Failed to load gap analyses.", "error")
      )
      .finally(() => setLoading(false));
  }, [isDemoMode, backendAvailability, showToast]);

  function togglePaper(pid: string) {
    setSelectedIds((prev) =>
      prev.includes(pid) ? prev.filter((x) => x !== pid) : prev.length < 8 ? [...prev, pid] : prev
    );
  }

  async function handleGenerate() {
    if (isDemoMode) {
      showToast("Demo Mode shows a sample gap analysis. Upload PDFs in Live Mode to run new analyses.", "info");
      return;
    }
    if (backendAvailability !== "online") {
      showToast("Research gap analysis is temporarily unavailable while the backend is offline.", "error");
      return;
    }
    if (selectedIds.length < 1) {
      showToast("Select at least 1 completed paper.", "error");
      return;
    }
    setGenerating(true);
    try {
      await ensureVisitorSession();
      const created = await analysisApi.generateResearchGaps({
        title: title.trim() || undefined,
        paper_ids: selectedIds,
      });
      setAnalyses((prev) => [created, ...prev]);
      setActive(created);
      setTitle("");
      showToast("Research gap analysis completed.", "success");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Analysis failed.", "error");
    } finally {
      setGenerating(false);
    }
  }

  async function handleExport(format: "pdf" | "docx") {
    if (!active) return;
    if (isDemoMode || active.id.startsWith("demo-")) {
      showToast("Switch to Live AI Mode to generate & export downloadable PDF/DOCX reports.", "info");
      return;
    }
    if (backendAvailability !== "online") {
      showToast("Report export is temporarily unavailable while the backend is offline.", "error");
      return;
    }
    try {
      const rep = await reportsApi.generate({
        report_type: "research_gaps",
        source_id: active.id,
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
    }
  }

  async function handleDelete(id: string) {
    if (isDemoMode || id.startsWith("demo-")) return;
    try {
      await analysisApi.deleteResearchGap(id);
      const next = analyses.filter((a) => a.id !== id);
      setAnalyses(next);
      if (active?.id === id) setActive(next[0] || null);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Delete failed.", "error");
    }
  }

  if (loading) return <Skeleton className="h-96 w-full" />;

  return (
    <div className="space-y-6">
      <div>
        <div className="flex flex-wrap items-center gap-2.5">
          <h1 className="font-serif text-2xl sm:text-3xl font-semibold text-ink">
            Research Gap Analysis
          </h1>
          <Badge tone={isDemoMode ? "brand" : "success"}>
            {isDemoMode ? "Sample / Demo Data" : "Live Visitor History"}
          </Badge>
        </div>
        <p className="text-sm text-ink-secondary mt-1">
          Identify common themes, limitations, conflicting findings, and unexplored directions—with strict separation between source claims and AI suggestions.
        </p>
      </div>

      <Card className="space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-12 gap-4 items-end">
          <div className="md:col-span-8">
            <Input
              label="Analysis Title (optional)"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., Gaps in Low-Resource Indic Document OCR"
            />
          </div>
          <div className="md:col-span-4">
            <Button
              onClick={handleGenerate}
              loading={generating}
              disabled={selectedIds.length === 0}
              className="w-full"
              icon={<Sparkles className="w-4 h-4" />}
            >
              Analyze {selectedIds.length} Paper(s)
            </Button>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2 max-h-44 overflow-y-auto pr-1">
          {papers.map((p) => {
            const checked = selectedIds.includes(p.id);
            return (
              <label
                key={p.id}
                className={`flex items-start gap-2.5 p-2.5 rounded-lg border text-xs cursor-pointer ${
                  checked
                    ? "bg-brand-50 border-brand-300 text-brand-900"
                    : "bg-white border-zinc-200 hover:bg-zinc-50"
                }`}
              >
                <input
                  type="checkbox"
                  checked={checked}
                  onChange={() => togglePaper(p.id)}
                  className="mt-0.5 rounded border-zinc-300 text-brand-700"
                />
                <span className="line-clamp-2 font-medium">{p.title}</span>
              </label>
            );
          })}
        </div>
      </Card>

      {analyses.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {analyses.map((a) => (
            <div
              key={a.id}
              className={`inline-flex items-center gap-2 px-3 py-1.5 rounded-lg border text-xs ${
                active?.id === a.id
                  ? "bg-brand-50 border-brand-300 text-brand-900 font-semibold"
                  : "bg-white border-zinc-200 text-ink-secondary"
              }`}
            >
              <button onClick={() => setActive(a)}>{a.title}</button>
              <button
                onClick={() => handleDelete(a.id)}
                className="text-zinc-400 hover:text-red-600"
                aria-label="Delete gap analysis"
              >
                <Trash2 className="w-3 h-3" />
              </button>
            </div>
          ))}
        </div>
      )}

      {!active ? (
        <EmptyState
          icon={<Compass className="w-5 h-5" />}
          title="No gap analysis selected"
          description="Select one or more processed papers above to surface evidence-backed limitations and novel research directions."
        />
      ) : (
        <div className="space-y-6">
          <Card>
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-zinc-100">
              <div>
                <Badge tone="brand">{active.paper_ids.length} Papers Analyzed</Badge>
                <h2 className="font-serif text-xl font-semibold text-ink mt-1.5">
                  {active.title}
                </h2>
              </div>
              <div className="flex gap-2">
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => handleExport("pdf")}
                  icon={<FileDown className="w-3.5 h-3.5" />}
                >
                  PDF
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => handleExport("docx")}
                  icon={<FileDown className="w-3.5 h-3.5" />}
                >
                  DOCX
                </Button>
              </div>
            </div>

            {active.overview && (
              <p className="text-sm text-ink-secondary leading-relaxed mt-4 whitespace-pre-wrap">
                {active.overview}
              </p>
            )}

            <div className="mt-5">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-ink-muted mb-2">
                Common Themes
              </h3>
              <div className="flex flex-wrap gap-2">
                {active.common_themes.map((t, idx) => (
                  <Badge key={idx} tone="neutral">
                    {t}
                  </Badge>
                ))}
              </div>
            </div>
          </Card>

          {/* Explicit Epistemic Separation */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card className="border-brand-200 bg-brand-50/20">
              <div className="flex items-center gap-2 mb-3">
                <ShieldCheck className="w-4 h-4 text-brand-700" />
                <h3 className="text-sm font-semibold text-brand-900">
                  Source-Supported Claims (Paper Evidence)
                </h3>
              </div>
              <div className="space-y-3">
                {active.source_supported_claims.map((item, idx) => (
                  <div
                    key={idx}
                    className="p-3 rounded-xl bg-white border border-brand-200/70 text-xs space-y-1"
                  >
                    <p className="text-ink leading-relaxed">{item.claim}</p>
                    <p className="font-mono text-[11px] text-brand-700">
                      {item.paper_title} • {item.page_reference}
                    </p>
                  </div>
                ))}
                {active.existing_limitations.map((lim, idx) => (
                  <div
                    key={`lim-${idx}`}
                    className="p-3 rounded-xl bg-white border border-zinc-200 text-xs space-y-1"
                  >
                    <Badge tone="warning">Limitation</Badge>
                    <p className="text-ink leading-relaxed mt-1">{lim.limitation}</p>
                    <p className="font-mono text-[11px] text-ink-muted">
                      {lim.paper_title} • {lim.page_reference}
                    </p>
                  </div>
                ))}
              </div>
            </Card>

            <Card className="border-amber-200 bg-amberwarm-50/25">
              <div className="flex items-center gap-2 mb-3">
                <Lightbulb className="w-4 h-4 text-amberwarm-700" />
                <h3 className="text-sm font-semibold text-amberwarm-700">
                  AI Suggestions & Unexplored Directions
                </h3>
              </div>
              <div className="space-y-3">
                {active.ai_suggestions.map((sug, idx) => (
                  <div
                    key={idx}
                    className="p-3 rounded-xl bg-white border border-amber-200/70 text-xs space-y-1"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <Badge tone="warning">AI Hypothesis</Badge>
                      {sug.confidence && (
                        <span className="font-mono text-[11px] text-ink-muted">
                          Confidence: {sug.confidence}
                        </span>
                      )}
                    </div>
                    <p className="font-semibold text-ink mt-1">{sug.suggestion}</p>
                    <p className="text-ink-secondary leading-relaxed">{sug.rationale}</p>
                  </div>
                ))}
                {active.research_opportunities.map((opp, idx) => (
                  <div
                    key={`opp-${idx}`}
                    className="p-3 rounded-xl bg-white border border-zinc-200 text-xs space-y-1"
                  >
                    <p className="font-semibold text-ink">{opp.title}</p>
                    <p className="text-ink-secondary">{opp.rationale}</p>
                    <p className="text-brand-800 font-medium">
                      Approach: {opp.proposed_approach}
                    </p>
                  </div>
                ))}
              </div>
            </Card>
          </div>

          {active.conflicting_findings.length > 0 && (
            <Card>
              <h3 className="text-sm font-semibold text-ink mb-3">Conflicting Findings</h3>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {active.conflicting_findings.map((cf, idx) => (
                  <div key={idx} className="p-3.5 rounded-xl bg-canvas border border-zinc-200 text-xs space-y-1">
                    <p className="font-semibold text-ink">{cf.topic}</p>
                    <p className="text-ink-secondary leading-relaxed">{cf.summary}</p>
                  </div>
                ))}
              </div>
            </Card>
          )}
        </div>
      )}
    </div>
  );
}
