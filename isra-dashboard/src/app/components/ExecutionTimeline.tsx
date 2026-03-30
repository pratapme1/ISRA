"use client";

import { LoaderCircle, TerminalSquare } from "lucide-react";
import { useMemo, useState } from "react";
import { buildExecutionProgress } from "../lib/progress";
import type { JobEvent, JobRecord } from "../types";
import { useJobEvents } from "../hooks/useJobEvents";
import { StatusPill } from "./StatusPill";
import { EmptyInlineState } from "./EmptyState";

export function ExecutionTimeline({
  job,
  title,
  emptyMessage,
  events: providedEvents,
  streaming: providedStreaming,
  progress: providedProgress,
}: {
  job: JobRecord | null;
  title: string;
  emptyMessage: string;
  events?: JobEvent[];
  streaming?: boolean;
  progress?: ReturnType<typeof buildExecutionProgress>;
}) {
  const liveState = useJobEvents(job, Boolean(job) && !providedEvents);
  const events = providedEvents || liveState.events;
  const streaming = providedStreaming ?? liveState.streaming;
  const progress = useMemo(
    () => providedProgress || buildExecutionProgress(job, events),
    [events, job, providedProgress],
  );
  const [showRawOutput, setShowRawOutput] = useState(false);
  const rawLines = useMemo(() => {
    return events
      .flatMap((event) => {
        if (event.line) return [event.line];
        if (event.stderr) return String(event.stderr).split("\n").filter(Boolean);
        if (event.stdout) return String(event.stdout).split("\n").filter(Boolean);
        if (
          event.message &&
          [
            "job_queued",
            "job_claimed",
            "execution_started",
            "verification_started",
            "verification_completed",
            "job_completed",
          ].includes(event.event_type)
        ) {
          return [event.message];
        }
        return [];
      })
      .filter(Boolean)
      .slice(-24);
  }, [events]);

  return (
    <div className="surface-muted rounded-[24px] p-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.22em] text-textFaint">{title}</p>
          <h5 className="mt-2 text-lg font-semibold">{job ? job.artifact_name : "No active session"}</h5>
        </div>
        {job ? (
          <div className="flex items-center gap-2">
            {streaming && (
              <span className="inline-flex items-center gap-2 rounded-full bg-brandSoft px-3 py-1 text-xs font-medium text-brand">
                <LoaderCircle className="size-3 animate-spin" />
                Live stream
              </span>
            )}
            <StatusPill label={progress.badgeLabel} tone={progress.badgeTone} />
          </div>
        ) : null}
      </div>

      {!job ? (
        <div className="mt-4">
          <EmptyInlineState title="No execution session" description={emptyMessage} />
        </div>
      ) : (
        <div className="mt-4 rounded-[20px] border border-border bg-surfaceInset p-4">
          <div className="rounded-[22px] border border-border bg-surface p-4">
            <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
              <div>
                <p className="text-sm font-medium">{progress.phaseLabel}</p>
                <p className="mt-1 text-sm text-muted">{progress.headline}</p>
              </div>
              <div className="text-sm font-medium text-textMuted">{progress.percent}%</div>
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
                style={{ width: `${Math.max(progress.percent, 8)}%` }}
              />
            </div>

            <div className="mt-4 grid gap-2 sm:grid-cols-5">
              {progress.phases.map((phase) => (
                <div key={phase.key} className="space-y-2">
                  <div
                    className={`h-2 rounded-full ${
                      phase.state === "failed"
                        ? "bg-danger"
                        : phase.state === "done"
                          ? "bg-success"
                          : phase.state === "active"
                            ? "bg-brand"
                            : "bg-surfaceInset"
                    }`}
                  />
                  <p className="text-xs text-textMuted">{phase.label}</p>
                </div>
              ))}
            </div>

            {progress.command && (
              <div className="mt-4 rounded-xl bg-slate-950 px-3 py-2 font-mono text-xs text-emerald-300">
                <span className="mr-2 text-slate-500">$</span>
                {progress.command}
              </div>
            )}

            {events.length === 0 && (
              <div className="mt-4 rounded-xl bg-surfaceInset px-3 py-3 text-sm text-muted">
                {streaming
                  ? "Connected to the live stream. Waiting for the first execution event..."
                  : emptyMessage}
              </div>
            )}

            {progress.outputPreview.length > 0 && (
              <pre className="mt-3 overflow-x-auto rounded-xl bg-slate-950 px-3 py-2 text-xs whitespace-pre-wrap text-slate-100">
                {progress.outputPreview.join("\n")}
              </pre>
            )}

            {progress.latestError && (
              <div className="mt-3 rounded-xl bg-dangerSoft px-3 py-2 text-sm text-danger">
                {progress.latestError}
              </div>
            )}
          </div>

          {rawLines.length > 0 && (
            <div className="mt-4">
              <button
                type="button"
                onClick={() => setShowRawOutput((current) => !current)}
                className="surface-muted inline-flex items-center gap-2 rounded-2xl px-4 py-2 text-sm font-medium text-textMuted hover:text-foreground"
              >
                <TerminalSquare className="size-4" />
                {showRawOutput ? "Hide raw output" : "Show raw output"}
              </button>

              {showRawOutput && (
                <pre className="mt-3 max-h-64 overflow-auto rounded-2xl bg-slate-950 px-4 py-3 text-xs whitespace-pre-wrap text-slate-100">
                  {rawLines.join("\n")}
                </pre>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
