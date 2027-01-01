import type { GeneratedReport } from "../types";

export type ReportOrder = "newest" | "oldest" | "title";

export function sortReports(reports: readonly GeneratedReport[], order: ReportOrder) {
  const collator = new Intl.Collator("en", { sensitivity: "base", numeric: true });
  return [...reports].sort((a, b) => {
    if (order === "title") {
      const left = a.title?.trim() || "";
      const right = b.title?.trim() || "";
      if (!left !== !right) return left ? -1 : 1;
      const byTitle = collator.compare(left, right);
      if (byTitle) return byTitle;
    }
    const left = Date.parse(a.created_at);
    const right = Date.parse(b.created_at);
    if (Number.isNaN(left) !== Number.isNaN(right)) return Number.isNaN(left) ? 1 : -1;
    return (order === "oldest" ? left - right : right - left) || String(a.id).localeCompare(String(b.id), "en");
  });
}
