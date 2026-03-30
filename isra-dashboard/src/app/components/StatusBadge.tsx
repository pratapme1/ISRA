import { StatusPill } from "./StatusPill";

export function StatusBadge({ status }: { status: string }) {
  if (status === "succeeded") return <StatusPill label="Succeeded" tone="success" />;
  if (status === "failed") return <StatusPill label="Failed" tone="danger" />;
  if (status === "executing") return <StatusPill label="Executing" tone="brand" />;
  if (status === "pending") return <StatusPill label="Queued" tone="warning" />;
  return <StatusPill label={status} tone="muted" />;
}
