import React, { useState } from "react";
import { LogOut, Save, ShieldCheck } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, CardHeader } from "../components/ui/Card";
import { Input } from "../components/ui/Input";
import { useAuth, useToast } from "../hooks/useAuth";
import { authApi } from "../services/auth";
import { formatDateTime } from "../utils/format";

export function SettingsPage() {
  const { user, updateUser, logout } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState(user?.full_name || "");
  const [institution, setInstitution] = useState(user?.institution || "");
  const [researchFocus, setResearchFocus] = useState(user?.research_focus || "");
  const [preferredLanguage, setPreferredLanguage] = useState(user?.preferred_language || "en-IN");
  const [saving, setSaving] = useState(false);

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      const updated = await authApi.updateProfile({
        full_name: fullName.trim(),
        institution: institution.trim(),
        research_focus: researchFocus.trim(),
        preferred_language: preferredLanguage,
      });
      updateUser(updated);
      showToast("Profile preferences saved.", "success");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Failed to save profile.", "error");
    } finally {
      setSaving(false);
    }
  }

  function handleLogout() {
    logout();
    navigate("/");
  }

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h1 className="font-serif text-2xl sm:text-3xl font-semibold text-ink">
          Settings
        </h1>
        <p className="text-sm text-ink-secondary mt-1">
          Manage your researcher profile, preferred Indic language, and active session.
        </p>
      </div>

      <Card>
        <CardHeader
          title="Researcher Profile"
          subtitle="Used to personalize your workspace defaults"
        />
        <form onSubmit={handleSave} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Input
              label="Full Name"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              required
            />
            <Input
              label="Email Address"
              value={user?.email || ""}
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
            <Button type="submit" loading={saving} icon={<Save className="w-4 h-4" />}>
              Save Changes
            </Button>
          </div>
        </form>
      </Card>

      <Card>
        <CardHeader
          title="Session & Security"
          subtitle="JWT-authenticated workspace session"
        />
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="space-y-1 text-xs text-ink-secondary">
            <div className="flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-brand-700" />
              <span className="font-medium text-ink">Authenticated Session Active</span>
              <Badge tone="brand">{user?.is_admin ? "Admin" : "Researcher"}</Badge>
            </div>
            <p className="text-ink-muted">
              Account created {user?.created_at ? formatDateTime(user.created_at) : ""}
            </p>
          </div>

          <Button
            variant="outline"
            onClick={handleLogout}
            icon={<LogOut className="w-4 h-4" />}
          >
            Sign Out
          </Button>
        </div>
      </Card>
    </div>
  );
}
