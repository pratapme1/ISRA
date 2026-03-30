export function SkeletonCard() {
  return (
    <div className="surface-card-strong animate-pulse rounded-[32px] p-5 md:p-6">
      <div className="flex items-start gap-4">
        <div className="size-12 shrink-0 rounded-2xl bg-surfaceInset" />
        <div className="min-w-0 flex-1 space-y-3">
          <div className="h-5 w-40 rounded-full bg-surfaceInset" />
          <div className="h-3 w-56 rounded-full bg-surfaceInset" />
          <div className="flex gap-2 pt-1">
            <div className="h-5 w-20 rounded-full bg-surfaceInset" />
            <div className="h-5 w-16 rounded-full bg-surfaceInset" />
          </div>
        </div>
        <div className="h-9 w-24 shrink-0 rounded-2xl bg-surfaceInset" />
      </div>
    </div>
  );
}

export function SkeletonGrid({ count = 6 }: { count?: number }) {
  return (
    <div className="grid gap-4 xl:grid-cols-2">
      {Array.from({ length: count }, (_, i) => (
        <SkeletonCard key={i} />
      ))}
    </div>
  );
}
