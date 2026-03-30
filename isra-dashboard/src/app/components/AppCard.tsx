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

function SummaryMetric({ label, value }: { label: string; value: string }) {
  return (
    <div className="min-w-[110px] border-l border-border pl-4 first:min-w-[96px] first:border-l-0 first:pl-0">
      <p className="text-[10px] font-semibold uppercase tracking-[0.22em] text-textFaint">{label}</p>
      <p className="mt-1 text-sm font-semibold text-foreground md:text-[15px]">{value}</p>
    </div>
  );
}

function DetailField({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-start justify-between gap-4 border-b border-border py-3 last:border-b-0 last:pb-0 first:pt-0">
      <dt className="text-[11px] font-semibold uppercase tracking-[0.2em] text-textFaint">{label}</dt>
      <dd className="max-w-[55%] text-right text-sm font-medium leading-6 text-foreground">{value}</dd>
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
    { label: "Size", value: formatBytes(card.totalSizeBytes) },
    { label: "Seen", value: formatDateCompact(card.parent.last_seen_at) },
  ];
  const summaryStateCopy =
    queueing || ["pending", "executing"].includes(job?.status || "")
      ? `${progress.phaseLabel} · ${progress.headline}`
      : `Installed ${formatDateOnly(card.parent.install_date)} · ${relatedCount} related record${relatedCount === 1 ? "" : "s"}`;
  const leftPanelStyle = {
    background:
      "radial-gradient(circle at top left, var(--brand-soft), transparent 38%), linear-gradient(180deg, var(--surface-strong) 0%, var(--surface-muted) 100%)",
  };
  const rightPanelStyle = {
    background:
      "linear-gradient(180deg, var(--surface) 0%, var(--surface-muted) 100%)",
  };

  return (
    <div
      style={{
        contentVisibility: expanded ? "visible" : "auto",
        containIntrinsicSize: "0 220px",
      }}
    >
      <motion.div className="surface-card-strong rounded-[32px] p-4 md:p-5">
        <div className="flex flex-col gap-4">
          <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_280px]">
            <div className="overflow-hidden rounded-[28px] border border-border px-5 py-5 md:px-6 md:py-6" style={leftPanelStyle}>
              <div className="flex min-w-0 items-start gap-4">
                <div
                  className="flex size-12 shrink-0 items-center justify-center rounded-[18px] border border-border text-brand shadow-[0_18px_30px_rgba(15,111,255,0.12)]"
                  style={{ background: "linear-gradient(180deg, var(--surface-strong) 0%, var(--surface) 100%)" }}
                >
                  <Package2 className="size-5" />
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <h4 className="truncate text-xl font-semibold tracking-[-0.03em] md:text-[1.6rem]">{card.parent.name}</h4>
                    <StatusPill label={progress.badgeLabel} tone={progress.badgeTone} />
                    <StatusPill label={scopeLabel} tone={scopeTone} />
                  </div>
                  <div className="mt-2 flex flex-wrap items-center gap-2.5 text-sm">
                    <span className="inline-flex items-center rounded-full border border-border bg-surface px-3 py-1 font-medium text-textMuted">
                      {installSource}
                    </span>
                    {publisher && <span className="font-medium text-textMuted">{publisher}</span>}
                  </div>
                  <div className="mt-5 flex flex-wrap gap-x-5 gap-y-3">
                    {topMetrics.map((metric) => (
                      <SummaryMetric key={metric.label} label={metric.label} value={metric.value} />
                    ))}
                  </div>
                  <div className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-2 text-sm text-muted">
                    <span>Installed {formatDateOnly(card.parent.install_date)}</span>
                    <span>{relatedCount} related record{relatedCount === 1 ? "" : "s"}</span>
                    {expanded && card.endpoint?.hostname && <span>Endpoint {card.endpoint.hostname}</span>}
                  </div>
                  <p className="mt-4 text-sm leading-6 text-muted">{summaryStateCopy}</p>
                </div>
              </div>
            </div>

            <div className="surface-muted flex flex-col justify-between rounded-[28px] p-5 md:p-6" style={rightPanelStyle}>
              <div>
                <p className="text-[10px] font-semibold uppercase tracking-[0.24em] text-textFaint">Current state</p>
                <div className="mt-3 flex flex-wrap gap-2">
                  <StatusPill label={progress.badgeLabel} tone={progress.badgeTone} />
                  <StatusPill label={scopeLabel} tone={scopeTone} />
                </div>
                <p className="mt-4 text-base font-semibold tracking-[-0.02em] text-foreground">
                  {queueing || ["pending", "executing"].includes(job?.status || "") ? progress.phaseLabel : "Ready for action"}
                </p>
                <p className="mt-2 text-sm leading-6 text-muted">
                  {queueing || ["pending", "executing"].includes(job?.status || "")
                    ? progress.headline
                    : "Review details, linked records, and ownership before removing this software."}
                </p>
              </div>

              <div className="mt-5 flex flex-wrap gap-2 xl:flex-col xl:items-stretch">
                <button
                  type="button"
                  onClick={onUninstall}
                  disabled={queueing || ["pending", "executing"].includes(job?.status || "")}
                  className={`rounded-[18px] px-4 py-3 text-sm font-semibold transition ${
                    queueing || ["pending", "executing"].includes(job?.status || "")
                      ? "cursor-wait bg-brandSoft text-brand"
                      : "bg-brand text-white shadow-[0_18px_32px_rgba(15,111,255,0.24)] hover:brightness-105"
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
                  className="inline-flex items-center justify-center gap-2 rounded-[18px] border border-border bg-surface px-4 py-3 text-sm font-semibold text-textMuted transition hover:text-foreground"
                >
                  {expanded ? <ChevronDown className="size-4" /> : <ChevronRight className="size-4" />}
                  {expanded ? "Collapse details" : "Details"}
                </button>
              </div>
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
                <div className="grid gap-4 pt-2 xl:grid-cols-[minmax(0,1.2fr)_minmax(320px,0.88fr)]">
                  <div className="surface-muted rounded-[28px] p-5 md:p-6">
                    <div className="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
                      <div>
                        <p className="text-xs font-semibold uppercase tracking-[0.24em] text-textFaint">App details</p>
                        <h5 className="mt-2 text-2xl font-semibold tracking-[-0.03em] text-foreground">Overview</h5>
                        <p className="mt-2 max-w-2xl text-sm leading-6 text-muted">
                          Primary install record with grouped related traces for the same app. The summary stays minimal
                          above; this section is where the technical inventory details live.
                        </p>
                      </div>
                      <div className="inline-flex items-center rounded-full border border-border bg-surface px-3 py-2 text-sm font-medium text-textMuted">
                        {relatedCount + 1} records tracked
                      </div>
                    </div>

                    <div className="mt-6 grid gap-4 lg:grid-cols-2">
                      <div className="rounded-[24px] border border-border bg-surface p-5">
                        <p className="text-[11px] font-semibold uppercase tracking-[0.22em] text-textFaint">Identity</p>
                        <dl className="mt-4">
                          {detailFields.slice(0, 6).map((field) => (
                            <DetailField key={field.label} label={field.label} value={field.value} />
                          ))}
                        </dl>
                      </div>
                      <div className="rounded-[24px] border border-border bg-surface p-5">
                        <p className="text-[11px] font-semibold uppercase tracking-[0.22em] text-textFaint">Inventory details</p>
                        <dl className="mt-4">
                          {detailFields.slice(6).map((field) => (
                            <DetailField key={field.label} label={field.label} value={field.value} />
                          ))}
                        </dl>
                      </div>
                    </div>
                    {rawPublisher && rawPublisher !== publisher && (
                      <p className="mt-4 text-sm leading-6 text-muted">
                        Raw package publisher metadata was normalized for readability.
                      </p>
                    )}

                    <div className="mt-6 space-y-3">
                      <div>
                        <p className="text-xs font-semibold uppercase tracking-[0.24em] text-textFaint">Related install traces</p>
                        <p className="mt-2 text-sm leading-6 text-muted">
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
                        <div key={child.artifact_id} className="rounded-[22px] border border-border bg-surface px-4 py-4">
                          <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
                            <div className="min-w-0">
                              <div className="flex flex-wrap items-center gap-2">
                                <p className="font-medium text-foreground">{child.name}</p>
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

                  <div className="space-y-4">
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
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </motion.div>
    </div>
  );
}
