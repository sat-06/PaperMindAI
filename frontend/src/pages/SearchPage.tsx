import React, { useEffect, useState } from "react";
import { FileSearch, RefreshCw, Search } from "lucide-react";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { EmptyState } from "../components/ui/EmptyState";
import { DEMO_PAPERS, searchDemoChunks } from "../data/demoData";
import { useAuth, useToast } from "../hooks/useAuth";
import { analysisApi } from "../services/analysis";
import { ensureVisitorSession } from "../services/auth";
import { papersApi } from "../services/papers";
import type { Paper, SearchHit } from "../types";

export function SearchPage() {
  const { showToast } = useToast();
  const { appMode, backendAvailability } = useAuth();
  const [papers, setPapers] = useState<Paper[]>([]);
  const [selectedPaperIds, setSelectedPaperIds] = useState<string[]>([]);
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<SearchHit[]>([]);
  const [searched, setSearched] = useState(false);
  const [searching, setSearching] = useState(false);
  const [rebuilding, setRebuilding] = useState(false);

  const isDemoMode = appMode === "demo";

  useEffect(() => {
    if (isDemoMode) {
      setPapers(DEMO_PAPERS);
      setHits(searchDemoChunks("tokenization OCR Indic"));
      setSearched(true);
      return;
    }
    if (backendAvailability !== "online") return;
    ensureVisitorSession()
      .then(() => papersApi.list({ status: "completed" }))
      .then((list) => {
        setPapers(list);
        setHits([]);
        setSearched(false);
      })
      .catch((err) =>
        showToast(err instanceof Error ? err.message : "Failed to load papers.", "error")
      );
  }, [isDemoMode, backendAvailability, showToast]);

  async function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    if (!query.trim()) return;
    if (isDemoMode) {
      setHits(searchDemoChunks(query.trim(), selectedPaperIds));
      setSearched(true);
      return;
    }
    if (backendAvailability !== "online") {
      showToast("Semantic ONNX search is temporarily unavailable while the backend is offline.", "error");
      return;
    }
    setSearching(true);
    try {
      await ensureVisitorSession();
      const res = await analysisApi.semanticSearch({
        query: query.trim(),
        paper_ids: selectedPaperIds.length > 0 ? selectedPaperIds : undefined,
        top_k: 12,
        min_score: 0.05,
      });
      setHits(res.hits);
      setSearched(true);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Semantic search failed.", "error");
    } finally {
      setSearching(false);
    }
  }

  async function handleRebuild() {
    if (isDemoMode) {
      showToast("FAISS index rebuild is available in Live AI Mode.", "info");
      return;
    }
    if (backendAvailability !== "online") {
      showToast("Backend is temporarily unavailable.", "error");
      return;
    }
    setRebuilding(true);
    try {
      await ensureVisitorSession();
      const res = await analysisApi.rebuildIndex();
      showToast(`Rebuilt FAISS index (${res.indexed_chunks} vectors).`, "success");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Rebuild failed.", "error");
    } finally {
      setRebuilding(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="font-serif text-2xl sm:text-3xl font-semibold text-ink">
              Semantic Search
            </h1>
            <Badge tone={isDemoMode ? "brand" : "success"}>
              {isDemoMode ? "Sample Corpus Search" : "Live ONNX + FAISS"}
            </Badge>
          </div>
          <p className="text-sm text-ink-secondary mt-1">
            Query across your paper chunks in natural language using 384-d quantized ONNX embeddings and FAISS CPU.
          </p>
        </div>
        <Button
          variant="outline"
          size="sm"
          onClick={handleRebuild}
          loading={rebuilding}
          icon={<RefreshCw className="w-3.5 h-3.5" />}
        >
          Rebuild FAISS Index
        </Button>
      </div>

      <Card className="space-y-4">
        <form onSubmit={handleSearch} className="flex flex-col sm:flex-row gap-2">
          <div className="flex-1 relative">
            <Search className="w-4 h-4 text-zinc-400 absolute left-3.5 top-3" />
            <input
              type="text"
              placeholder="e.g., subword tokenization strategies for agglutinative Dravidian languages..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              className="w-full h-10 pl-10 pr-3 text-sm bg-white border border-zinc-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-brand-600/20 focus:border-brand-600"
            />
          </div>
          <Button type="submit" loading={searching} disabled={!query.trim()}>
            Search Passages
          </Button>
        </form>

        {papers.length > 0 && (
          <div className="flex flex-wrap items-center gap-2 pt-1">
            <span className="text-xs font-medium text-ink-muted">Filter by paper:</span>
            {papers.map((p) => {
              const active = selectedPaperIds.includes(p.id);
              return (
                <button
                  key={p.id}
                  type="button"
                  onClick={() =>
                    setSelectedPaperIds((prev) =>
                      prev.includes(p.id) ? prev.filter((x) => x !== p.id) : [...prev, p.id]
                    )
                  }
                  className={`text-xs px-2.5 py-1 rounded-full border transition-colors max-w-[220px] truncate ${
                    active
                      ? "bg-brand-700 text-white border-brand-700"
                      : "bg-white border-zinc-200 text-ink-secondary hover:bg-zinc-50"
                  }`}
                >
                  {p.title}
                </button>
              );
            })}
          </div>
        )}
      </Card>

      {!searched ? (
        <EmptyState
          icon={<FileSearch className="w-5 h-5" />}
          title="Enter a research concept or question"
          description="Semantic search ranks passages by cosine similarity and returns exact paper titles and page references."
        />
      ) : hits.length === 0 ? (
        <EmptyState
          icon={<FileSearch className="w-5 h-5" />}
          title="No matching passages found"
          description="Try broadening your query or clearing paper filters."
        />
      ) : (
        <div className="space-y-3">
          <p className="text-xs font-medium text-ink-muted">
            Showing {hits.length} ranked passage(s)
          </p>
          {hits.map((hit) => (
            <Card key={hit.chunk_id} className="space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-semibold text-ink">{hit.paper_title}</h3>
                <div className="flex items-center gap-2">
                  <Badge tone="brand">Page {hit.page_number}</Badge>
                  <Badge tone="neutral">
                    Similarity {(hit.score * 100).toFixed(1)}%
                  </Badge>
                </div>
              </div>
              <p className="text-sm text-ink-secondary leading-relaxed">{hit.content}</p>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
