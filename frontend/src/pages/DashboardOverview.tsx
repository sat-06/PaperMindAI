import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  ArrowUpRight,
  BookOpen,
  CheckCircle2,
  Clock,
  FileText,
  GitCompare,
  MessageSquareQuote,
  UploadCloud,
} from "lucide-react";
import {
  Bar,
  BarChart,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Badge, StatusBadge } from "../components/ui/Badge";
import { Card, CardHeader } from "../components/ui/Card";
import { EmptyState } from "../components/ui/EmptyState";
import { CardSkeleton } from "../components/ui/Skeleton";
import { DEMO_DASHBOARD_STATS } from "../data/demoData";
import { useAuth, useToast } from "../hooks/useAuth";
import { dashboardApi } from "../services/reports";
import type { DashboardStats } from "../types";
import { formatDateTime } from "../utils/format";

const CHART_COLORS = ["#0F766E", "#0D9488", "#B45309", "#DC2626", "#52525B"];

export function DashboardOverview() {
  const { appMode, backendAvailability, setAppMode, ensureLiveWorkspace } = useAuth();
  const { showToast } = useToast();
  const [liveStats, setLiveStats] = useState<DashboardStats | null>(null);
  const [loadingLive, setLoadingLive] = useState(false);

  useEffect(() => {
    if (appMode !== "live" || backendAvailability !== "online") {
      return;
    }
    let active = true;
    setLoadingLive(true);
    dashboardApi
      .stats()
      .then((data) => {
        if (active) setLiveStats(data);
      })
      .catch((err) => {
        if (active) {
          showToast(
            err instanceof Error ? err.message : "Failed to load live dashboard stats.",
            "error"
          );
        }
      })
      .finally(() => {
        if (active) setLoadingLive(false);
      });
    return () => {
      active = false;
    };
  }, [appMode, backendAvailability, showToast]);

  const isDemoView = appMode === "demo" || (liveStats === null && backendAvailability !== "online");
  const stats: DashboardStats | null = isDemoView ? DEMO_DASHBOARD_STATS : liveStats;

  if (appMode === "live" && loadingLive && !stats) {
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <CardSkeleton />
          <CardSkeleton />
          <CardSkeleton />
          <CardSkeleton />
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <CardSkeleton />
          <CardSkeleton />
        </div>
      </div>
    );
  }

  const statCards = [
    {
      label: isDemoView ? "Sample Papers" : "Total Papers",
      value: stats?.total_papers ?? 0,
      sub: `${stats?.total_chunks ?? 0} ${isDemoView ? "sample" : "indexed"} passages`,
      icon: BookOpen,
      tone: "text-brand-700 bg-brand-50",
    },
    {
      label: isDemoView ? "Sample Processed" : "Processed Papers",
      value: stats?.processed_papers ?? 0,
      sub: isDemoView ? "Bundled demo corpus" : "Ready for RAG & search",
      icon: CheckCircle2,
      tone: "text-emerald-700 bg-emerald-50",
    },
    {
      label: "Pending / Processing",
      value: stats?.pending_papers ?? 0,
      sub: `${stats?.failed_papers ?? 0} failed`,
      icon: Clock,
      tone: "text-amberwarm-700 bg-amberwarm-50",
    },
    {
      label: isDemoView ? "Sample Conversations" : "Conversations",
      value: stats?.total_conversations ?? 0,
      sub: `${stats?.total_summaries ?? 0} summaries • ${stats?.total_reports ?? 0} reports`,
      icon: MessageSquareQuote,
      tone: "text-zinc-700 bg-zinc-100",
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="font-serif text-2xl sm:text-3xl font-semibold text-ink">
              Research Workspace Overview
            </h1>
            <Badge tone={isDemoView ? "brand" : "success"}>
              {isDemoView ? "Sample / Demo Data" : "Live Visitor History"}
            </Badge>
          </div>
          <p className="text-sm text-ink-secondary mt-1">
            {isDemoView
              ? "Exploring bundled sample papers, analytics, and synthesis artifacts. Sample metrics are separate from live visitor uploads."
              : "Live overview of your isolated browser visitor library, vector index coverage, and AI synthesis history."}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link
            to="/dashboard/library"
            onClick={() => {
              if (backendAvailability === "online" && appMode === "demo") {
                setAppMode("live");
              }
            }}
            className="inline-flex items-center gap-1.5 h-9 px-4 rounded-lg bg-brand-700 text-white text-sm font-medium hover:bg-brand-800 transition-colors"
          >
            <UploadCloud className="w-4 h-4" />
            Upload Paper
          </Link>
          <Link
            to="/dashboard/assistant"
            className="inline-flex items-center gap-1.5 h-9 px-4 rounded-lg bg-white border border-zinc-200 text-ink text-sm font-medium hover:bg-zinc-50 transition-colors"
          >
            Ask Assistant
          </Link>
        </div>
      </div>

      {appMode === "live" && backendAvailability !== "online" && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900 flex flex-wrap items-center justify-between gap-3">
          <span>
            Live AI backend is currently {backendAvailability === "unavailable" ? "unavailable" : "waking up"}. Showing bundled sample overview so you can keep exploring.
          </span>
          <button
            type="button"
            onClick={() => ensureLiveWorkspace()}
            className="font-semibold underline hover:text-amber-950"
          >
            Retry Live Sync
          </button>
        </div>
      )}

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {statCards.map((card) => {
          const Icon = card.icon;
          return (
            <Card key={card.label}>
              <div className="flex items-start justify-between">
                <div>
                  <p className="text-xs font-medium text-ink-muted">{card.label}</p>
                  <p className="text-2xl font-bold text-ink mt-1.5">{card.value}</p>
                  <p className="text-xs text-ink-secondary mt-1">{card.sub}</p>
                </div>
                <div className={`w-9 h-9 rounded-lg flex items-center justify-center ${card.tone}`}>
                  <Icon className="w-4 h-4" />
                </div>
              </div>
            </Card>
          );
        })}
      </div>

      {/* Quick Actions */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <Link
          to="/dashboard/summaries"
          className="p-4 rounded-xl bg-white border border-zinc-200/80 hover:border-brand-300 shadow-soft flex items-center justify-between group transition-colors"
        >
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-brand-50 text-brand-700 flex items-center justify-center">
              <FileText className="w-4 h-4" />
            </div>
            <div>
              <p className="text-sm font-semibold text-ink">Generate Summary</p>
              <p className="text-xs text-ink-muted">
                {stats?.total_summaries ?? 0} {isDemoView ? "sample" : "saved"}
              </p>
            </div>
          </div>
          <ArrowUpRight className="w-4 h-4 text-zinc-400 group-hover:text-brand-700" />
        </Link>

        <Link
          to="/dashboard/comparison"
          className="p-4 rounded-xl bg-white border border-zinc-200/80 hover:border-brand-300 shadow-soft flex items-center justify-between group transition-colors"
        >
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-brand-50 text-brand-700 flex items-center justify-center">
              <GitCompare className="w-4 h-4" />
            </div>
            <div>
              <p className="text-sm font-semibold text-ink">Compare Papers</p>
              <p className="text-xs text-ink-muted">
                {stats?.total_comparisons ?? 0} {isDemoView ? "sample" : "matrices"}
              </p>
            </div>
          </div>
          <ArrowUpRight className="w-4 h-4 text-zinc-400 group-hover:text-brand-700" />
        </Link>

        <Link
          to="/dashboard/research-gaps"
          className="p-4 rounded-xl bg-white border border-zinc-200/80 hover:border-brand-300 shadow-soft flex items-center justify-between group transition-colors"
        >
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-brand-50 text-brand-700 flex items-center justify-center">
              <Activity className="w-4 h-4" />
            </div>
            <div>
              <p className="text-sm font-semibold text-ink">Find Research Gaps</p>
              <p className="text-xs text-ink-muted">
                {stats?.total_gap_analyses ?? 0} {isDemoView ? "sample" : "analyses"}
              </p>
            </div>
          </div>
          <ArrowUpRight className="w-4 h-4 text-zinc-400 group-hover:text-brand-700" />
        </Link>
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader
            title={isDemoView ? "Sample Artifact Activity" : "Research Artifact Activity"}
            subtitle={
              isDemoView
                ? "Demonstration dataset breakdown (sample data)"
                : "Outputs created in your visitor workspace"
            }
          />
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={[
                  { name: "Papers", count: stats?.total_papers ?? 0 },
                  { name: "Summaries", count: stats?.total_summaries ?? 0 },
                  { name: "Comparisons", count: stats?.total_comparisons ?? 0 },
                  { name: "Gaps", count: stats?.total_gap_analyses ?? 0 },
                  { name: "Audio", count: stats?.total_audio_files ?? 0 },
                  { name: "Reports", count: stats?.total_reports ?? 0 },
                ]}
              >
                <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#52525B" }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#52525B" }} />
                <Tooltip
                  contentStyle={{
                    borderRadius: "10px",
                    border: "1px solid #E4E4E7",
                    fontSize: "12px",
                  }}
                />
                <Bar dataKey="count" fill="#0F766E" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <CardHeader
            title={isDemoView ? "Sample Library Status" : "Library Processing Status"}
            subtitle={
              isDemoView
                ? "Sample demonstration documents by state"
                : "Breakdown of uploaded documents by ingestion state"
            }
          />
          {stats && stats.papers_by_status.length > 0 ? (
            <div className="h-56 flex items-center">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={stats.papers_by_status}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="50%"
                    innerRadius={52}
                    outerRadius={80}
                    paddingAngle={3}
                  >
                    {stats.papers_by_status.map((_, idx) => (
                      <Cell key={idx} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{
                      borderRadius: "10px",
                      border: "1px solid #E4E4E7",
                      fontSize: "12px",
                    }}
                  />
                </PieChart>
              </ResponsiveContainer>
              <div className="space-y-2 pr-4 shrink-0">
                {stats.papers_by_status.map((item, idx) => (
                  <div key={item.name} className="flex items-center gap-2 text-xs">
                    <span
                      className="w-2.5 h-2.5 rounded-full shrink-0"
                      style={{ backgroundColor: CHART_COLORS[idx % CHART_COLORS.length] }}
                    />
                    <span className="text-ink-secondary">{item.name}:</span>
                    <span className="font-semibold text-ink">{item.value}</span>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <EmptyState
              icon={<BookOpen className="w-5 h-5" />}
              title="No papers uploaded yet"
              description="Upload your first PDF paper in the Research Library to view live status analytics."
            />
          )}
        </Card>
      </div>

      {/* Recent Uploads & Processing Jobs */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader
            title={isDemoView ? "Sample Research Papers" : "Recent Uploads"}
            subtitle={
              isDemoView
                ? "Demonstration papers available offline"
                : "Latest papers added to your visitor library"
            }
            action={
              <Link to="/dashboard/library" className="text-xs font-medium text-brand-700 hover:underline">
                View all
              </Link>
            }
          />
          {stats && stats.recent_uploads.length > 0 ? (
            <div className="divide-y divide-zinc-100">
              {stats.recent_uploads.map((item) => (
                <div key={item.id} className="py-3 flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-ink truncate">{item.title}</p>
                    <p className="text-xs text-ink-muted mt-0.5">
                      {item.page_count} pages • {item.chunk_count} chunks • {formatDateTime(item.created_at)}
                    </p>
                  </div>
                  <StatusBadge status={item.status} />
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-ink-muted py-4">No recent uploads in your live workspace.</p>
          )}
        </Card>

        <Card>
          <CardHeader
            title={isDemoView ? "Sample Processing Activity" : "Processing Activity"}
            subtitle={
              isDemoView
                ? "Example PDF extraction, OCR, and indexing jobs"
                : "Recent PDF extraction, OCR, and indexing jobs"
            }
          />
          {stats && stats.recent_jobs.length > 0 ? (
            <div className="divide-y divide-zinc-100">
              {stats.recent_jobs.map((job) => (
                <div key={job.id} className="py-3 flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-ink truncate">{job.paper_title}</p>
                    <p className="text-xs text-ink-muted mt-0.5">
                      {job.job_type.replace("_", " ")} • {job.progress_pct}% •{" "}
                      {formatDateTime(job.created_at)}
                    </p>
                  </div>
                  <StatusBadge status={job.status} />
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-ink-muted py-4">No processing jobs recorded yet.</p>
          )}
        </Card>
      </div>
    </div>
  );
}
