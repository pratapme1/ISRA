export function StatusPill({ label, tone }: { label: string; tone: "brand" | "success" | "warning" | "danger" | "muted" }) {
  const colorMap = {
    brand: "bg-brandSoft text-brand",
    success: "bg-successSoft text-success",
    warning: "bg-warningSoft text-warning",
    danger: "bg-dangerSoft text-danger",
    muted: "bg-surfaceInset text-textMuted",
  };
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold ${colorMap[tone]}`}>
      <span className={`size-1.5 rounded-full ${tone === "brand" ? "bg-brand" : tone === "success" ? "bg-success" : tone === "warning" ? "bg-warning" : tone === "danger" ? "bg-danger" : "bg-textFaint"}`} />
      {label}
    </span>
  );
}
