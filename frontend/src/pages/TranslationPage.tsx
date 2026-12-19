import React, { useEffect, useState } from "react";
import { Check, Copy, Languages } from "lucide-react";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { Textarea } from "../components/ui/Input";
import { DEMO_SUMMARIES, DEMO_TRANSLATION_LANGUAGES } from "../data/demoData";
import { useAuth, useToast } from "../hooks/useAuth";
import { analysisApi } from "../services/analysis";
import { ensureVisitorSession } from "../services/auth";
import { mediaApi } from "../services/media";
import type { LanguageOption, Summary } from "../types";

export function TranslationPage() {
  const { showToast } = useToast();
  const { appMode, backendAvailability } = useAuth();
  const [languages, setLanguages] = useState<LanguageOption[]>(DEMO_TRANSLATION_LANGUAGES);
  const [summaries, setSummaries] = useState<Summary[]>([]);
  const [sourceLang, setSourceLang] = useState("auto");
  const [targetLang, setTargetLang] = useState("hi-IN");
  const [mode, setMode] = useState<
    "formal" | "modern-colloquial" | "classic-colloquial" | "code-mixed"
  >("formal");
  const [sourceText, setSourceText] = useState("");
  const [translatedText, setTranslatedText] = useState("");
  const [translating, setTranslating] = useState(false);
  const [copied, setCopied] = useState(false);

  const isDemoMode = appMode === "demo";

  useEffect(() => {
    if (isDemoMode) {
      setLanguages(DEMO_TRANSLATION_LANGUAGES);
      setSummaries(DEMO_SUMMARIES);
      return;
    }
    if (backendAvailability !== "online") {
      setLanguages(DEMO_TRANSLATION_LANGUAGES);
      return;
    }
    ensureVisitorSession()
      .then(() => Promise.all([mediaApi.getTranslationLanguages(), analysisApi.listSummaries()]))
      .then(([langs, sums]) => {
        setLanguages(langs);
        setSummaries(sums);
      })
      .catch((err) =>
        showToast(
          err instanceof Error ? err.message : "Failed to load languages.",
          "error"
        )
      );
  }, [isDemoMode, backendAvailability, showToast]);

  async function handleTranslate(e: React.FormEvent) {
    e.preventDefault();

    if (!sourceText.trim()) return;
    if (backendAvailability !== "online") {
      showToast(
        "Live Indic translation is temporarily unavailable while the backend is sleeping or offline.",
        "error"
      );
      return;
    }

    setTranslating(true);

    try {
      await ensureVisitorSession();
      const res = await mediaApi.translate({
        text: sourceText.trim(),
        source_language_code: sourceLang,
        target_language_code: targetLang,
        mode,
      });

      setTranslatedText(res.translated_text);
      showToast("Translation complete.", "success");
    } catch (err) {
      showToast(
        err instanceof Error ? err.message : "Translation failed.",
        "error"
      );
    } finally {
      setTranslating(false);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <div className="flex flex-wrap items-center gap-2.5">
          <h1 className="font-serif text-2xl sm:text-3xl font-semibold text-ink">
            Indic Language Translation
          </h1>
          <Badge tone={backendAvailability === "online" ? "success" : "brand"}>
            {backendAvailability === "online" ? "Live Sarvam Translate Ready" : "Offline Preview"}
          </Badge>
        </div>
        <p className="text-sm text-ink-secondary mt-1">
          Translate research abstracts, summaries, and technical notes across
          Sarvam AI's supported Indic languages.
        </p>
      </div>

      {summaries.length > 0 && (
        <Card>
          <div className="flex flex-col sm:flex-row sm:items-center gap-3">
            <span className="text-xs font-medium text-ink-secondary shrink-0">
              Load from saved summary:
            </span>

            <select
              defaultValue=""
              onChange={(e) => {
                const found = summaries.find((s) => s.id === e.target.value);
                if (found) setSourceText(found.concise_summary);
              }}
              className="flex-1 h-9 px-3 text-xs bg-white border border-zinc-200 rounded-lg"
            >
              <option value="" disabled>
                Choose a paper summary to load...
              </option>

              {summaries.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.paper_title} ({s.detail_level})
                </option>
              ))}
            </select>
          </div>
        </Card>
      )}

      <form onSubmit={handleTranslate} className="space-y-4">
        <Card>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-4">
            <div>
              <label className="block text-xs font-medium text-ink-secondary mb-1.5">
                Source Language
              </label>

              <select
                value={sourceLang}
                onChange={(e) => setSourceLang(e.target.value)}
                className="w-full h-10 px-3 text-sm bg-white border border-zinc-200 rounded-lg"
              >
                <option value="auto">Auto Detect</option>

                {languages.map((l) => (
                  <option key={l.code} value={l.code}>
                    {l.name} ({l.code})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-ink-secondary mb-1.5">
                Target Indic Language
              </label>

              <select
                value={targetLang}
                onChange={(e) => setTargetLang(e.target.value)}
                className="w-full h-10 px-3 text-sm bg-white border border-zinc-200 rounded-lg"
              >
                {languages.map((l) => (
                  <option key={l.code} value={l.code}>
                    {l.name} ({l.code})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-ink-secondary mb-1.5">
                Register / Mode
              </label>

              <select
                value={mode}
                onChange={(e) =>
                  setMode(
                    e.target.value as
                      | "formal"
                      | "modern-colloquial"
                      | "classic-colloquial"
                      | "code-mixed"
                  )
                }
                className="w-full h-10 px-3 text-sm bg-white border border-zinc-200 rounded-lg"
              >
                <option value="formal">Formal (Academic)</option>
                <option value="modern-colloquial">Modern Colloquial</option>
                <option value="classic-colloquial">Classic Colloquial</option>
                <option value="code-mixed">Code-Mixed</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <Textarea
              label="Source Research Text"
              rows={9}
              value={sourceText}
              onChange={(e) => setSourceText(e.target.value)}
              placeholder="Paste an abstract, methodology section, or summary here..."
              required
            />

            <div className="space-y-1.5">
              <div className="flex items-center justify-between">
                <label className="block text-xs font-medium text-ink-secondary">
                  Translated Output
                </label>

                {translatedText && (
                  <button
                    type="button"
                    onClick={() => {
                      navigator.clipboard.writeText(translatedText);
                      setCopied(true);
                      window.setTimeout(() => setCopied(false), 2000);
                    }}
                    className="inline-flex items-center gap-1 text-xs text-brand-700 hover:underline"
                  >
                    {copied ? (
                      <Check className="w-3.5 h-3.5" />
                    ) : (
                      <Copy className="w-3.5 h-3.5" />
                    )}
                    {copied ? "Copied" : "Copy"}
                  </button>
                )}
              </div>

              <div className="w-full h-[212px] p-3 text-sm bg-canvas border border-zinc-200 rounded-lg overflow-y-auto whitespace-pre-wrap text-ink">
                {translatedText || (
                  <span className="text-zinc-400">
                    Translated Indic output will appear here...
                  </span>
                )}
              </div>
            </div>
          </div>

          <div className="flex justify-end mt-4">
            <Button
              type="submit"
              loading={translating}
              disabled={!sourceText.trim()}
              icon={<Languages className="w-4 h-4" />}
            >
              Translate Content
            </Button>
          </div>
        </Card>
      </form>
    </div>
  );
}
