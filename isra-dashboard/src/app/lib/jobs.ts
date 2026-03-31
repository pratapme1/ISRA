import type { JobRecord } from "../types";

const MAX_VISIBLE_JOBS = 200;

function jobTimestamp(job: JobRecord) {
  return new Date(job.updated_at || job.completed_at || job.started_at || job.created_at || 0).getTime();
}

function isOptimisticJob(job: JobRecord) {
  return job.id.startsWith("optimistic-");
}

function jobsRepresentSameTask(left: JobRecord, right: JobRecord) {
  if (left.endpoint_id !== right.endpoint_id) return false;
  if (left.artifact_id && right.artifact_id) {
    return left.artifact_id === right.artifact_id;
  }
  return left.artifact_name === right.artifact_name;
}

export function mergeJobs(current: JobRecord[], incoming: JobRecord[]) {
  const byId = new Map<string, JobRecord>();

  for (const job of current) {
    byId.set(job.id, job);
  }

  for (const job of incoming) {
    if (!isOptimisticJob(job)) {
      for (const [jobId, existing] of byId.entries()) {
        if (!isOptimisticJob(existing)) continue;
        if (!jobsRepresentSameTask(existing, job)) continue;
        byId.delete(jobId);
      }
    }
    const existing = byId.get(job.id);
    byId.set(job.id, existing ? { ...existing, ...job } : job);
  }

  return [...byId.values()]
    .sort((left, right) => jobTimestamp(right) - jobTimestamp(left))
    .slice(0, MAX_VISIBLE_JOBS);
}
