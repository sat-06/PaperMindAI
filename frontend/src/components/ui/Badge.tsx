import React from "react";

type Tone = "neutral" | "brand" | "success" | "warning" | "danger";

const toneMap: Record<Tone, string> = {
  neutral: "bg-zinc-100 text-zinc-700 border-zinc-200",
  brand: "bg-brand-50 text-brand-800 border-brand-200",
  success: "bg-emerald-50 text-emerald-800 border-emerald-200",
  warning: "bg-amberwarm-50 text-amberwarm-700 border-amber-200",
  danger: "bg-red-50 text-red-700 border-red-200",
};

export function Badge({
  children,
  tone = "neutral",
  className = "",
}: {
  children: React.ReactNode;
  tone?: Tone;
  className?: string;
}) {
  return (
    <span
      className={`inline-flex items-center gap-1 px-2 py-0.5 text-xs font-medium rounded-md border ${toneMap[tone]} ${className}`}
    >
      {children}
    </span>
  );
}

export function StatusBadge({ status }: { status: string }) {
  const normalized = status.toLowerCase();
  const tone: Tone =
    normalized === "completed"
      ? "success"
      : normalized === "processing" || normalized === "pending" || normalized === "queued"
      ? "warning"
      : normalized === "failed"
      ? "danger"
      : "neutral";
  return <Badge tone={tone}>{status}</Badge>;
}
