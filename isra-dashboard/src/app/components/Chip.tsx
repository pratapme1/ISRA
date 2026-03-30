export function Chip({ label }: { label: string }) {
  return (
    <span className="inline-flex items-center rounded-full bg-surfaceInset px-2.5 py-0.5 text-xs font-medium text-textMuted">
      {label}
    </span>
  );
}
