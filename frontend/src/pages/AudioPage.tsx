import React, { useEffect, useState } from "react";
import { Download, Headphones, Play, Sparkles, Trash2 } from "lucide-react";
import { Badge, StatusBadge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, CardHeader } from "../components/ui/Card";
import { EmptyState } from "../components/ui/EmptyState";
import { Skeleton } from "../components/ui/Skeleton";
import { DEMO_AUDIO_FILES, DEMO_AUDIO_LANGUAGES, DEMO_SUMMARIES } from "../data/demoData";
import { useAuth, useToast } from "../hooks/useAuth";
import { analysisApi } from "../services/analysis";
import { ensureVisitorSession } from "../services/auth";
import { mediaApi } from "../services/media";
import type { AudioFile, LanguageOption, Summary } from "../types";
import { formatBytes, formatDateTime } from "../utils/format";

export function AudioPage() {
  const { showToast } = useToast();
  const { appMode, backendAvailability } = useAuth();
  const [summaries, setSummaries] = useState<Summary[]>([]);
  const [languages, setLanguages] = useState<LanguageOption[]>(DEMO_AUDIO_LANGUAGES);
  const [audioList, setAudioList] = useState<AudioFile[]>([]);
  const [selectedSummaryId, setSelectedSummaryId] = useState("");
  const [selectedLang, setSelectedLang] = useState("en-IN");
  const [pace, setPace] = useState(1.0);
  const [loading, setLoading] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [activeAudioUrl, setActiveAudioUrl] = useState<string | null>(null);
  const [activeAudioTitle, setActiveAudioTitle] = useState<string>("");

  const isDemoMode = appMode === "demo";

  useEffect(() => {
    if (isDemoMode) {
      setSummaries(DEMO_SUMMARIES);
      setLanguages(DEMO_AUDIO_LANGUAGES);
      setAudioList(DEMO_AUDIO_FILES);
      setSelectedSummaryId(DEMO_SUMMARIES[0].id);
      setLoading(false);
      return;
    }
    if (backendAvailability !== "online") {
      setLanguages(DEMO_AUDIO_LANGUAGES);
      setLoading(false);
      return;
    }
    setLoading(true);
    ensureVisitorSession()
      .then(() =>
        Promise.all([
          analysisApi.listSummaries(),
          mediaApi.getAudioLanguages(),
          mediaApi.listAudio(),
        ])
      )
      .then(([sList, lList, aList]) => {
        setSummaries(sList);
        setLanguages(lList);
        setAudioList(aList);
        setSelectedSummaryId(sList[0]?.id || "");
      })
      .catch((err) =>
        showToast(err instanceof Error ? err.message : "Failed to load audio workspace.", "error")
      )
      .finally(() => setLoading(false));
  }, [isDemoMode, backendAvailability, showToast]);

  useEffect(() => {
    return () => {
      if (activeAudioUrl) URL.revokeObjectURL(activeAudioUrl);
    };
  }, [activeAudioUrl]);

  async function handleGenerate(e: React.FormEvent) {
    e.preventDefault();
    if (isDemoMode) {
      showToast("Switch to Live AI Mode and generate a summary to synthesize live TTS audio.", "info");
      return;
    }
    if (backendAvailability !== "online") {
      showToast("Audio synthesis is temporarily unavailable while the backend is offline.", "error");
      return;
    }
    if (!selectedSummaryId) {
      showToast("Generate a paper summary first.", "error");
      return;
    }
    setGenerating(true);
    try {
      await ensureVisitorSession();
      const created = await mediaApi.generateAudio({
        summary_id: selectedSummaryId,
        language_code: selectedLang,
        pace,
      });
      setAudioList((prev) => [created, ...prev]);
      showToast("Audio summary generated and persisted.", "success");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Audio generation failed.", "error");
    } finally {
      setGenerating(false);
    }
  }

  async function handlePlay(item: AudioFile) {
    if (isDemoMode || item.id.startsWith("demo-")) {
      showToast("Sample audio metadata preview — synthesize a real WAV briefing in Live AI Mode.", "info");
      return;
    }
    try {
      const blob = await mediaApi.fetchAudioBlob(item.id);
      if (activeAudioUrl) URL.revokeObjectURL(activeAudioUrl);
      const url = URL.createObjectURL(blob);
      setActiveAudioUrl(url);
      setActiveAudioTitle(item.title);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Playback failed.", "error");
    }
  }

  async function handleDownload(item: AudioFile) {
    if (isDemoMode || item.id.startsWith("demo-")) {
      showToast("Sample audio preview — synthesize a real WAV briefing in Live AI Mode.", "info");
      return;
    }
    try {
      const blob = await mediaApi.downloadAudioBlob(item.id);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${item.title.replace(/[^a-zA-Z0-9_-]/g, "_")}.wav`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Download failed.", "error");
    }
  }

  async function handleDelete(id: string) {
    if (isDemoMode || id.startsWith("demo-")) return;
    try {
      await mediaApi.deleteAudio(id);
      setAudioList((prev) => prev.filter((x) => x.id !== id));
      showToast("Audio file deleted.", "info");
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
            Audio Summaries
          </h1>
          <Badge tone={isDemoMode ? "brand" : "success"}>
            {isDemoMode ? "Sample / Demo Data" : "Live Visitor History"}
          </Badge>
        </div>
        <p className="text-sm text-ink-secondary mt-1">
          Convert paper summaries into spoken briefings across supported Indic languages via Sarvam Bulbul TTS.
        </p>
      </div>

      <Card>
        <form onSubmit={handleGenerate} className="grid grid-cols-1 md:grid-cols-12 gap-4 items-end">
          <div className="md:col-span-5">
            <label className="block text-xs font-medium text-ink-secondary mb-1.5">
              Select Saved Summary
            </label>
            <select
              value={selectedSummaryId}
              onChange={(e) => setSelectedSummaryId(e.target.value)}
              className="w-full h-10 px-3 text-sm bg-white border border-zinc-200 rounded-lg"
            >
              {summaries.length === 0 && <option value="">No summaries available</option>}
              {summaries.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.paper_title} ({s.detail_level})
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-3">
            <label className="block text-xs font-medium text-ink-secondary mb-1.5">
              Narration Language
            </label>
            <select
              value={selectedLang}
              onChange={(e) => setSelectedLang(e.target.value)}
              className="w-full h-10 px-3 text-sm bg-white border border-zinc-200 rounded-lg"
            >
              {languages.map((l) => (
                <option key={l.code} value={l.code}>
                  {l.name} ({l.code})
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-2">
            <label className="block text-xs font-medium text-ink-secondary mb-1.5">
              Pace ({pace.toFixed(1)}x)
            </label>
            <input
              type="range"
              min="0.7"
              max="1.3"
              step="0.1"
              value={pace}
              onChange={(e) => setPace(parseFloat(e.target.value))}
              className="w-full accent-brand-700"
            />
          </div>

          <div className="md:col-span-2">
            <Button
              type="submit"
              loading={generating}
              disabled={!selectedSummaryId}
              className="w-full"
              icon={<Sparkles className="w-4 h-4" />}
            >
              Synthesize
            </Button>
          </div>
        </form>
      </Card>

      {activeAudioUrl && (
        <Card className="border-brand-200 bg-brand-50/40">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="min-w-0">
              <p className="text-xs font-semibold uppercase tracking-wider text-brand-800">
                Now Playing
              </p>
              <p className="text-sm font-semibold text-ink truncate mt-0.5">{activeAudioTitle}</p>
            </div>
            <audio controls autoPlay src={activeAudioUrl} className="w-full sm:w-80 h-10" />
          </div>
        </Card>
      )}

      <Card>
        <CardHeader title="Generated Audio Briefings" subtitle={`${audioList.length} file(s)`} />
        {audioList.length === 0 ? (
          <EmptyState
            icon={<Headphones className="w-5 h-5" />}
            title="No audio summaries yet"
            description="Generate a summary first, then synthesize a spoken briefing in English or an Indic language."
          />
        ) : (
          <div className="divide-y divide-zinc-100">
            {audioList.map((item) => (
              <div
                key={item.id}
                className="py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
              >
                <div className="min-w-0">
                  <p className="text-sm font-semibold text-ink truncate">{item.title}</p>
                  <div className="flex flex-wrap items-center gap-2 mt-1">
                    <StatusBadge status={item.status} />
                    <Badge tone="brand">{item.language_code}</Badge>
                    <span className="text-xs text-ink-muted">
                      Speaker: {item.speaker} • {formatBytes(item.file_size_bytes)} •{" "}
                      {formatDateTime(item.created_at)}
                    </span>
                  </div>
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => handlePlay(item)}
                    icon={<Play className="w-3.5 h-3.5" />}
                  >
                    Play
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => handleDownload(item)}
                    icon={<Download className="w-3.5 h-3.5" />}
                  >
                    WAV
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    className="text-red-600 hover:bg-red-50"
                    onClick={() => handleDelete(item.id)}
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
