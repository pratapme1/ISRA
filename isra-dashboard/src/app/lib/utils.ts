import type { InventoryItem, JobRecord } from "../types";

export const CONTROL_API_BASE = "/api/control";
export const KNOWN_INSTALL_TYPES = new Set([
  "apt_package",
  "rpm_package",
  "pacman_package",
  "snap_package",
  "flatpak_app",
  "cargo_package",
  "portable_binary",
  "desktop_gui_app",
  "pip_package",
  "npm_package",
]);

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
  const labels: Record<string, string> = {
    apt_package: "APT package",
    rpm_package: "RPM package",
    pacman_package: "Pacman package",
    snap_package: "Snap app",
    flatpak_app: "Flatpak app",
    cargo_package: "Cargo tool",
    portable_binary: "Portable binary",
    desktop_gui_app: "Desktop entry",
    pip_package: "Python package",
    npm_package: "Node package",
  };
  if (installType && labels[installType]) return labels[installType];
  return (installType || "unknown")
    .replace(/_/g, " ")
    .replace(" package", "")
    .replace(" app", "")
    .replace(/\b\w/g, (value) => value.toUpperCase());
}

export function normalizePublisher(publisher?: string | null) {
  if (!publisher) return null;
  const trimmed = publisher.trim();
  if (!trimmed || trimmed.toLowerCase() === "unknown") return null;
  return trimmed;
}

export function compactPublisher(publisher?: string | null) {
  const normalized = normalizePublisher(publisher);
  if (!normalized) return null;

  const withoutEmail = normalized.replace(/\s*<[^>]+>/g, "").trim();
  const withoutParens = withoutEmail.replace(/\s*\([^)]*\)\s*$/g, "").trim();
  const cleaned = withoutParens.replace(/\*+/g, "").trim();

  return cleaned || normalized;
}

export function formatScopeLabel(item: Pick<InventoryItem, "install_scope" | "owner_user">) {
  const scope = (item.install_scope || "").toLowerCase();
  if (scope === "user") return "User";
  if (scope === "system") return "System";
  if ((item.owner_user || "").toLowerCase() === "root") return "System";
  return "Unknown";
}

export function formatOwnerLabel(item: Pick<InventoryItem, "install_scope" | "owner_user">) {
  const owner = item.owner_user?.trim();
  if (owner) return owner === "root" ? "root" : owner;
  if ((item.install_scope || "").toLowerCase() === "system") return "root";
  return "Not captured";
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

export function formatDateCompact(value?: string | null) {
  if (!value) return "Unknown";
  try {
    return new Date(value).toLocaleString([], {
      dateStyle: "short",
      timeStyle: "short",
    });
  } catch {
    return value;
  }
}

export function formatDateOnly(value?: string | null) {
  if (!value) return "Not captured";
  try {
    return new Date(value).toLocaleDateString();
  } catch {
    return value;
  }
}
