"use client";

import { ChevronDown, ChevronRight, Package2 } from "lucide-react";
import { useMemo } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { buildExecutionProgress } from "../lib/progress";
import { formatBytes, formatInstallType } from "../lib/utils";
import type { InventoryCard, InventoryItem, JobRecord } from "../types";
import { useJobEvents } from "../hooks/useJobEvents";
import { Chip } from "./Chip";
import { EmptyInlineState } from "./EmptyState";
import { ExecutionTimeline } from "./ExecutionTimeline";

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
  const statusTone =
    progress.badgeTone === "danger"
      ? { label: progress.badgeLabel, className: "bg-dangerSoft text-danger" }
      : progress.badgeTone === "warning"
        ? { label: progress.badgeLabel, className: "bg-warningSoft text-warning" }
        : progress.badgeTone === "brand"
          ? { label: progress.badgeLabel, className: "bg-brandSoft text-brand" }
          : { label: progress.badgeLabel, className: "bg-successSoft text-success" };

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
              <div className="flex size-12 items-center justify-center rounded-2xl bg-brandSoft text-brand">
                <Package2 className="size-5" />
              </div>
              <div className="min-w-0 space-y-2">
                <div className="flex flex-wrap items-center gap-2">
                  <h4 className="truncate text-xl font-semibold">{card.parent.name}</h4>
                  <span className={`rounded-full px-3 py-1 text-xs font-medium ${statusTone.className}`}>
                    {statusTone.label}
                  </span>
                </div>
                <p className="text-sm text-muted">
                  {formatInstallType(card.parent.install_type)} · {card.parent.publisher || "Unknown publisher"} ·{" "}
                  {card.endpoint?.hostname || "Unknown endpoint"}
                </p>
                <div className="flex flex-wrap gap-2 text-xs text-textFaint">
                  <Chip label={`${card.children.length} linked item${card.children.length === 1 ? "" : "s"}`} />
                  <Chip label={formatBytes(card.totalSizeBytes)} />
                  {card.parent.version && <Chip label={`v${card.parent.version}`} />}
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
                <div className="grid gap-4 pt-2 xl:grid-cols-[0.95fr_1.05fr]">
                  <div className="surface-muted rounded-[24px] p-4">
                    <div className="flex items-center justify-between gap-3">
                      <div>
                        <p className="text-xs font-semibold uppercase tracking-[0.22em] text-textFaint">Linked items</p>
                        <h5 className="mt-2 text-lg font-semibold">Children</h5>
                      </div>
                      <div className="rounded-2xl bg-surfaceInset px-3 py-2 text-sm text-textMuted">
                        {card.children.length} items
                      </div>
                    </div>
                    <div className="mt-4 space-y-3">
                      {card.children.length === 0 && (
                        <EmptyInlineState
                          title="No linked child items"
                          description="This app is currently represented as a single removable parent package."
                        />
                      )}
                      {card.children.map((child: InventoryItem) => (
                        <div key={child.artifact_id} className="rounded-2xl border border-border bg-surface px-4 py-3">
                          <div className="flex items-center justify-between gap-3">
                            <div>
                              <p className="font-medium">{child.name}</p>
                              <p className="text-sm text-muted">
                                {formatInstallType(child.install_type)} · {child.version || "no version"}
                              </p>
                            </div>
                            <span className="text-xs text-textFaint">{formatBytes(child.size_bytes)}</span>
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
