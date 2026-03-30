import type { JobEvent, JobRecord } from "../types";

export function mergeEvents(current: JobEvent[], incoming: JobEvent[]) {
  const bySeq = new Map<number, JobEvent>();
  for (const event of current) {
    bySeq.set(event.seq, event);
  }
  for (const event of incoming) {
    bySeq.set(event.seq, event);
  }
  return [...bySeq.values()].sort((left, right) => left.seq - right.seq);
}

export function parsePersistedEvents(job: JobRecord | null) {
  if (!job?.log_output) return [];
  try {
    const parsed = JSON.parse(job.log_output);
    if (Array.isArray(parsed?.events)) {
      return parsed.events
        .map((event: JobEvent, index: number) => ({
          ...event,
          seq: Number(event.seq || index + 1),
          event_type: event.event_type || "info",
        }))
        .sort((left: JobEvent, right: JobEvent) => left.seq - right.seq);
    }
  } catch {
    return [];
  }
  return [];
}

export function isOptimisticJob(job: JobRecord | null) {
  return Boolean(job?.id?.startsWith("optimistic-"));
}

export function buildOptimisticEvents(job: JobRecord | null) {
  if (!job) return [];
  return [
    {
      seq: 1,
      event_type: "job_queued",
      title: "Queuing",
      message: "Removal request sent. Waiting for the agent to claim the job.",
      level: "info",
      timestamp: job.updated_at || job.created_at,
    } satisfies JobEvent,
  ];
}
