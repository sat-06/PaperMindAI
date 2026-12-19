import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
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
  LogOut,
  Menu,
  MessageSquareQuote,
  Settings,
  X,
} from "lucide-react";
import { BrandLogo } from "../components/BrandLogo";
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
  const { user, logout, backendStatus } = useAuth();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  function handleLogout() {
    logout();
    navigate("/");
  }

  const SidebarContent = (
    <div className="flex flex-col h-full">
      <div className="h-16 px-5 flex items-center justify-between border-b border-zinc-200/70">
        <BrandLogo to="/dashboard" />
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
        <div className="px-3 py-2.5 rounded-xl bg-zinc-50 border border-zinc-200/70 mb-2">
          <p className="text-xs font-semibold text-ink truncate">{user?.full_name}</p>
          <p className="text-[11px] text-ink-muted truncate">{user?.email}</p>
        </div>
        <button
          onClick={handleLogout}
          className="w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm font-medium text-ink-secondary hover:text-red-700 hover:bg-red-50 transition-colors"
        >
          <LogOut className="w-4 h-4" />
          Sign Out
        </button>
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
          {(backendStatus.phase === "waking" || backendStatus.phase === "slow") && (
            <div className="mb-4 rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-900 flex items-center gap-2">
              <Loader2 className="w-3.5 h-3.5 animate-spin shrink-0" />
              <span>{backendStatus.message}</span>
            </div>
          )}
          <Outlet />
        </main>
      </div>
    </div>
  );
}
