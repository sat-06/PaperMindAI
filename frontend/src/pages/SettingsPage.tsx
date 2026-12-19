import React, { useEffect, useState } from "react";
import { Check, Copy, RefreshCw, RotateCcw, Save, ShieldCheck } from "lucide-react";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, CardHeader } from "../components/ui/Card";
import { Input } from "../components/ui/Input";
import { useAuth, useToast } from "../hooks/useAuth";
import { authApi, ensureVisitorSession } from "../services/auth";
import { formatDateTime } from "../utils/format";

export function SettingsPage() {
  const {
    user,
    visitorId,
    appMode,
    backendAvailability,
    updateUser,
    checkBackendHealth,
    resetVisitorWorkspace,
  } = useAuth();
  const { showToast } = useToast();

  const [fullName, setFullName] = useState(user?.full_name || `Visitor ${visitorId.slice(0, 8)}`);
  const [institution, setInstitution] = useState(user?.institution || "");
  const [researchFocus, setResearchFocus] = useState(user?.research_focus || "");
  const [preferredLanguage, setPreferredLanguage] = useState(user?.preferred_language || "en-IN");
  const [saving, setSaving] = useState(false);
  const [copiedId, setCopiedId] = useState(false);

  useEffect(() => {
    if (user) {
      setFullName(user.full_name || "");
      setInstitution(user.institution || "");
      setResearchFocus(user.research_focus || "");
      setPreferredLanguage(user.preferred_language || "en-IN");
    }
  }, [user]);

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    if (backendAvailability !== "online") {
      showToast(
        "AI backend is currently unavailable. Wake the backend first to save profile preferences.",
        "error"
      );
      return;
    }
    setSaving(true);
    try {
      await ensureVisitorSession();
      const updated = await authApi.updateProfile({
        full_name: fullName.trim(),
        institution: institution.trim(),
        research_focus: researchFocus.trim(),
        preferred_language: preferredLanguage,
      });
      updateUser(updated);
      showToast("Visitor preferences saved.", "success");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to save profile.", "error");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h1 className="font-serif text-2xl sm:text-3xl font-semibold text-ink">
          Workspace & Visitor Settings
        </h1>
        <p className="text-sm text-ink-secondary mt-1">
          Manage your anonymous browser visitor identity, preferred Indic language, and backend connection.
        </p>
      </div>

      <Card>
        <CardHeader
          title="Anonymous Visitor Identity"
          subtitle="Unique browser-scoped identity persisted in localStorage — no login required"
        />
        <div className="space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-3.5 rounded-xl bg-zinc-50 border border-zinc-200/80">
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <ShieldCheck className="w-4 h-4 text-brand-700 shrink-0" />
                <span className="text-xs font-semibold text-ink">Visitor ID</span>
                <Badge tone={appMode === "live" ? "success" : "brand"}>
                  {appMode === "live" ? "Live Mode" : "Demo Mode"}
                </Badge>
              </div>
              <p className="text-xs font-mono text-ink-secondary mt-1 break-all">{visitorId}</p>
              {user?.created_at && (
                <p className="text-[11px] text-ink-muted mt-1">
                  Backend workspace created {formatDateTime(user.created_at)}
                </p>
              )}
            </div>
            <div className="flex items-center gap-2 shrink-0">
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => {
                  navigator.clipboard.writeText(visitorId);
                  setCopiedId(true);
                  window.setTimeout(() => setCopiedId(false), 2000);
                }}
                icon={copiedId ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
              >
                {copiedId ? "Copied" : "Copy ID"}
              </Button>
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => {
                  resetVisitorWorkspace();
                  showToast("Generated a fresh anonymous visitor identity.", "info");
                }}
                icon={<RotateCcw className="w-3.5 h-3.5" />}
              >
                New Visitor ID
              </Button>
            </div>
          </div>

          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs text-ink-secondary">
            <div>
              <p className="font-medium text-ink">
                Backend Status: <span className="capitalize">{backendAvailability}</span>
              </p>
              <p className="text-ink-muted mt-0.5">
                Note: Render Free uses ephemeral local storage; uploaded PDFs and SQLite records may reset after server restarts or redeployments.
              </p>
            </div>
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={() => checkBackendHealth(true)}
              icon={<RefreshCw className="w-3.5 h-3.5" />}
            >
              Check / Wake Backend
            </Button>
          </div>
        </div>
      </Card>

      <Card>
        <CardHeader
          title="Researcher Preferences"
          subtitle="Saved to your isolated visitor workspace when the backend is online"
        />
        <form onSubmit={handleSave} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Input
              label="Display Name"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              required
            />
            <Input
              label="Workspace Scope"
              value={`visitor-${visitorId.slice(0, 8)}`}
              disabled
              className="bg-zinc-50 text-zinc-500"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Input
              label="Institution / Lab"
              value={institution}
              onChange={(e) => setInstitution(e.target.value)}
              placeholder="e.g., IIIT Hyderabad"
            />
            <Input
              label="Research Focus"
              value={researchFocus}
              onChange={(e) => setResearchFocus(e.target.value)}
              placeholder="e.g., Low-Resource NLP"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-ink-secondary mb-1.5">
              Preferred Language
            </label>
            <select
              value={preferredLanguage}
              onChange={(e) => setPreferredLanguage(e.target.value)}
              className="w-full sm:w-72 h-10 px-3 text-sm bg-white border border-zinc-200 rounded-lg"
            >
              <option value="en-IN">English (en-IN)</option>
              <option value="hi-IN">Hindi (hi-IN)</option>
              <option value="bn-IN">Bengali (bn-IN)</option>
              <option value="ta-IN">Tamil (ta-IN)</option>
              <option value="te-IN">Telugu (te-IN)</option>
              <option value="mr-IN">Marathi (mr-IN)</option>
              <option value="kn-IN">Kannada (kn-IN)</option>
              <option value="ml-IN">Malayalam (ml-IN)</option>
              <option value="gu-IN">Gujarati (gu-IN)</option>
              <option value="pa-IN">Punjabi (pa-IN)</option>
              <option value="od-IN">Odia (od-IN)</option>
            </select>
          </div>

          <div className="pt-2">
            <Button
              type="submit"
              loading={saving}
              disabled={backendAvailability !== "online"}
              icon={<Save className="w-4 h-4" />}
            >
              Save Changes
            </Button>
          </div>
        </form>
      </Card>
    </div>
  );
}
