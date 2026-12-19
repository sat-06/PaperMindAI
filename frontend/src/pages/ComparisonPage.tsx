import { useEffect, useState } from "react";
import { FileDown, GitCompare, Sparkles, Trash2 } from "lucide-react";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, CardHeader } from "../components/ui/Card";
import { EmptyState } from "../components/ui/EmptyState";
import { Input } from "../components/ui/Input";
import { Skeleton } from "../components/ui/Skeleton";
import { DEMO_COMPARISONS, DEMO_PAPERS } from "../data/demoData";
import { useAuth, useToast } from "../hooks/useAuth";
import { analysisApi } from "../services/analysis";
import { ensureVisitorSession } from "../services/auth";
import { papersApi } from "../services/papers";
import { reportsApi } from "../services/reports";
import type { Comparison, Paper } from "../types";
import { formatDate } from "../utils/format";

export function ComparisonPage() {
  const { showToast } = useToast();
  const { appMode, backendAvailability } = useAuth();
  const [papers, setPapers] = useState<Paper[]>([]);
  const [comparisons, setComparisons] = useState<Comparison[]>([]);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [title, setTitle] = useState("");
  const [activeComp, setActiveComp] = useState<Comparison | null>(null);
  const [loading, setLoading] = useState(false);
  const [generating, setGenerating] = useState(false);

  const isDemoMode = appMode === "demo";

  useEffect(() => {
    if (isDemoMode) {
      setPapers(DEMO_PAPERS);
      setComparisons(DEMO_COMPARISONS);
      setActiveComp(DEMO_COMPARISONS[0]);
      setSelectedIds(DEMO_COMPARISONS[0].paper_ids);
      setLoading(false);
      return;
    }
    if (backendAvailability !== "online") {
      setLoading(false);
      return;
    }
    setLoading(true);
    ensureVisitorSession()
      .then(() => Promise.all([papersApi.list({ status: "completed" }), analysisApi.listComparisons()]))
      .then(([pList, cList]) => {
        setPapers(pList);
        setComparisons(cList);
        setActiveComp(cList[0] || null);
        setSelectedIds([]);
      })
      .catch((err) =>
        showToast(err instanceof Error ? err.message : "Failed to load comparisons.", "error")
      )
      .finally(() => setLoading(false));
  }, [isDemoMode, backendAvailability, showToast]);

  function togglePaper(pid: string) {
    setSelectedIds((prev) =>
      prev.includes(pid) ? prev.filter((x) => x !== pid) : prev.length < 6 ? [...prev, pid] : prev
    );
  }

  async function handleGenerate() {
    if (isDemoMode) {
      showToast("Demo Mode displays a sample comparison. Upload 2+ PDFs in Live Mode to generate new comparisons.", "info");
      return;
    }
    if (backendAvailability !== "online") {
      showToast("Paper comparison is temporarily unavailable while the backend is offline.", "error");
      return;
    }
    if (selectedIds.length < 2) {
      showToast("Select at least 2 completed papers to compare.", "error");
      return;
    }
    setGenerating(true);
    try {
      await ensureVisitorSession();
      const comp = await analysisApi.generateComparison({
        title: title.trim() || undefined,
        paper_ids: selectedIds,
      });
      setComparisons((prev) => [comp, ...prev]);
      setActiveComp(comp);
      setTitle("");
      showToast("Comparison matrix generated.", "success");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Comparison failed.", "error");
    } finally {
      setGenerating(false);
    }
  }

  async function handleExport(format: "pdf" | "docx") {
    if (!activeComp) return;
    if (isDemoMode || activeComp.id.startsWith("demo-")) {
      showToast("Switch to Live AI Mode to generate & export downloadable PDF/DOCX reports.", "info");
      return;
    }
    if (backendAvailability !== "online") {
      showToast("Report export is temporarily unavailable while the backend is offline.", "error");
      return;
    }
    try {
      const rep = await reportsApi.generate({
        report_type: "comparison",
        source_id: activeComp.id,
        file_format: format,
      });
      const blob = await reportsApi.downloadBlob(rep.id);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${rep.title.replace(/[^a-zA-Z0-9_-]/g, "_")}.${format}`;
      a.click();
      URL.revokeObjectURL(url);
      showToast(`Exported ${format.toUpperCase()} comparison report.`, "success");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Export failed.", "error");
    }
  }

  async function handleDelete(id: string) {
    if (isDemoMode || id.startsWith("demo-")) return;
    try {
      await analysisApi.deleteComparison(id);
      const next = comparisons.filter((c) => c.id !== id);
      setComparisons(next);
      if (activeComp?.id === id) setActiveComp(next[0] || null);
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
            Paper Comparison
          </h1>
          <Badge tone={isDemoMode ? "brand" : "success"}>
            {isDemoMode ? "Sample / Demo Data" : "Live Visitor History"}
          </Badge>
        </div>
        <p className="text-sm text-ink-secondary mt-1">
          Build structured cross-paper matrices comparing objectives, methodologies, datasets, models, results, limitations, and contributions.
        </p>
      </div>

      <Card className="space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-12 gap-4 items-end">
          <div className="md:col-span-8">
            <Input
              label="Comparison Title (optional)"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., Indic NMT Architectures Benchmark Comparison"
            />
          </div>
          <div className="md:col-span-4">
            <Button
              onClick={handleGenerate}
              loading={generating}
              disabled={selectedIds.length < 2}
              className="w-full"
              icon={<Sparkles className="w-4 h-4" />}
            >
              Compare {selectedIds.length} Selected Papers
            </Button>
          </div>
        </div>

        <div>
          <p className="text-xs font-medium text-ink-secondary mb-2">
            Select 2–6 completed papers:
          </p>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2 max-h-48 overflow-y-auto pr-1">
            {papers.map((p) => {
              const checked = selectedIds.includes(p.id);
              return (
                <label
                  key={p.id}
                  className={`flex items-start gap-2.5 p-2.5 rounded-lg border text-xs cursor-pointer transition-colors ${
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
        </div>
      </Card>

      {comparisons.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {comparisons.map((c) => (
            <div
              key={c.id}
              className={`inline-flex items-center gap-2 px-3 py-1.5 rounded-lg border text-xs ${
                activeComp?.id === c.id
                  ? "bg-brand-50 border-brand-300 text-brand-900 font-semibold"
                  : "bg-white border-zinc-200 text-ink-secondary"
              }`}
            >
              <button onClick={() => setActiveComp(c)}>{c.title}</button>
              <button
                onClick={() => handleDelete(c.id)}
                className="text-zinc-400 hover:text-red-600"
                aria-label="Delete comparison"
              >
                <Trash2 className="w-3 h-3" />
              </button>
            </div>
          ))}
        </div>
      )}

      {!activeComp ? (
        <EmptyState
          icon={<GitCompare className="w-5 h-5" />}
          title="No comparison generated yet"
          description="Select at least two completed papers above to create a structured comparison matrix."
        />
      ) : (
        <Card className="space-y-6">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-zinc-100">
            <div>
              <Badge tone="brand">{activeComp.paper_ids.length} Papers Compared</Badge>
              <h2 className="font-serif text-xl font-semibold text-ink mt-1.5">
                {activeComp.title}
              </h2>
              <p className="text-xs text-ink-muted mt-0.5">
                Created {formatDate(activeComp.created_at)}
              </p>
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

          <div>
            <CardHeader title="Cross-Paper Synthesis" />
            <p className="text-sm text-ink-secondary leading-relaxed whitespace-pre-wrap bg-canvas p-4 rounded-xl border border-zinc-200/70">
              {activeComp.synthesis}
            </p>
          </div>

          <div className="overflow-x-auto border border-zinc-200 rounded-xl">
            <table className="min-w-[900px] w-full text-left border-collapse text-xs">
              <thead>
                <tr className="bg-brand-50/70 text-brand-900 border-b border-zinc-200">
                  <th className="p-3 font-semibold">Paper</th>
                  <th className="p-3 font-semibold">Objectives</th>
                  <th className="p-3 font-semibold">Methodologies</th>
                  <th className="p-3 font-semibold">Datasets</th>
                  <th className="p-3 font-semibold">Models</th>
                  <th className="p-3 font-semibold">Results</th>
                  <th className="p-3 font-semibold">Limitations</th>
                  <th className="p-3 font-semibold">Contributions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-200 bg-white">
                {activeComp.comparison_matrix.map((row) => (
                  <tr key={row.paper_id} className="align-top hover:bg-zinc-50/60">
                    <td className="p-3 font-semibold text-ink w-44">{row.paper_title}</td>
                    <td className="p-3 text-ink-secondary">{row.objectives}</td>
                    <td className="p-3 text-ink-secondary">{row.methodologies}</td>
                    <td className="p-3 text-ink-secondary">{row.datasets}</td>
                    <td className="p-3 text-ink-secondary">{row.models}</td>
                    <td className="p-3 text-ink-secondary">{row.results}</td>
                    <td className="p-3 text-ink-secondary">{row.limitations}</td>
                    <td className="p-3 text-ink-secondary">{row.contributions}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}
