export function Skeleton({ className = "h-4 w-full" }: { className?: string }) {
  return <div className={`animate-pulse bg-zinc-200/70 rounded-lg ${className}`} />;
}

export function CardSkeleton() {
  return (
    <div className="bg-white border border-zinc-200/80 rounded-xl p-5 space-y-3">
      <Skeleton className="h-4 w-1/3" />
      <Skeleton className="h-7 w-1/2" />
      <Skeleton className="h-3 w-2/3" />
    </div>
  );
}
