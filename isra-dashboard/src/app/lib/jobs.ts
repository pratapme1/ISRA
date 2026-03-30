import type { JobRecord } from "../types";

const MAX_VISIBLE_JOBS = 200;

function jobTimestamp(job: JobRecord) {
  return new Date(job.updated_at || job.completed_at || job.started_at || job.created_at || 0).getTime();
}

export function mergeJobs(current: JobRecord[], incoming: JobRecord[]) {
  const byId = new Map<string, JobRecord>();

  for (const job of current) {
    byId.set(job.id, job);
  }

  for (const job of incoming) {
    const existing = byId.get(job.id);
    byId.set(job.id, existing ? { ...existing, ...job } : job);
  }

  return [...byId.values()]
    .sort((left, right) => jobTimestamp(right) - jobTimestamp(left))
    .slice(0, MAX_VISIBLE_JOBS);
}
