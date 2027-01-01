import { useEffect, useState } from "react";
import {
  Check,
  Copy,
  Download,
  MessageSquarePlus,
  Send,
  Sparkles,
  Trash2,
} from "lucide-react";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { ConfirmDialog } from "../components/ui/ConfirmDialog";
import { EmptyState } from "../components/ui/EmptyState";
import { Modal } from "../components/ui/Modal";
import { Skeleton } from "../components/ui/Skeleton";
import { DEMO_CONVERSATIONS, DEMO_CONVERSATION_DETAILS, DEMO_PAPERS } from "../data/demoData";
import { useAuth, useToast } from "../hooks/useAuth";
import { ensureVisitorSession } from "../services/auth";
import { chatApi } from "../services/chat";
import { papersApi } from "../services/papers";
import type { CitationItem, Conversation, ConversationDetail, Paper } from "../types";
import { formatDateTime } from "../utils/format";

function hasSourceDetails(citation: CitationItem) {
  return Boolean(citation.paper_title || citation.page_number || citation.excerpt);
}

export function ChatPage() {
  const { showToast } = useToast();
  const { appMode, backendAvailability, ensureLiveWorkspace } = useAuth();
  const [papers, setPapers] = useState<Paper[]>([]);
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeConv, setActiveConv] = useState<ConversationDetail | null>(null);
  const [selectedPaperIds, setSelectedPaperIds] = useState<string[]>([]);
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [sending, setSending] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [newModalOpen, setNewModalOpen] = useState(false);
  const [deleteConvTarget, setDeleteConvTarget] = useState<Conversation | null>(null);
  const [deletingConv, setDeletingConv] = useState(false);

  const isDemoMode = appMode === "demo";

  useEffect(() => {
    if (isDemoMode) {
      setPapers(DEMO_PAPERS);
      setConversations(DEMO_CONVERSATIONS);
      setActiveConv(DEMO_CONVERSATION_DETAILS["demo-conv-1"]);
      setSelectedPaperIds(DEMO_CONVERSATION_DETAILS["demo-conv-1"].paper_ids);
      setLoading(false);
      return;
    }
    if (backendAvailability !== "online") {
      setLoading(false);
      return;
    }
    setLoading(true);
    ensureVisitorSession()
      .then(() => Promise.all([papersApi.list({ status: "completed" }), chatApi.listConversations()]))
      .then(async ([pList, cList]) => {
        setPapers(pList);
        setConversations(cList);
        if (cList.length > 0) {
          const detail = await chatApi.getConversation(cList[0].id);
          setActiveConv(detail);
          setSelectedPaperIds(detail.paper_ids);
        } else {
          setActiveConv(null);
          setSelectedPaperIds([]);
        }
      })
      .catch((err) => {
        showToast(err instanceof Error ? err.message : "Failed to load assistant.", "error");
      })
      .finally(() => setLoading(false));
  }, [isDemoMode, backendAvailability, showToast]);

  async function selectConversation(convId: string) {
    if (isDemoMode || convId.startsWith("demo-")) {
      const demo = DEMO_CONVERSATION_DETAILS[convId];
      if (demo) {
        setActiveConv(demo);
        setSelectedPaperIds(demo.paper_ids);
      }
      return;
    }
    try {
      const detail = await chatApi.getConversation(convId);
      setActiveConv(detail);
      setSelectedPaperIds(detail.paper_ids);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to open conversation.", "error");
    }
  }

  async function exportConversation() {
    if (!activeConv || isDemoMode || exporting) return;
    setExporting(true);
    try {
      const blob = await chatApi.exportConversation(activeConv.id);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "conversation.md";
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 0);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Could not export conversation.", "error");
    } finally {
      setExporting(false);
    }
  }

  async function createNewConversation(paperIds: string[]) {
    if (isDemoMode) {
      showToast("Switch to Live AI Mode and upload a PDF to start live RAG chats.", "info");
      setNewModalOpen(false);
      return;
    }
    if (backendAvailability !== "online") {
      showToast("Live AI processing is temporarily unavailable while backend is offline.", "error");
      return;
    }
    try {
      await ensureVisitorSession();
      const created = await chatApi.createConversation({
        title: "New Research Session",
        paper_ids: paperIds,
      });
      setConversations((prev) => [created, ...prev]);
      const detail = await chatApi.getConversation(created.id);
      setActiveConv(detail);
      setSelectedPaperIds(paperIds);
      setNewModalOpen(false);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Could not create session.", "error");
    }
  }

  async function confirmDeleteConversation() {
    if (!deleteConvTarget) return;
    const convId = deleteConvTarget.id;
    if (isDemoMode || convId.startsWith("demo-")) {
      setDeleteConvTarget(null);
      return;
    }
    setDeletingConv(true);
    try {
      await chatApi.deleteConversation(convId);
      const remaining = conversations.filter((c) => c.id !== convId);
      setConversations(remaining);
      if (activeConv?.id === convId) {
        if (remaining.length > 0) {
          await selectConversation(remaining[0].id);
        } else {
          setActiveConv(null);
        }
      }
      setDeleteConvTarget(null);
      showToast("Conversation deleted.", "info");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Delete failed.", "error");
    } finally {
      setDeletingConv(false);
    }
  }

  async function handleSend(promptText?: string) {
    const q = (promptText ?? question).trim();
    if (!q) return;

    if (isDemoMode) {
      showToast(
        "Demo Mode shows sample Q&A. Switch to Live AI Mode with your uploaded PDFs to run live RAG queries.",
        "info"
      );
      return;
    }
    if (backendAvailability !== "online") {
      showToast(
        "AI chat is temporarily unavailable while the backend is sleeping or offline.",
        "error"
      );
      return;
    }

    setSending(true);
    try {
      await ensureVisitorSession();
      let convId = activeConv?.id;
      if (!convId) {
        const created = await chatApi.createConversation({
          title: q.slice(0, 70),
          paper_ids: selectedPaperIds,
        });
        setConversations((prev) => [created, ...prev]);
        convId = created.id;
      }

      await chatApi.sendMessage(convId, {
        question: q,
        paper_ids: selectedPaperIds.length > 0 ? selectedPaperIds : undefined,
        top_k: 6,
      });
      if (!promptText) setQuestion("");
      const updated = await chatApi.getConversation(convId);
      setActiveConv(updated);
      setConversations((prev) =>
        prev.map((c) => (c.id === updated.id ? { ...c, title: updated.title } : c))
      );
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Assistant query failed.", "error");
    } finally {
      setSending(false);
    }
  }

  function copyAnswer(msgId: string, content: string) {
    navigator.clipboard
      ?.writeText(content)
      .then(() => {
        setCopiedId(msgId);
        window.setTimeout(() => setCopiedId(null), 2000);
      })
      .catch(() => showToast("Clipboard permission unavailable.", "error"));
  }

  function togglePaperSelection(pid: string) {
    setSelectedPaperIds((prev) =>
      prev.includes(pid) ? prev.filter((x) => x !== pid) : [...prev, pid]
    );
  }

  if (loading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-8 w-64" />
        <Skeleton className="h-[500px] w-full" />
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="font-serif text-2xl sm:text-3xl font-semibold text-ink">
              AI Research Assistant
            </h1>
            <Badge tone={isDemoMode ? "brand" : "success"}>
              {isDemoMode ? "Sample / Demo Session" : "Live Visitor RAG"}
            </Badge>
          </div>
          <p className="text-sm text-ink-secondary mt-1">
            {isDemoMode
              ? "Inspect sample page-cited Q&A below, or switch to Live AI Mode to ask questions on your uploaded papers."
              : "Ask research questions grounded exclusively in your uploaded papers with verified page citations."}
          </p>
        </div>
        <div className="flex items-center gap-2">
          {isDemoMode && (
            <Button variant="outline" onClick={() => ensureLiveWorkspace()}>
              Use Live AI
            </Button>
          )}
          <Button
            onClick={() => setNewModalOpen(true)}
            icon={<MessageSquarePlus className="w-4 h-4" />}
          >
            New Conversation
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        {/* Left column: Sessions + Paper Scope */}
        <div className="lg:col-span-4 space-y-4">
          <Card>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-ink-muted mb-3">
              Chat History
            </h3>
            {conversations.length === 0 ? (
              <p className="text-xs text-ink-muted">No conversations yet.</p>
            ) : (
              <div className="space-y-1.5 max-h-60 overflow-y-auto pr-1">
                {conversations.map((c) => (
                  <div
                    key={c.id}
                    className={`flex items-center justify-between gap-2 px-3 py-2 rounded-lg text-xs cursor-pointer transition-colors ${
                      activeConv?.id === c.id
                        ? "bg-brand-50 text-brand-900 border border-brand-200"
                        : "hover:bg-zinc-100 text-ink-secondary"
                    }`}
                  >
                    <button
                      onClick={() => selectConversation(c.id)}
                      className="flex-1 text-left truncate font-medium"
                    >
                      {c.title}
                    </button>
                    <button
                      onClick={() => setDeleteConvTarget(c)}
                      className="text-zinc-400 hover:text-red-600 p-0.5"
                      aria-label="Delete conversation"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </Card>

          <Card>
            <div className="flex items-center justify-between mb-2">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
                Paper Context Scope
              </h3>
              {selectedPaperIds.length > 0 && (
                <button
                  onClick={() => setSelectedPaperIds([])}
                  className="text-[11px] text-brand-700 hover:underline"
                >
                  Search all
                </button>
              )}
            </div>
            <p className="text-[11px] text-ink-muted mb-3">
              {selectedPaperIds.length === 0
                ? "Searching across all completed papers."
                : `Restricted to ${selectedPaperIds.length} selected paper(s).`}
            </p>
            {papers.length === 0 ? (
              <p className="text-xs text-ink-muted">
                Upload and process a PDF in Research Library first.
              </p>
            ) : (
              <div className="space-y-1.5 max-h-64 overflow-y-auto pr-1">
                {papers.map((p) => (
                  <label
                    key={p.id}
                    className="flex items-start gap-2.5 p-2 rounded-lg hover:bg-zinc-50 cursor-pointer text-xs"
                  >
                    <input
                      type="checkbox"
                      checked={selectedPaperIds.includes(p.id)}
                      onChange={() => togglePaperSelection(p.id)}
                      className="mt-0.5 rounded border-zinc-300 text-brand-700 focus:ring-brand-600"
                    />
                    <span className="text-ink leading-snug line-clamp-2">{p.title}</span>
                  </label>
                ))}
              </div>
            )}
          </Card>
        </div>

        {/* Right column: Active Chat Workspace */}
        <Card className="lg:col-span-8 flex flex-col min-h-[540px]" padding={false}>
          <div className="px-5 py-3.5 border-b border-zinc-100 flex flex-wrap items-center justify-between gap-2">
            <div className="min-w-0">
              <h2 className="text-sm font-semibold text-ink truncate">
                {activeConv ? activeConv.title : "Start a Research Inquiry"}
              </h2>
              <p className="text-[11px] text-ink-muted">
                Answers cite retrieved FAISS passages and exact page numbers
              </p>
            </div>
            <div className="flex items-center gap-2">
              {activeConv && !isDemoMode && (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  icon={<Download className="w-3.5 h-3.5" />}
                  loading={exporting}
                  disabled={sending}
                  onClick={exportConversation}
                >
                  Export Markdown
                </Button>
              )}
              <Badge tone="brand">
                <Sparkles className="w-3 h-3" /> Sarvam RAG
              </Badge>
            </div>
          </div>

          <div className="flex-1 p-5 space-y-5 overflow-y-auto max-h-[520px]">
            {!activeConv || activeConv.messages.length === 0 ? (
              <EmptyState
                icon={<Sparkles className="w-5 h-5" />}
                title="Ask a question about your research papers"
                description="Select specific papers on the left or query your entire library. Every answer includes verifiable page citations."
              />
            ) : (
              activeConv.messages.map((msg) => (
                <div
                  key={msg.id}
                  className={`flex flex-col ${
                    msg.role === "user" ? "items-end" : "items-start"
                  }`}
                >
                  <div
                    className={`max-w-[88%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                      msg.role === "user"
                        ? "bg-brand-700 text-white"
                        : "bg-canvas border border-zinc-200 text-ink"
                    }`}
                  >
                    <p className="whitespace-pre-wrap">{msg.content}</p>

                    {msg.role === "assistant" && (
                      <div className="mt-3 pt-2.5 border-t border-zinc-200/70 flex items-center justify-between">
                        <span className="text-[11px] text-ink-muted">
                          {formatDateTime(msg.created_at)}
                        </span>
                        <button
                          onClick={() => copyAnswer(msg.id, msg.content)}
                          className="inline-flex items-center gap-1 text-xs font-medium text-ink-secondary hover:text-ink"
                        >
                          {copiedId === msg.id ? (
                            <>
                              <Check className="w-3.5 h-3.5 text-brand-700" /> Copied
                            </>
                          ) : (
                            <>
                              <Copy className="w-3.5 h-3.5" /> Copy
                            </>
                          )}
                        </button>
                      </div>
                    )}
                  </div>

                  {/* Verified Citations */}
                  {msg.role === "assistant" && msg.citations.some(hasSourceDetails) && (
                    <div className="mt-2.5 max-w-[88%] space-y-1.5">
                      <p className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
                        Source Citations
                      </p>
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                        {msg.citations.map((cit, i) => hasSourceDetails(cit) && (
                          <div
                            key={`${cit.chunk_id}-${i}`}
                            className="p-2.5 rounded-xl bg-white border border-zinc-200/80 text-xs"
                          >
                            <div className="flex items-center justify-between gap-2 font-mono text-[11px] text-brand-800">
                              <span>
                                [Source {i + 1}]{cit.page_number && ` Page ${cit.page_number}`}
                              </span>
                              {cit.score != null && <span>Score {cit.score.toFixed(2)}</span>}
                            </div>
                            <p className="font-semibold text-ink mt-1 truncate">
                              {cit.paper_title}
                            </p>
                            <p className="text-ink-muted mt-1 line-clamp-2">{cit.excerpt}</p>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Follow-up Questions */}
                  {msg.role === "assistant" && msg.follow_up_questions.length > 0 && (
                    <div className="mt-2.5 flex flex-wrap gap-1.5 max-w-[88%]">
                      {msg.follow_up_questions.map((fq) => (
                        <button
                          key={fq}
                          onClick={() => handleSend(fq)}
                          disabled={sending}
                          className="text-xs px-3 py-1.5 rounded-full bg-white border border-zinc-200 text-ink-secondary hover:border-brand-400 hover:text-brand-800 transition-colors text-left"
                        >
                          {fq}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              ))
            )}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleSend();
            }}
            className="p-4 border-t border-zinc-100 bg-zinc-50/60 flex gap-2"
          >
            <input
              type="text"
              placeholder="Ask about methodology, datasets, findings, or limitations..."
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              disabled={sending}
              className="flex-1 h-10 px-3.5 text-sm bg-white border border-zinc-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-brand-600/20 focus:border-brand-600"
            />
            <Button
              type="submit"
              loading={sending}
              disabled={!question.trim()}
              icon={<Send className="w-4 h-4" />}
            >
              Ask
            </Button>
          </form>
        </Card>
      </div>

      {/* New Conversation Modal */}
      <Modal
        open={newModalOpen}
        title="New Research Session"
        subtitle="Optionally select papers to scope this conversation."
        onClose={() => setNewModalOpen(false)}
      >
        <div className="space-y-4">
          <div className="space-y-2 max-h-60 overflow-y-auto">
            {papers.map((p) => (
              <label
                key={p.id}
                className="flex items-start gap-2.5 p-2.5 rounded-lg border border-zinc-200 hover:bg-zinc-50 cursor-pointer text-xs"
              >
                <input
                  type="checkbox"
                  checked={selectedPaperIds.includes(p.id)}
                  onChange={() => togglePaperSelection(p.id)}
                  className="mt-0.5 rounded border-zinc-300 text-brand-700"
                />
                <span className="font-medium text-ink">{p.title}</span>
              </label>
            ))}
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setNewModalOpen(false)}>
              Cancel
            </Button>
            <Button onClick={() => createNewConversation(selectedPaperIds)}>
              Start Session
            </Button>
          </div>
        </div>
      </Modal>
      <ConfirmDialog
        open={Boolean(deleteConvTarget)}
        title="Delete Conversation?"
        message={`This permanently removes "${deleteConvTarget?.title}" and its message history.`}
        loading={deletingConv}
        onConfirm={confirmDeleteConversation}
        onCancel={() => setDeleteConvTarget(null)}
      />
    </div>
  );
}
