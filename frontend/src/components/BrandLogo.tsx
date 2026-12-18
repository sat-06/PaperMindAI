import { BookOpenCheck } from "lucide-react";
import { Link } from "react-router-dom";

export function BrandLogo({ to = "/" }: { to?: string }) {
  return (
    <Link to={to} className="inline-flex items-center gap-2.5 group">
      <div className="w-8 h-8 rounded-lg bg-brand-700 text-white flex items-center justify-center shadow-soft group-hover:bg-brand-800 transition-colors">
        <BookOpenCheck className="w-4 h-4" />
      </div>
      <div className="flex flex-col leading-none">
        <span className="text-sm font-bold tracking-tight text-ink">
          IndicResearchMind
        </span>
        <span className="text-[10px] font-medium text-ink-muted tracking-wide uppercase mt-0.5">
          Academic Workspace
        </span>
      </div>
    </Link>
  );
}
