import type { InventoryItem, JobRecord } from "../types";

export const CONTROL_API_BASE = "/api/control";

export async function fetchControlJson<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${CONTROL_API_BASE}${path}`, {
    cache: "no-store",
    ...options,
  });

  if (!response.ok) {
    throw new Error(await response.text());
  }

  return response.json();
}

export function inventoryTaskKey(item: Pick<InventoryItem, "endpoint_id" | "artifact_id" | "name">) {
  return `${item.endpoint_id}:${item.artifact_id || item.name}`;
}

export function taskStillAppliesToItem(item: Pick<InventoryItem, "last_seen_at">, job: JobRecord) {
  if (["pending", "executing"].includes(job.status)) return true;
  const completionTimestamp = job.completed_at || job.updated_at || job.created_at;
  if (!completionTimestamp || !item.last_seen_at) return true;
  return new Date(item.last_seen_at).getTime() <= new Date(completionTimestamp).getTime();
}

export function formatInstallType(installType?: string | null) {
  return (installType || "unknown")
    .replace(/_/g, " ")
    .replace(" package", "")
    .replace(" app", "")
    .replace(/\b\w/g, (value) => value.toUpperCase());
}

export function formatBytes(bytes?: number | null) {
  if (!bytes || bytes <= 0) return "Unknown";
  const units = ["B", "KB", "MB", "GB", "TB"];
  let value = bytes;
  let index = 0;
  while (value >= 1024 && index < units.length - 1) {
    value /= 1024;
    index += 1;
  }
  return `${value >= 10 || index === 0 ? value.toFixed(0) : value.toFixed(1)} ${units[index]}`;
}

export function formatDate(value?: string | null) {
  if (!value) return "Unknown";
  try {
    return new Date(value).toLocaleString();
  } catch {
    return value;
  }
}
