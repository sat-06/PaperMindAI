import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Download,
  Eye,
  FileText,
  Loader2,
  RefreshCw,
  ScanText,
  Search,
  Trash2,
  UploadCloud,
} from "lucide-react";
import { Badge, StatusBadge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { ConfirmDialog } from "../components/ui/ConfirmDialog";
import { EmptyState } from "../components/ui/EmptyState";
import { Input } from "../components/ui/Input";
import { Modal } from "../components/ui/Modal";
import { CardSkeleton } from "../components/ui/Skeleton";
import { DEMO_PAPERS, DEMO_PAPER_DETAILS } from "../data/demoData";
import { useAuth, useToast } from "../hooks/useAuth";
import { ensureVisitorSession } from "../services/auth";
import { papersApi } from "../services/papers";
import type { Paper, PaperDetail, ProcessingJob } from "../types";
import { formatBytes, formatDate } from "../utils/format";

const MAX_UPLOAD_BYTES = 15 * 1024 * 1024;
const ACTIVE_PAPER_STATUSES = new Set(["pending", "queued", "processing"]);

export function LibraryPage() {
  const { showToast } = useToast();
  const { appMode, setAppMode, backendAvailability, backendStatus } = useAuth();
  const [livePapers, setLivePapers] = useState<Paper[]>([]);
  const [loading, setLoading] = useState(false);
  const [search, setSearch] = useState("");
  const searchInput = useRef<HTMLInputElement>(null);
  const [statusFilter, setStatusFilter] = useState("all");
  const [sortBy, setSortBy] = useState("created_at");

  // Upload state
  const [uploadOpen, setUploadOpen] = useState(false);
  const [dragActive, setDragActive] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [authors, setAuthors] = useState("");
  const [year, setYear] = useState("");
  const [venue, setVenue] = useState("");
  const [tags, setTags] = useState("");
  const [language, setLanguage] = useState("en-IN");
  const [useOcr, setUseOcr] = useState(true);
  const [uploading, setUploading] = useState(false);

  // Detail & action state
  const [detailPaper, setDetailPaper] = useState<PaperDetail | null>(null);
  const [detailOpen, setDetailOpen] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<Paper | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [reprocessingId, setReprocessingId] = useState<string | null>(null);
  const [jobsByPaperId, setJobsByPaperId] = useState<Record<string, ProcessingJob>>({});
  const detailPaperRef = useRef<PaperDetail | null>(null);
  detailPaperRef.current = detailPaper;

  const isDemoMode = appMode === "demo";

  const fetchLivePapers = useCallback(async () => {
    if (isDemoMode || backendAvailability !== "online") {
      return;
    }
    setLoading(true);
    try {
      await ensureVisitorSession();
      const list = await papersApi.list({
        search: search.trim() || undefined,
        status: statusFilter,
        sort_by: sortBy,
        sort_dir: sortBy === "title" ? "asc" : "desc",
      });
      setLivePapers(list);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to load papers.", "error");
    } finally {
      setLoading(false);
    }
  }, [isDemoMode, backendAvailability, search, statusFilter, sortBy, showToast]);

  useEffect(() => {
    fetchLivePapers();
  }, [fetchLivePapers]);

  const filteredDemoPapers = useMemo(() => {
    const q = search.trim().toLowerCase();
    const filtered = DEMO_PAPERS.filter((p) => {
      if (statusFilter !== "all" && p.status !== statusFilter) return false;
      if (!q) return true;
      return (
        p.title.toLowerCase().includes(q) ||
        (p.authors || "").toLowerCase().includes(q) ||
        (p.abstract || "").toLowerCase().includes(q)
      );
    });
    return [...filtered].sort((a, b) => {
      if (sortBy === "title") return a.title.localeCompare(b.title);
      if (sortBy === "page_count") return b.page_count - a.page_count;
      return b.created_at.localeCompare(a.created_at);
    });
  }, [search, statusFilter, sortBy]);

  const papers = isDemoMode ? filteredDemoPapers : livePapers;
  const hasFilters = Boolean(search.trim()) || statusFilter !== "all";
  const noMatches = hasFilters && papers.length === 0;

  const activePaperIdsKey = livePapers
    .filter((p) => ACTIVE_PAPER_STATUSES.has(p.status))
    .map((p) => p.id)
    .sort()
    .join(",");

  useEffect(() => {
    if (isDemoMode || !activePaperIdsKey || backendAvailability !== "online") return;
    const activeIds = activePaperIdsKey.split(",");
    let cancelled = false;

    const pollStatuses = async () => {
      const results = await Promise.allSettled(
        activeIds.map((id) => papersApi.getStatus(id))
      );
      if (cancelled) return;

      let shouldRefreshList = false;
      for (const res of results) {
        if (res.status !== "fulfilled") continue;
        const statusInfo = res.value;

        if (statusInfo.latest_job) {
          const job = statusInfo.latest_job;
          setJobsByPaperId((prev) => ({ ...prev, [statusInfo.paper_id]: job }));
        }

        setLivePapers((prev) =>
          prev.map((p) =>
            p.id === statusInfo.paper_id
              ? {
                  ...p,
                  status: statusInfo.status,
                  error_message: statusInfo.error_message,
                  page_count: statusInfo.page_count,
                  chunk_count: statusInfo.chunk_count,
                  extraction_method: statusInfo.extraction_method,
                  is_scanned: statusInfo.is_scanned,
                }
              : p
          )
        );

        if (statusInfo.status === "completed") {
          shouldRefreshList = true;
          showToast("Paper processing and indexing completed.", "success");
          if (detailPaperRef.current?.id === statusInfo.paper_id) {
            papersApi
              .get(statusInfo.paper_id)
              .then((freshDetail) => {
                if (!cancelled) setDetailPaper(freshDetail);
              })
              .catch(() => {});
          }
        } else if (statusInfo.status === "failed") {
          shouldRefreshList = true;
          showToast(statusInfo.error_message || "Paper processing failed.", "error");
          if (detailPaperRef.current?.id === statusInfo.paper_id) {
            papersApi
              .get(statusInfo.paper_id)
              .then((freshDetail) => {
                if (!cancelled) setDetailPaper(freshDetail);
              })
              .catch(() => {});
          }
        }
      }

      if (shouldRefreshList && !cancelled) {
        papersApi
          .list({
            search: search.trim() || undefined,
            status: statusFilter,
            sort_by: sortBy,
            sort_dir: sortBy === "title" ? "asc" : "desc",
          })
          .then((list) => {
            if (!cancelled) setLivePapers(list);
          })
          .catch(() => {});
      }
    };

    const timer = window.setInterval(pollStatuses, 2500);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [isDemoMode, activePaperIdsKey, backendAvailability, search, statusFilter, sortBy, showToast]);

  function handleFilePicked(file: File | null) {
    if (!file) return;
    if (!file.name.toLowerCase().endsWith(".pdf")) {
      showToast("Only PDF files are supported.", "error");
      return;
    }
    if (file.size === 0) {
      showToast("Selected PDF file is empty.", "error");
      return;
    }
    if (file.size > MAX_UPLOAD_BYTES) {
      showToast("PDF exceeds the 15 MB upload limit.", "error");
      return;
    }
    setSelectedFile(file);
    if (!title) {
      setTitle(file.name.replace(/\.pdf$/i, "").replace(/[_-]+/g, " "));
    }
    setUploadOpen(true);
  }

  function resetUploadForm() {
    setSelectedFile(null);
    setTitle("");
    setAuthors("");
    setYear("");
    setVenue("");
    setTags("");
    setLanguage("en-IN");
    setUseOcr(true);
  }

  function closeUploadModal() {
    if (uploading) return;
    setUploadOpen(false);
    resetUploadForm();
  }

  async function handleUpload(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedFile) {
      showToast("Please select a PDF file.", "error");
      return;
    }
    if (year.trim()) {
      const parsedYear = Number(year.trim());
      if (!Number.isInteger(parsedYear) || parsedYear < 1900 || parsedYear > 2100) {
        showToast("Publication year must be between 1900 and 2100.", "error");
        return;
      }
    }
    if (backendAvailability === "unavailable") {
      showToast(
        "AI processing is temporarily unavailable while the backend is offline. Click Wake Backend first.",
        "error"
      );
      return;
    }

    setUploading(true);
    try {
      await ensureVisitorSession();
      const fd = new FormData();
      fd.append("file", selectedFile);
      if (title.trim()) fd.append("title", title.trim());
      if (authors.trim()) fd.append("authors", authors.trim());
      if (year.trim()) fd.append("publication_year", year.trim());
      if (venue.trim()) fd.append("venue", venue.trim());
      if (tags.trim()) fd.append("tags", tags.trim());
      fd.append("language", language);
      fd.append("use_ocr_if_scanned", String(useOcr));

      const uploaded = await papersApi.upload(fd);
      setAppMode("live");
      setLivePapers((prev) => [uploaded, ...prev]);
      if (uploaded.latest_job) {
        const job = uploaded.latest_job;
        setJobsByPaperId((prev) => ({ ...prev, [uploaded.id]: job }));
      }
      if (ACTIVE_PAPER_STATUSES.has(uploaded.status)) {
        showToast(
          "PDF uploaded! Text extraction and ONNX indexing are running in the background.",
          "info"
        );
      } else {
        showToast("Paper uploaded, extracted, and indexed successfully.", "success");
      }
      setUploadOpen(false);
      resetUploadForm();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Upload failed.", "error");
    } finally {
      setUploading(false);
    }
  }

  async function openDetail(paperId: string) {
    if (isDemoMode || paperId.startsWith("demo-")) {
      const demo = DEMO_PAPER_DETAILS[paperId];
      if (demo) {
        setDetailPaper(demo);
        setDetailOpen(true);
      }
      return;
    }
    try {
      const detail = await papersApi.get(paperId);
      if (detail.latest_job) {
        const job = detail.latest_job;
        setJobsByPaperId((prev) => ({ ...prev, [paperId]: job }));
      }
      setDetailPaper(detail);
      setDetailOpen(true);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to load paper details.", "error");
    }
  }

  async function handleReprocess(paperId: string, forceOcr: boolean) {
    if (isDemoMode || paperId.startsWith("demo-")) {
      showToast("Switch to Live AI Mode and upload a PDF to run live reprocessing or OCR.", "info");
      return;
    }
    if (backendAvailability !== "online") {
      showToast("AI processing is temporarily unavailable while backend is offline.", "error");
      return;
    }
    setReprocessingId(paperId);
    try {
      const updated = await papersApi.reprocess(paperId, forceOcr);
      if (updated.latest_job) {
        const job = updated.latest_job;
        setJobsByPaperId((prev) => ({ ...prev, [paperId]: job }));
      }
      showToast(
        forceOcr
          ? "Sarvam OCR reprocessing queued in the background."
          : "Paper reprocessing queued in the background.",
        "info"
      );
      if (detailPaper?.id === paperId) {
        setDetailPaper(updated);
      }
      fetchLivePapers();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Reprocessing failed.", "error");
    } finally {
      setReprocessingId(null);
    }
  }

  async function handleDownload(paper: Paper) {
    if (isDemoMode || paper.id.startsWith("demo-")) {
      showToast("Sample demo paper — upload your own PDF in Live Mode to download stored files.", "info");
      return;
    }
    try {
      const blob = await papersApi.downloadBlob(paper.id);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = paper.original_filename;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Download failed.", "error");
    }
  }

  async function confirmDelete() {
    if (!deleteTarget) return;
    if (isDemoMode || deleteTarget.id.startsWith("demo-")) {
      setDeleteTarget(null);
      return;
    }
    setDeleting(true);
    try {
      await papersApi.delete(deleteTarget.id);
      showToast("Paper deleted from visitor library and storage.", "success");
      setDeleteTarget(null);
      if (detailPaper?.id === deleteTarget.id) setDetailOpen(false);
      fetchLivePapers();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Delete failed.", "error");
    } finally {
      setDeleting(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="font-serif text-2xl sm:text-3xl font-semibold text-ink">
              Research Library
            </h1>
            <Badge tone={isDemoMode ? "brand" : "success"}>
              {isDemoMode ? "Sample / Demo Corpus" : "Live Visitor Library"}
            </Badge>
          </div>
          <p className="text-sm text-ink-secondary mt-1">
            {isDemoMode
              ? "Browse sample academic papers offline, or upload a real PDF when the backend is online."
              : "Upload digital or scanned academic PDFs, inspect extracted chunks, and manage your isolated visitor corpus."}
          </p>
        </div>
        <Button
          onClick={() => setUploadOpen(true)}
          icon={<UploadCloud className="w-4 h-4" />}
        >
          Upload PDF
        </Button>
      </div>

      {/* Drag and drop zone */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragActive(true);
        }}
        onDragLeave={() => setDragActive(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragActive(false);
          const f = e.dataTransfer.files?.[0] || null;
          handleFilePicked(f);
        }}
        className={`rounded-xl border-2 border-dashed p-6 text-center transition-colors ${
          dragActive
            ? "border-brand-600 bg-brand-50/70"
            : "border-zinc-200 bg-white/70 hover:border-zinc-300"
        }`}
      >
        <UploadCloud className="w-6 h-6 text-brand-700 mx-auto mb-2" />
        <p className="text-sm font-medium text-ink">
          Drag and drop an academic PDF here, or{" "}
          <label className="text-brand-700 hover:underline cursor-pointer">
            browse your computer
            <input
              type="file"
              accept=".pdf,application/pdf"
              className="hidden"
              onChange={(e) => handleFilePicked(e.target.files?.[0] || null)}
            />
          </label>
        </p>
        <p className="text-xs text-ink-muted mt-1">
          Memory-safe streaming upload • Up to 15 MB & 80 pages • Automatic Sarvam OCR fallback
        </p>
      </div>

      {/* Search, filter & sort */}
      <Card>
        <div className="grid grid-cols-1 sm:grid-cols-12 gap-3">
          <div className="sm:col-span-6 relative">
            <Search className="w-4 h-4 text-zinc-400 absolute left-3 top-3" />
            <input
              type="text"
              placeholder="Search papers by title, author, or abstract..."
              aria-label="Search papers by title, author, or abstract"
              ref={searchInput}
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-full h-10 pl-9 pr-16 text-sm bg-white border border-zinc-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-600/20 focus:border-brand-600"
            />
            {search && (
              <button
                type="button"
                aria-label="Clear search"
                className="absolute right-1 top-1 h-8 px-2 text-sm text-brand-700 rounded hover:bg-brand-50"
                onClick={() => {
                  setSearch("");
                  searchInput.current?.focus();
                }}
              >
                Clear
              </button>
            )}
          </div>
          <div className="sm:col-span-3">
            <select
              aria-label="Filter by status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="w-full h-10 px-3 text-sm bg-white border border-zinc-200 rounded-lg focus:outline-none focus:border-brand-600"
            >
              <option value="all">All Statuses</option>
              <option value="completed">Completed</option>
              <option value="processing">Processing</option>
              <option value="pending">Queued / Pending</option>
              <option value="failed">Failed</option>
            </select>
          </div>
          <div className="sm:col-span-3">
            <select
              aria-label="Sort papers"
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value)}
              className="w-full h-10 px-3 text-sm bg-white border border-zinc-200 rounded-lg focus:outline-none focus:border-brand-600"
            >
              <option value="created_at">Newest First</option>
              <option value="title">Title (A-Z)</option>
              <option value="page_count">Page Count</option>
            </select>
          </div>
        </div>
        <p role="status" aria-atomic="true" className="mt-2 text-xs text-zinc-600">
          {loading
            ? "Loading papers…"
            : noMatches
              ? "No papers match the current filters."
              : `${papers.length} ${papers.length === 1 ? "paper" : "papers"} shown`}
        </p>
      </Card>

      {/* Papers Grid / List */}
      {loading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <CardSkeleton />
          <CardSkeleton />
        </div>
      ) : noMatches ? (
        <EmptyState
          icon={<Search className="w-5 h-5" />}
          title="No matching papers"
          description="Try a different search or change the status filter."
        />
      ) : papers.length === 0 ? (
        <EmptyState
          icon={<FileText className="w-5 h-5" />}
          title={
            isDemoMode
              ? "No sample papers match your filter"
              : "No papers in your live visitor library yet"
          }
          description="Upload a PDF to start extracting passages, generating ONNX embeddings, and building your isolated research library."
          action={
            <Button onClick={() => setUploadOpen(true)} icon={<UploadCloud className="w-4 h-4" />}>
              Upload First Paper
            </Button>
          }
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {papers.map((p) => {
            const isActive = ACTIVE_PAPER_STATUSES.has(p.status);
            const activeJob = jobsByPaperId[p.id];
            const isSample = p.id.startsWith("demo-");
            return (
              <Card key={p.id} className="flex flex-col justify-between gap-4">
                <div>
                  <div className="flex items-start justify-between gap-3">
                    <h3 className="text-base font-semibold text-ink leading-snug line-clamp-2">
                      {p.title}
                    </h3>
                    <div className="flex items-center gap-1.5 shrink-0">
                      {isSample && <Badge tone="brand">Sample</Badge>}
                      <StatusBadge status={p.status} />
                    </div>
                  </div>
                  <p className="text-xs text-ink-secondary mt-1">
                    {p.authors || "Authors unspecified"}
                    {p.publication_year ? ` • ${p.publication_year}` : ""}
                    {p.venue ? ` • ${p.venue}` : ""}
                  </p>
                  {isActive && (
                    <div className="mt-2.5 flex items-center gap-2 text-xs text-amber-800 bg-amber-50 border border-amber-200/80 rounded-lg px-2.5 py-2">
                      <Loader2 className="w-3.5 h-3.5 animate-spin shrink-0" />
                      <span>
                        {activeJob
                          ? `${activeJob.job_type.replace("_", " ")} • ${activeJob.status} (${activeJob.progress_pct}%)`
                          : p.status === "pending"
                          ? "Queued for background extraction & ONNX indexing..."
                          : "Processing PDF & generating embeddings..."}
                      </span>
                    </div>
                  )}
                  {p.abstract && (
                    <p className="text-xs text-ink-muted mt-2.5 line-clamp-3 leading-relaxed">
                      {p.abstract}
                    </p>
                  )}
                  {p.error_message && (
                    <p className="text-xs text-red-600 mt-2 bg-red-50 border border-red-100 rounded p-2">
                      {p.error_message}
                    </p>
                  )}
                  <div className="flex flex-wrap gap-1.5 mt-3">
                    <Badge tone="brand">{p.language}</Badge>
                    <Badge>{p.page_count} pages</Badge>
                    <Badge>{p.chunk_count} chunks</Badge>
                    <Badge>{formatBytes(p.file_size_bytes)}</Badge>
                    {p.tags.map((tag) => (
                      <Badge key={tag} tone="neutral">
                        #{tag}
                      </Badge>
                    ))}
                  </div>
                </div>

                <div className="pt-3 border-t border-zinc-100 flex flex-wrap items-center justify-between gap-2">
                  <span className="text-[11px] text-ink-muted">
                    Added {formatDate(p.created_at)}
                  </span>
                  <div className="flex items-center gap-1.5">
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => openDetail(p.id)}
                      icon={<Eye className="w-3.5 h-3.5" />}
                    >
                      Details
                    </Button>
                    {!isSample && (
                      <>
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => handleReprocess(p.id, false)}
                          loading={reprocessingId === p.id}
                          disabled={isActive}
                          title={isActive ? "Processing in progress" : "Reprocess PDF"}
                          icon={<RefreshCw className="w-3.5 h-3.5" />}
                        >
                          Reprocess
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => handleDownload(p)}
                          title="Download PDF"
                          icon={<Download className="w-3.5 h-3.5" />}
                        />
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => setDeleteTarget(p)}
                          title="Delete paper"
                          className="text-red-600 hover:bg-red-50"
                          icon={<Trash2 className="w-3.5 h-3.5" />}
                        />
                      </>
                    )}
                  </div>
                </div>
              </Card>
            );
          })}
        </div>
      )}

      {/* Upload Modal */}
      <Modal
        open={uploadOpen}
        title="Upload Research Paper"
        subtitle="PDFs are streamed safely to backend storage and indexed with 384-d ONNX vectors."
        onClose={closeUploadModal}
      >
        <form onSubmit={handleUpload} className="space-y-4">
          {backendAvailability === "unavailable" && (
            <div className="p-3 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-900">
              Live AI backend is currently unavailable or sleeping. Wake the backend from the top bar before uploading.
            </div>
          )}

          <div>
            <label className="block text-xs font-medium text-ink-secondary mb-1.5">
              PDF File
            </label>
            <input
              type="file"
              accept=".pdf,application/pdf"
              onChange={(e) => handleFilePicked(e.target.files?.[0] || null)}
              className="block w-full text-xs text-ink-secondary file:mr-3 file:py-2 file:px-3 file:rounded-lg file:border-0 file:text-xs file:font-medium file:bg-brand-50 file:text-brand-800 hover:file:bg-brand-100"
              required={!selectedFile}
            />
            {selectedFile && (
              <p className="text-xs text-brand-700 mt-1">
                Selected: {selectedFile.name} ({formatBytes(selectedFile.size)})
              </p>
            )}
          </div>

          <Input
            label="Paper Title"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Auto-detected from PDF metadata if left blank"
          />

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <Input
              label="Authors"
              value={authors}
              onChange={(e) => setAuthors(e.target.value)}
              placeholder="Gala et al."
            />
            <Input
              label="Year"
              type="number"
              min={1900}
              max={2100}
              value={year}
              onChange={(e) => setYear(e.target.value)}
              placeholder="2024"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <Input
              label="Venue / Journal"
              value={venue}
              onChange={(e) => setVenue(e.target.value)}
              placeholder="ACL / TMLR"
            />
            <div>
              <label className="block text-xs font-medium text-ink-secondary mb-1.5">
                Primary Language
              </label>
              <select
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
                className="w-full h-10 px-3 text-sm bg-white border border-zinc-200 rounded-lg"
              >
                <option value="en-IN">English (en-IN)</option>
                <option value="hi-IN">Hindi (hi-IN)</option>
                <option value="bn-IN">Bengali (bn-IN)</option>
                <option value="gu-IN">Gujarati (gu-IN)</option>
                <option value="kn-IN">Kannada (kn-IN)</option>
                <option value="ml-IN">Malayalam (ml-IN)</option>
                <option value="mr-IN">Marathi (mr-IN)</option>
                <option value="od-IN">Odia (od-IN)</option>
                <option value="pa-IN">Punjabi (pa-IN)</option>
                <option value="ta-IN">Tamil (ta-IN)</option>
                <option value="te-IN">Telugu (te-IN)</option>
              </select>
            </div>
          </div>

          <Input
            label="Tags (comma-separated)"
            value={tags}
            onChange={(e) => setTags(e.target.value)}
            placeholder="indic-nlp, translation, benchmark"
          />

          <label className="flex items-center gap-2 text-xs text-ink-secondary">
            <input
              type="checkbox"
              checked={useOcr}
              onChange={(e) => setUseOcr(e.target.checked)}
              className="rounded border-zinc-300 text-brand-700 focus:ring-brand-600"
            />
            Automatically invoke Sarvam Document AI OCR if scanned PDF detected
          </label>

          {uploading &&
            (backendStatus.phase === "waking" || backendStatus.phase === "slow") && (
              <div className="p-3 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-900 flex items-center gap-2">
                <Loader2 className="w-3.5 h-3.5 animate-spin shrink-0" />
                <span>{backendStatus.message}</span>
              </div>
            )}

          <div className="flex justify-end gap-2 pt-2">
            <Button variant="outline" type="button" onClick={closeUploadModal}>
              Cancel
            </Button>
            <Button type="submit" loading={uploading}>
              Upload & Index
            </Button>
          </div>
        </form>
      </Modal>

      {/* Paper Detail Modal */}
      <Modal
        open={detailOpen}
        title={detailPaper?.title || "Paper Details"}
        subtitle={
          detailPaper
            ? `${detailPaper.page_count} pages • ${detailPaper.chunk_count} indexed chunks • Extraction: ${detailPaper.extraction_method}`
            : ""
        }
        onClose={() => setDetailOpen(false)}
        maxWidth="max-w-2xl"
      >
        {detailPaper && (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap gap-2">
                {detailPaper.id.startsWith("demo-") && (
                  <Badge tone="brand">Sample / Demo Paper</Badge>
                )}
                <StatusBadge status={detailPaper.status} />
                <Badge tone="brand">{detailPaper.language}</Badge>
                {detailPaper.is_scanned && <Badge tone="warning">Scanned PDF</Badge>}
              </div>
              {!detailPaper.id.startsWith("demo-") && (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => handleReprocess(detailPaper.id, true)}
                  loading={reprocessingId === detailPaper.id}
                  disabled={ACTIVE_PAPER_STATUSES.has(detailPaper.status)}
                  icon={<ScanText className="w-3.5 h-3.5" />}
                >
                  Run Sarvam OCR
                </Button>
              )}
            </div>

            {ACTIVE_PAPER_STATUSES.has(detailPaper.status) && (
              <div className="flex items-center gap-2 text-xs text-amber-800 bg-amber-50 border border-amber-200/80 rounded-lg px-3 py-2">
                <Loader2 className="w-3.5 h-3.5 animate-spin shrink-0" />
                <span>
                  {jobsByPaperId[detailPaper.id] || detailPaper.latest_job
                    ? `Job ${(jobsByPaperId[detailPaper.id] || detailPaper.latest_job)!.status} • ${(jobsByPaperId[detailPaper.id] || detailPaper.latest_job)!.progress_pct}%`
                    : "Processing in background..."}
                </span>
              </div>
            )}

            {detailPaper.error_message && (
              <div className="text-xs text-red-700 bg-red-50 border border-red-200 rounded-lg p-3">
                {detailPaper.error_message}
              </div>
            )}

            {detailPaper.abstract && (
              <div>
                <h4 className="text-xs font-semibold uppercase tracking-wider text-ink-muted mb-1.5">
                  Abstract / Lead Passage
                </h4>
                <p className="text-sm text-ink-secondary leading-relaxed bg-canvas p-3 rounded-lg border border-zinc-200/70">
                  {detailPaper.abstract}
                </p>
              </div>
            )}

            <div>
              <h4 className="text-xs font-semibold uppercase tracking-wider text-ink-muted mb-2">
                Extracted Chunk Previews
              </h4>
              <div className="space-y-2.5 max-h-64 overflow-y-auto pr-1">
                {detailPaper.chunks_preview.map((c) => (
                  <div
                    key={c.id}
                    className="p-3 rounded-lg border border-zinc-200/80 bg-zinc-50/70 text-xs"
                  >
                    <div className="flex items-center justify-between text-ink-muted font-mono mb-1">
                      <span>Page {c.page_number}</span>
                      <span>Chunk #{c.chunk_index + 1}</span>
                    </div>
                    <p className="text-ink-secondary leading-relaxed">{c.content}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </Modal>

      {/* Delete Confirmation */}
      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Research Paper?"
        message={`This permanently removes "${deleteTarget?.title}" along with its stored PDF, chunks, and vector embeddings.`}
        loading={deleting}
        onConfirm={confirmDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
