import { apiDownloadBlob, apiRequest, TIMEOUTS } from "./api";
import type { AudioFile, LanguageOption, TranslationResponse } from "../types";

export const mediaApi = {
  // Translation
  getTranslationLanguages: () =>
    apiRequest<LanguageOption[]>("/api/translation/languages"),

  translate: (payload: {
    text: string;
    source_language_code: string;
    target_language_code: string;
    mode: "formal" | "modern-colloquial" | "classic-colloquial" | "code-mixed";
  }) =>
    apiRequest<TranslationResponse>("/api/translation/translate", {
      method: "POST",
      body: JSON.stringify(payload),
      timeoutMs: TIMEOUTS.LONG_RUNNING,
    }),

  // Audio Summaries
  getAudioLanguages: () =>
    apiRequest<LanguageOption[]>("/api/audio/languages"),

  listAudio: () => apiRequest<AudioFile[]>("/api/audio"),

  generateAudio: (payload: {
    summary_id: string;
    language_code: string;
    speaker?: string;
    pace?: number;
  }) =>
    apiRequest<AudioFile>("/api/audio/generate", {
      method: "POST",
      body: JSON.stringify(payload),
      timeoutMs: TIMEOUTS.LONG_RUNNING,
    }),

  fetchAudioBlob: (audioId: string) =>
    apiDownloadBlob(`/api/audio/${audioId}/stream`),

  downloadAudioBlob: (audioId: string) =>
    apiDownloadBlob(`/api/audio/${audioId}/download`),

  deleteAudio: (audioId: string) =>
    apiRequest<void>(`/api/audio/${audioId}`, { method: "DELETE" }),
};
