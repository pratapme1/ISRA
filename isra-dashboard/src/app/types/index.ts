import { Package2, Server, TerminalSquare } from "lucide-react";

export type ThemeMode = "system" | "light" | "dark";
export type NavTab = "Apps" | "Fleet" | "Logs";
export type AppStatusFilter = "All" | "Active" | "Attention";
export type InventoryScopeFilter = "All installs" | "System" | "User" | "Root-owned" | "Unknown";
export type SortMode = "Name" | "Recent" | "Size";

export interface InventoryItem {
  id?: string;
  artifact_id: string;
  owner_artifact_id?: string | null;
  endpoint_id: string;
  name: string;
  normalized_name?: string | null;
  version?: string | null;
  publisher?: string | null;
  install_type?: string | null;
  artifact_role?: string | null;
  install_scope?: string | null;
  owner_user?: string | null;
  risk_level: string;
  size_bytes?: number | null;
  install_date?: string | null;
  last_seen_at?: string | null;
  status?: string | null;
}

export interface EndpointRecord {
  id: string;
  hostname: string;
  os_info?: string | null;
  status: string;
  artifact_count: number;
  created_at: string;
}

export interface JobRecord {
  id: string;
  endpoint_id: string;
  artifact_id?: string | null;
  artifact_name: string;
  issuer: string;
  status: string;
  created_at: string;
  started_at?: string | null;
  result_summary?: string | null;
  completed_at?: string | null;
  updated_at?: string | null;
  log_output?: string | null;
}

export interface JobEvent {
  task_id?: string;
  seq: number;
  event_type: string;
  timestamp?: string;
  title?: string;
  message?: string;
  level?: string;
  status?: string;
  result_summary?: string;
  step_id?: string;
  step_type?: string;
  step_status?: string;
  command?: string;
  stream?: string;
  line?: string;
  stdout?: string;
  stderr?: string;
  verification_status?: string;
  artifact_absent?: boolean;
  residuals_found?: string[];
}

export interface ControlPlaneSnapshot {
  artifacts: InventoryItem[];
  endpoints: EndpointRecord[];
  jobs: JobRecord[];
  workers: WorkerScanStatus[];
}

export interface InventoryCard {
  parent: InventoryItem;
  children: InventoryItem[];
  endpoint?: EndpointRecord;
  totalSizeBytes: number;
}

export interface WorkerScanStatus {
  endpoint_id: string;
  hostname: string;
  in_progress: boolean;
  last_sync_started_at?: string | null;
  last_sync_completed_at?: string | null;
  last_sync_status?: string | null;
  last_sync_artifact_count?: number | null;
  last_sync_error?: string | null;
  last_sync_requested_at?: string | null;
  sync_interval_seconds?: number;
}

export const NAV_ITEMS: Array<{ label: NavTab; icon: typeof Package2 }> = [
  { label: "Apps", icon: Package2 },
  { label: "Fleet", icon: Server },
  { label: "Logs", icon: TerminalSquare },
];
