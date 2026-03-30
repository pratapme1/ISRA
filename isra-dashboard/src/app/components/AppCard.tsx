"use client";

import { ChevronDown, ChevronRight, Package2 } from "lucide-react";
import { useMemo } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { buildExecutionProgress } from "../lib/progress";
import {
  compactPublisher,
  formatBytes,
  formatDate,
  formatDateCompact,
  formatDateOnly,
  formatInstallType,
  formatOwnerLabel,
  formatScopeLabel,
  normalizePublisher,
} from "../lib/utils";
import type { InventoryCard, InventoryItem, JobRecord } from "../types";
import { useJobEvents } from "../hooks/useJobEvents";
import { EmptyInlineState } from "./EmptyState";
import { ExecutionTimeline } from "./ExecutionTimeline";
import { StatusPill } from "./StatusPill";

function MetricField({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl border border-border bg-surface px-3 py-3">
      <p className="text-[10px] font-semibold uppercase tracking-[0.18em] text-textFaint">{label}</p>
      <p className="mt-1 text-sm font-semibold text-foreground">{value}</p>
    </div>
  );
}

function DetailField({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl border border-border bg-surface px-4 py-3">
      <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-textFaint">{label}</p>
      <p className="mt-2 text-sm font-medium text-foreground">{value}</p>
    </div>
  );
}

function relatedItemKind(child: InventoryItem) {
  if (!child.owner_artifact_id) return "Alternate install source";
  if (child.install_type === "desktop_gui_app") return "Desktop entry";
  if (child.install_type === "portable_binary") return "Binary";
  if (child.artifact_role === "component") return "Component";
  return "Related record";
}

export function AppCard({
  card,
  job,
  queueing,
  expanded,
  onToggle,
  onUninstall,
}: {
  card: InventoryCard;
  job: JobRecord | null;
  queueing: boolean;
  expanded: boolean;
  onToggle: () => void;
  onUninstall: () => void;
}) {
  const enableLiveState = Boolean(job) && (expanded || queueing || ["pending", "executing"].includes(job?.status || ""));
  const { events, streaming } = useJobEvents(job, enableLiveState);
  const progress = useMemo(() => buildExecutionProgress(job, events, queueing), [events, job, queueing]);
  const publisher = compactPublisher(card.parent.publisher);
  const rawPublisher = normalizePublisher(card.parent.publisher);
  const scopeLabel = formatScopeLabel(card.parent);
  const ownerLabel = formatOwnerLabel(card.parent);
  const scopeTone = scopeLabel === "User" ? "brand" : scopeLabel === "Unknown" ? "warning" : "muted";
  const installSource = formatInstallType(card.parent.install_type);
  const relatedItems = card.children;
  const relatedCount = relatedItems.length;
  const packageName = card.parent.normalized_name || card.parent.name;
  const detailFields = [
    { label: "App name", value: card.parent.name },
    { label: "Package or app id", value: packageName },
    { label: "Publisher", value: publisher || "Not captured" },
    { label: "Install source", value: installSource },
    { label: "Scope", value: scopeLabel },
    { label: "Owner", value: ownerLabel },
    { label: "Installed", value: formatDateOnly(card.parent.install_date) },
    { label: "Last seen in inventory", value: formatDate(card.parent.last_seen_at) },
    { label: "Version", value: card.parent.version || "Not captured" },
    { label: "Footprint", value: formatBytes(card.totalSizeBytes) },
    { label: "Last used", value: "Not available yet" },
    { label: "Related records", value: `${relatedCount} additional item${relatedCount === 1 ? "" : "s"}` },
  ];
  const topMetrics = [
    { label: "Version", value: card.parent.version || "Not captured" },
    { label: "Footprint", value: formatBytes(card.totalSizeBytes) },
    { label: "Last seen", value: formatDateCompact(card.parent.last_seen_at) },
  ];

  return (
    <div
      style={{
        contentVisibility: expanded ? "visible" : "auto",
        containIntrinsicSize: "0 220px",
      }}
    >
      <motion.div className="surface-card-strong rounded-[32px] p-5 md:p-6">
        <div className="flex flex-col gap-4">
          <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
            <div className="flex min-w-0 items-start gap-4">
              <div className="flex size-11 shrink-0 items-center justify-center rounded-2xl bg-brandSoft text-brand">
                <Package2 className="size-5" />
              </div>
              <div className="min-w-0 space-y-3">
                <div className="flex flex-wrap items-center gap-2">
                  <h4 className="truncate text-lg font-semibold md:text-xl">{card.parent.name}</h4>
                  <StatusPill label={progress.badgeLabel} tone={progress.badgeTone} />
                  <StatusPill label={scopeLabel} tone={scopeTone} />
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <StatusPill label={installSource} tone="muted" />
                  {publisher && <span className="text-sm text-muted">{publisher}</span>}
                </div>
                <div className="grid gap-2 sm:grid-cols-3">
                  {topMetrics.map((metric) => (
                    <MetricField key={metric.label} label={metric.label} value={metric.value} />
                  ))}
                </div>
                <div className="flex flex-wrap items-center gap-3 text-sm text-muted">
                  <span>Installed {formatDateOnly(card.parent.install_date)}</span>
                  <span>{relatedCount} related record{relatedCount === 1 ? "" : "s"}</span>
                  {expanded && card.endpoint?.hostname && <span>Endpoint {card.endpoint.hostname}</span>}
                </div>
                {(queueing || job) && (
                  <p className="text-sm text-muted">
                    {progress.phaseLabel} · {progress.headline}
                  </p>
                )}
              </div>
            </div>
            <div className="flex w-full shrink-0 flex-wrap items-center gap-2 lg:w-auto lg:justify-end">
              <button
                type="button"
                onClick={onUninstall}
                disabled={queueing || ["pending", "executing"].includes(job?.status || "")}
                className={`rounded-2xl px-4 py-2 text-sm font-medium transition ${
                  queueing || ["pending", "executing"].includes(job?.status || "")
                    ? "cursor-wait bg-brandSoft text-brand"
                    : "bg-brand text-white shadow-[0_16px_30px_rgba(15,111,255,0.26)] hover:brightness-105"
                }`}
              >
                {queueing
                  ? "Queuing…"
                  : job?.status === "pending"
                    ? "Queued"
                    : job?.status === "executing"
                      ? "Removing…"
                      : "Uninstall"}
              </button>
              <button
                type="button"
                onClick={onToggle}
                className="surface-muted inline-flex items-center gap-2 rounded-2xl px-4 py-2 text-sm font-medium text-textMuted hover:text-foreground"
              >
                {expanded ? <ChevronDown className="size-4" /> : <ChevronRight className="size-4" />}
                Details
              </button>
            </div>
          </div>

          <AnimatePresence initial={false}>
            {expanded && (
              <motion.div
                key="details"
                initial={{ opacity: 0, height: 0 }}
                animate={{ opacity: 1, height: "auto" }}
                exit={{ opacity: 0, height: 0 }}
                transition={{ duration: 0.18, ease: "easeOut" }}
                className="overflow-hidden"
              >
                <div className="space-y-4 pt-2">
                  <div className="surface-muted rounded-[24px] p-4 md:p-5">
                    <div className="flex items-center justify-between gap-3">
                      <div>
                        <p className="text-xs font-semibold uppercase tracking-[0.22em] text-textFaint">App details</p>
                        <h5 className="mt-2 text-lg font-semibold">App overview</h5>
                        <p className="mt-2 text-sm text-muted">
                          Primary install record with grouped related traces for the same app.
                        </p>
                      </div>
                      <div className="rounded-2xl bg-surfaceInset px-3 py-2 text-sm text-textMuted">
                        {relatedCount + 1} records
                      </div>
                    </div>
                    <div className="mt-4 grid gap-3 md:grid-cols-2 xl:grid-cols-3">
                      {detailFields.map((field) => (
                        <DetailField key={field.label} label={field.label} value={field.value} />
                      ))}
                    </div>
                    {rawPublisher && rawPublisher !== publisher && (
                      <p className="mt-3 text-sm text-muted">
                        Raw package publisher metadata was normalized for readability.
                      </p>
                    )}

                    <div className="mt-5 space-y-3">
                      <div>
                        <p className="text-xs font-semibold uppercase tracking-[0.22em] text-textFaint">Related install traces</p>
                        <p className="mt-2 text-sm text-muted">
                          Alternate installs, launchers, and supporting records grouped under this app.
                        </p>
                      </div>

                      {relatedItems.length === 0 && (
                        <EmptyInlineState
                          title="No related records"
                          description="Only the primary install record is currently known for this app."
                        />
                      )}

                      {relatedItems.map((child: InventoryItem) => (
                        <div key={child.artifact_id} className="rounded-2xl border border-border bg-surface px-4 py-3">
                          <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
                            <div className="min-w-0">
                              <div className="flex flex-wrap items-center gap-2">
                                <p className="font-medium">{child.name}</p>
                                <StatusPill label={relatedItemKind(child)} tone={!child.owner_artifact_id ? "brand" : "muted"} />
                              </div>
                              <p className="mt-1 text-sm text-muted">
                                {formatInstallType(child.install_type)} · {child.version || "No version captured"}
                              </p>
                            </div>
                            <div className="text-right text-sm text-textMuted">
                              <p>{formatBytes(child.size_bytes)}</p>
                              <p className="mt-1">{formatDateOnly(child.install_date)}</p>
                            </div>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>

                  <ExecutionTimeline
                    key={job?.id || "empty"}
                    job={job}
                    title="Removal session"
                    emptyMessage="Queue an uninstall to stream the execution timeline here."
                    events={events}
                    streaming={streaming}
                    progress={progress}
                  />
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </motion.div>
    </div>
  );
}
