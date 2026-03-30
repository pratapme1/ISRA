"use client";

import { ChevronDown, ChevronRight } from "lucide-react";
import { useMemo } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { formatDate } from "../lib/utils";
import type { EndpointRecord, JobRecord } from "../types";
import { Chip } from "./Chip";
import { EmptyState } from "./EmptyState";
import { ExecutionTimeline } from "./ExecutionTimeline";
import { StatusBadge } from "./StatusBadge";

export function LogsView({
  jobs,
  endpointsById,
  expandedLogs,
  setExpandedLogs,
}: {
  jobs: JobRecord[];
  endpointsById: Map<string, EndpointRecord>;
  expandedLogs: string[];
  setExpandedLogs: (value: string[] | ((current: string[]) => string[])) => void;
}) {
  const expandedSet = useMemo(() => new Set(expandedLogs), [expandedLogs]);

  return (
    <div className="space-y-6">
      <div>
        <p className="text-xs font-semibold uppercase tracking-[0.24em] text-textFaint">Logs</p>
        <h3 className="mt-2 text-2xl font-semibold md:text-3xl">Removal history</h3>
      </div>
      {jobs.length === 0 ? (
        <EmptyState
          title="No removal sessions recorded"
          description="Once removals run, their timelines and verification output will appear here."
        />
      ) : (
        <div className="space-y-4">
          {jobs.map((job) => {
            const expanded = expandedSet.has(job.id);
            return (
              <div key={job.id} className="surface-card rounded-[28px] p-5 md:p-6">
                <div className="flex flex-col gap-4">
                  <div className="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
                    <div className="space-y-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <h4 className="text-lg font-semibold">{job.artifact_name}</h4>
                        <StatusBadge status={job.status} />
                      </div>
                      <p className="text-sm text-muted">
                        {endpointsById.get(job.endpoint_id)?.hostname || job.endpoint_id} · issued by {job.issuer}
                      </p>
                      <div className="flex flex-wrap gap-2 text-xs text-textFaint">
                        <Chip label={`Created ${formatDate(job.created_at)}`} />
                        {job.completed_at && <Chip label={`Completed ${formatDate(job.completed_at)}`} />}
                        {job.result_summary && <Chip label={job.result_summary} />}
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() =>
                        setExpandedLogs((current) =>
                          current.includes(job.id)
                            ? current.filter((value) => value !== job.id)
                            : [...current, job.id],
                        )
                      }
                      className="surface-muted inline-flex items-center gap-2 rounded-2xl px-4 py-2 text-sm font-medium text-textMuted hover:text-foreground"
                    >
                      {expanded ? <ChevronDown className="size-4" /> : <ChevronRight className="size-4" />}
                      Timeline
                    </button>
                  </div>

                  <AnimatePresence initial={false}>
                    {expanded && (
                      <motion.div
                        initial={{ opacity: 0, height: 0 }}
                        animate={{ opacity: 1, height: "auto" }}
                        exit={{ opacity: 0, height: 0 }}
                        className="overflow-hidden"
                      >
                        <ExecutionTimeline
                          key={job.id}
                          job={job}
                          title="Execution timeline"
                          emptyMessage="No event details are available for this session yet."
                        />
                      </motion.div>
                    )}
                  </AnimatePresence>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
