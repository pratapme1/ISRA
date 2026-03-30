import type { JobEvent, JobRecord } from "../types";

export function buildPhaseRail(job: JobRecord | null, events: JobEvent[], queueing = false) {
  const hasEvent = (...types: string[]) => events.some((event) => types.includes(event.event_type));
  const jobStatus = job?.status || "";
  const finalFailed = jobStatus === "failed" || events.some((event) => event.event_type === "job_completed" && event.status === "failed");
  const finalSucceeded =
    jobStatus === "succeeded" ||
    events.some((event) => event.event_type === "job_completed" && event.status === "succeeded");

  const executionStarted =
    jobStatus === "executing" ||
    finalFailed ||
    finalSucceeded ||
    hasEvent("execution_started", "step_started", "step_output", "step_completed", "execution_completed");
  const verificationStarted = finalSucceeded || hasEvent("verification_started", "verification_completed");
  const verificationFinished = finalSucceeded || hasEvent("verification_completed");
  const initiated =
    executionStarted ||
    verificationStarted ||
    finalFailed ||
    finalSucceeded ||
    hasEvent("job_claimed", "artifact_resolved", "policy_evaluated", "plan_ready");
  const queued = queueing || jobStatus === "pending" || hasEvent("job_queued") || Boolean(job);

  return [
    {
      key: "queued",
      label: "Queued",
      state: initiated || executionStarted || verificationStarted || finalFailed || finalSucceeded
        ? "done"
        : queued
          ? "active"
          : "pending",
    },
    {
      key: "initiated",
      label: "Initiated",
      state: executionStarted || verificationStarted || finalFailed || finalSucceeded
        ? "done"
        : initiated
          ? "active"
          : "pending",
    },
    {
      key: "execution",
      label: "Execution",
      state: finalFailed && executionStarted && !verificationFinished
        ? "failed"
        : verificationStarted || finalSucceeded || (finalFailed && verificationFinished)
          ? "done"
          : executionStarted || jobStatus === "executing"
            ? "active"
            : "pending",
    },
    {
      key: "verification",
      label: "Verification",
      state: finalFailed && verificationStarted && !verificationFinished
        ? "failed"
        : verificationFinished
          ? "done"
          : verificationStarted
            ? "active"
            : "pending",
    },
    {
      key: "finished",
      label: finalFailed ? "Failed" : "Success",
      state: finalFailed ? "failed" : finalSucceeded ? "done" : "pending",
    },
  ] as const;
}

export function getLatestMatchingEvent(events: JobEvent[], predicate: (event: JobEvent) => boolean) {
  for (let index = events.length - 1; index >= 0; index -= 1) {
    const candidate = events[index];
    if (predicate(candidate)) return candidate;
  }
  return null;
}

export function buildExecutionProgress(job: JobRecord | null, events: JobEvent[], queueing = false) {
  const phases = buildPhaseRail(job, events, queueing);
  const failed = phases.some((phase) => phase.state === "failed");
  const activePhase = phases.find((phase) => phase.state === "active") || null;
  const completedCount = phases.filter((phase) => phase.state === "done").length;
  const totalSteps = phases.length - 1;
  const percent = failed
    ? Math.max(25, Math.round((completedCount / phases.length) * 100))
    : activePhase
      ? Math.min(92, Math.round((completedCount / totalSteps) * 100))
      : job?.status === "succeeded"
        ? 100
        : 0;
  const commandEvent = getLatestMatchingEvent(events, (event) => Boolean(event.command));
  const statusEvent = getLatestMatchingEvent(events, (event) => event.event_type !== "step_output");
  const latestOutputLines = events
    .filter((event) => event.event_type === "step_output" && Boolean(event.line))
    .slice(-3)
    .map((event) => String(event.line));
  const latestError = getLatestMatchingEvent(
    events,
    (event) => event.level === "error" || Boolean(event.stderr),
  );

  let badgeLabel = "Installed";
  let badgeTone: "brand" | "success" | "warning" | "danger" = "success";
  let phaseLabel = "Ready";

  if (failed) {
    badgeLabel = "Failed";
    badgeTone = "danger";
    phaseLabel = "Failed";
  } else if (job?.status === "succeeded") {
    badgeLabel = "Succeeded";
    badgeTone = "success";
    phaseLabel = "Success";
  } else if (activePhase) {
    badgeLabel = activePhase.label;
    badgeTone = activePhase.key === "queued" ? "warning" : "brand";
    phaseLabel = activePhase.label;
  } else if (job?.status === "executing") {
    badgeLabel = "Execution";
    badgeTone = "brand";
    phaseLabel = "Execution";
  } else if (queueing || job?.status === "pending") {
    badgeLabel = "Queued";
    badgeTone = "warning";
    phaseLabel = "Queued";
  }

  return {
    phases,
    percent,
    badgeLabel,
    badgeTone,
    phaseLabel,
    headline:
      latestError?.message ||
      latestError?.stderr ||
      statusEvent?.message ||
      (job?.status === "succeeded"
        ? "Removal completed and verification passed."
        : job?.status === "executing"
          ? "Removal is currently executing on the agent."
        : queueing || job?.status === "pending"
          ? "Waiting for the agent to claim this removal."
          : "No execution updates yet."),
    command: commandEvent?.command || null,
    outputPreview: latestOutputLines,
    latestError: latestError?.stderr || latestError?.message || null,
  };
}
