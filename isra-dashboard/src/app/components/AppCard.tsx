"use client";

import { ChevronDown, ChevronRight } from "lucide-react";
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
import { StatusPill } from "./StatusPill";

function SummaryMetric({ label, value }: { label: string; value: string }) {
  return (
    <div className="inline-flex items-baseline gap-2">
      <span className="text-base font-semibold tracking-[-0.02em] text-foreground">{label}</span>
      <span className="text-[15px] text-textMuted">{value}</span>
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

function buildStatusStream(events: ReturnType<typeof useJobEvents>["events"]) {
  const messages = events
    .map((event) => {
      const source = event.message || event.title || event.line || event.stdout || event.stderr || "";
      const normalized = String(source).replace(/\s+/g, " ").trim();
      if (!normalized) return null;
      return normalized.length > 140 ? `${normalized.slice(0, 137)}...` : normalized;
    })
    .filter((value): value is string => Boolean(value));

  return [...new Set(messages)].slice(-4);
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
  const isActive = queueing || ["pending", "executing"].includes(job?.status || "");
  const statusStream = useMemo(() => buildStatusStream(events), [events]);

  return (
    <div
      style={{
        contentVisibility: expanded ? "visible" : "auto",
        containIntrinsicSize: "0 220px",
      }}
    >
      <motion.div className="surface-card-strong rounded-[32px]">
        <div className="flex flex-col gap-4">
          <div className="px-6 py-6 md:px-7 md:py-7">
            <div className="flex flex-col gap-5 xl:flex-row xl:items-center xl:justify-between">
              <div className="min-w-0 flex-1">
                <h4 className="truncate text-[2rem] font-semibold tracking-[-0.04em] text-foreground md:text-[2.25rem]">
                  {card.parent.name}
                </h4>

                <p className="mt-3 text-[15px] leading-7 text-textMuted">
                  {installSource}
                  {publisher ? ` • ${publisher}` : ""}
                </p>

                <div className="mt-5 flex flex-wrap items-center gap-x-7 gap-y-2">
                  {topMetrics.map((metric) => (
                    <SummaryMetric key={metric.label} label={metric.label} value={metric.value} />
                  ))}
                </div>

                {isActive && (
                  <p className="mt-4 text-sm leading-6 text-muted">
                    {progress.phaseLabel} · {progress.headline}
                  </p>
                )}
              </div>

              <div className="flex w-full shrink-0 flex-col items-start gap-3 xl:w-auto xl:items-end">
                <div className="flex flex-wrap gap-2">
                  <StatusPill label={progress.badgeLabel} tone={progress.badgeTone} />
                  <StatusPill label={scopeLabel} tone={scopeTone} />
                </div>

                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={onUninstall}
                    disabled={isActive}
                    className={`rounded-[18px] px-5 py-3 text-sm font-semibold transition ${
                      isActive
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
                    className="inline-flex items-center justify-center gap-2 rounded-[18px] bg-surfaceMuted px-5 py-3 text-sm font-semibold text-textMuted transition hover:text-foreground"
                  >
                    {expanded ? <ChevronDown className="size-4" /> : <ChevronRight className="size-4" />}
                    Details
                  </button>
                </div>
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
                <div className="grid gap-4 border-t border-border px-5 pb-5 pt-5 md:px-6 md:pb-6 md:pt-6 xl:grid-cols-[minmax(0,1.2fr)_minmax(320px,0.88fr)]">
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

                  <div className="surface-muted rounded-[28px] p-5 md:p-6">
                    <div className="flex flex-col gap-4">
                      <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
                        <div>
                          <p className="text-xs font-semibold uppercase tracking-[0.24em] text-textFaint">Removal activity</p>
                          <h5 className="mt-2 text-2xl font-semibold tracking-[-0.03em] text-foreground">
                            {job ? progress.phaseLabel : "No active removal"}
                          </h5>
                          <p className="mt-2 text-sm leading-6 text-muted">
                            {job
                              ? progress.headline
                              : "This app is not currently being removed. Full execution logs and raw command output stay in the Logs tab."}
                          </p>
                        </div>
                        {job ? (
                          <div className="flex flex-wrap items-center gap-2">
                            {streaming && <StatusPill label="Live stream" tone="brand" />}
                            <StatusPill label={progress.badgeLabel} tone={progress.badgeTone} />
                          </div>
                        ) : null}
                      </div>

                      {!job ? (
                        <EmptyInlineState
                          title="No removal session"
                          description="Start an uninstall from this card and follow the full execution timeline in Logs."
                        />
                      ) : (
                        <div className="rounded-[24px] border border-border bg-surface p-5">
                          <div className="flex items-center justify-between gap-3">
                            <p className="text-sm font-medium text-foreground">Execution status</p>
                            <p className="text-sm font-semibold text-textMuted">{progress.percent}%</p>
                          </div>

                          <div className="mt-4 h-2 overflow-hidden rounded-full bg-surfaceInset">
                            <div
                              className={`h-full rounded-full transition-all duration-300 ${
                                progress.badgeTone === "danger"
                                  ? "bg-danger"
                                  : progress.badgeTone === "success"
                                    ? "bg-success"
                                    : "bg-brand"
                              }`}
                              style={{ width: `${Math.max(progress.percent, 10)}%` }}
                            />
                          </div>

                          <div className="mt-5 grid gap-2 sm:grid-cols-4">
                            {progress.phases.map((phase) => (
                              <div key={phase.key} className="rounded-[18px] border border-border bg-surfaceMuted px-3 py-3">
                                <div
                                  className={`h-1.5 rounded-full ${
                                    phase.state === "failed"
                                      ? "bg-danger"
                                      : phase.state === "done"
                                        ? "bg-success"
                                        : phase.state === "active"
                                          ? "bg-brand"
                                          : "bg-surfaceInset"
                                  }`}
                                />
                                <p className="mt-3 text-xs font-medium text-textMuted">{phase.label}</p>
                              </div>
                            ))}
                          </div>

                          <div className="mt-5 rounded-[20px] border border-border bg-surfaceMuted p-4">
                            <div className="flex items-center justify-between gap-3">
                              <p className="text-sm font-medium text-foreground">Status stream</p>
                              <p className="text-xs font-semibold uppercase tracking-[0.18em] text-textFaint">Logs tab for full output</p>
                            </div>
                            {statusStream.length > 0 ? (
                              <div className="mt-4 space-y-2">
                                {statusStream.map((line) => (
                                  <div key={line} className="rounded-2xl border border-border bg-surface px-4 py-3 text-sm leading-6 text-textMuted">
                                    {line}
                                  </div>
                                ))}
                              </div>
                            ) : (
                              <div className="mt-4 rounded-2xl border border-border bg-surface px-4 py-3 text-sm leading-6 text-muted">
                                {streaming
                                  ? "Connected to live status updates. Waiting for the next removal event..."
                                  : "No live status events are available for this session yet."}
                              </div>
                            )}
                          </div>
                        </div>
                      )}
                    </div>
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
