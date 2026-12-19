import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import {
  Compass,
  FileDown,
  FileSearch,
  FileText,
  GitCompare,
  Headphones,
  Languages,
  LayoutDashboard,
  Library,
  Loader2,
  Menu,
  MessageSquareQuote,
  RefreshCw,
  Settings,
  Sparkles,
  Wifi,
  WifiOff,
  X,
} from "lucide-react";
import { BrandLogo } from "../components/BrandLogo";
import { Badge } from "../components/ui/Badge";
import { useAuth } from "../hooks/useAuth";

const NAV_ITEMS = [
  { to: "/dashboard", label: "Overview", icon: LayoutDashboard, end: true },
  { to: "/dashboard/library", label: "Research Library", icon: Library },
  { to: "/dashboard/assistant", label: "AI Research Assistant", icon: MessageSquareQuote },
  { to: "/dashboard/summaries", label: "Summarization", icon: FileText },
  { to: "/dashboard/comparison", label: "Paper Comparison", icon: GitCompare },
  { to: "/dashboard/research-gaps", label: "Research Gap Analysis", icon: Compass },
  { to: "/dashboard/search", label: "Semantic Search", icon: FileSearch },
  { to: "/dashboard/translation", label: "Translation", icon: Languages },
  { to: "/dashboard/audio", label: "Audio Summaries", icon: Headphones },
  { to: "/dashboard/reports", label: "Reports", icon: FileDown },
  { to: "/dashboard/settings", label: "Settings", icon: Settings },
];

export function DashboardLayout() {
  const {
    visitorId,
    appMode,
    setAppMode,
    backendAvailability,
    backendStatus,
    checkBackendHealth,
    ensureLiveWorkspace,
  } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);

  const isWaking =
    backendAvailability === "waking" ||
    backendAvailability === "slow" ||
    backendAvailability === "checking";

  const statusBadge =
    backendAvailability === "online" ? (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-emerald-50 text-emerald-800 border border-emerald-200">
        <Wifi className="w-3.5 h-3.5" />
        Live AI Online
      </span>
    ) : isWaking ? (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-amber-50 text-amber-800 border border-amber-200">
        <Loader2 className="w-3.5 h-3.5 animate-spin" />
        {backendStatus.message ||
          (backendAvailability === "checking"
            ? "Checking backend..."
            : "Waking up backend...")}
      </span>
    ) : (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-zinc-100 text-zinc-700 border border-zinc-200">
        <WifiOff className="w-3.5 h-3.5 text-zinc-500" />
        Backend temporarily unavailable
      </span>
    );

  const SidebarContent = (
    <div className="flex flex-col h-full">
      <div className="h-16 px-5 flex items-center justify-between border-b border-zinc-200/70">
        <BrandLogo to="/" />
        <button
          className="lg:hidden p-1.5 text-zinc-500 hover:text-ink rounded-lg"
          onClick={() => setMobileOpen(false)}
          aria-label="Close sidebar"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              onClick={() => setMobileOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                  isActive
                    ? "bg-brand-50 text-brand-800 border border-brand-200/80"
                    : "text-ink-secondary hover:text-ink hover:bg-zinc-100/80 border border-transparent"
                }`
              }
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span className="truncate">{item.label}</span>
            </NavLink>
          );
        })}
      </nav>

      <div className="p-3 border-t border-zinc-200/70">
        <div className="px-3 py-2.5 rounded-xl bg-zinc-50 border border-zinc-200/70 space-y-1">
          <div className="flex items-center justify-between gap-2">
            <p className="text-xs font-semibold text-ink">Anonymous Visitor</p>
            <Badge tone={appMode === "live" ? "success" : "brand"}>
              {appMode === "live" ? "Live" : "Demo"}
            </Badge>
          </div>
          <p className="text-[11px] font-mono text-ink-muted truncate" title={visitorId}>
            ID: {visitorId.slice(0, 8)}...{visitorId.slice(-4)}
          </p>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-canvas flex">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:block w-64 shrink-0 bg-white border-r border-zinc-200/80 sticky top-0 h-screen">
        {SidebarContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden flex">
          <div
            className="fixed inset-0 bg-zinc-950/30"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative w-72 max-w-[85vw] bg-white h-full shadow-card z-10">
            {SidebarContent}
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="lg:hidden h-14 px-4 bg-white border-b border-zinc-200/80 flex items-center justify-between sticky top-0 z-20">
          <button
            onClick={() => setMobileOpen(true)}
            className="p-2 -ml-2 text-ink-secondary hover:text-ink rounded-lg"
            aria-label="Open navigation"
          >
            <Menu className="w-5 h-5" />
          </button>
          <BrandLogo to="/dashboard" />
          <div className="w-8" />
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto">
          {/* Public Demo / Live Mode & Backend Availability Bar */}
          <div className="mb-6 rounded-xl border border-zinc-200/80 bg-white px-4 py-3 shadow-soft flex flex-col md:flex-row md:items-center md:justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2.5">
              <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-brand-50 text-brand-800 border border-brand-200">
                <Sparkles className="w-3.5 h-3.5" />
                {appMode === "demo"
                  ? "Public Demo Mode (Sample Data)"
                  : "Live AI Processing Mode"}
              </span>
              {statusBadge}
              {appMode === "demo" && (
                <span className="text-xs text-ink-muted">
                  Viewing bundled sample research papers & analytics — no login required.
                </span>
              )}
              {appMode === "live" && backendAvailability === "unavailable" && (
                <span className="text-xs text-amber-800">
                  Live AI processing is temporarily unavailable while backend sleeps.
                </span>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-2 shrink-0">
              {backendAvailability === "unavailable" && (
                <button
                  type="button"
                  onClick={() => checkBackendHealth(true)}
                  className="inline-flex items-center gap-1.5 h-8 px-3 rounded-lg border border-zinc-200 bg-white text-xs font-medium text-ink hover:bg-zinc-50 transition-colors"
                >
                  <RefreshCw className="w-3.5 h-3.5" />
                  Wake Backend
                </button>
              )}

              {appMode === "demo" ? (
                <button
                  type="button"
                  onClick={() => {
                    if (backendAvailability === "online") {
                      setAppMode("live");
                    } else {
                      ensureLiveWorkspace();
                    }
                  }}
                  className="inline-flex items-center gap-1.5 h-8 px-3 rounded-lg bg-brand-700 text-white text-xs font-medium hover:bg-brand-800 transition-colors"
                >
                  {backendAvailability === "online"
                    ? "Switch to Live Workspace"
                    : "Connect Live AI"}
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => setAppMode("demo")}
                  className="inline-flex items-center gap-1.5 h-8 px-3 rounded-lg border border-zinc-200 bg-white text-xs font-medium text-ink-secondary hover:bg-zinc-50 transition-colors"
                >
                  View Demo Samples
                </button>
              )}
            </div>
          </div>

          <Outlet />
        </main>
      </div>
    </div>
  );
}
