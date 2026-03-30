"use client";

import { useEffect, useMemo, useState } from "react";
import { mergeEvents, parsePersistedEvents, isOptimisticJob, buildOptimisticEvents } from "../lib/events";
import { fetchControlJson } from "../lib/utils";
import type { JobEvent, JobRecord } from "../types";

const MAX_RECONNECT_ATTEMPTS = 5;
const RECONNECT_BASE_MS = 1_000;
const RECONNECT_MAX_MS = 30_000;

export function useJobEvents(job: JobRecord | null, enabled: boolean) {
  const [loadedEvents, setLoadedEvents] = useState<JobEvent[]>([]);
  const jobId = job?.id;
  const jobStatus = job?.status;
  const jobUpdatedAt = job?.updated_at;
  const optimistic = isOptimisticJob(job);

  const persistedEvents = useMemo(
    () => (optimistic ? buildOptimisticEvents(job) : parsePersistedEvents(job)),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [job, optimistic],
  );

  // One-shot load of persisted/completed events
  useEffect(() => {
    if (!jobId || !enabled || optimistic) return;
    let cancelled = false;

    const load = async () => {
      try {
        const response = await fetchControlJson<{ events: JobEvent[] }>(`/jobs/${jobId}/events`);
        if (!cancelled) {
          setLoadedEvents((current) => mergeEvents(current, response.events || []));
        }
      } catch (error) {
        console.error("Failed to load job events", error);
      }
    };

    void load();
    return () => { cancelled = true; };
  }, [enabled, jobId, jobUpdatedAt, optimistic]);

  // Reconnecting EventSource for live streaming while job is active
  useEffect(() => {
    if (!jobId || !enabled || optimistic || !["pending", "executing"].includes(jobStatus || "")) return;

    let cancelled = false;
    let attempts = 0;
    let timeoutId: ReturnType<typeof setTimeout> | null = null;
    let source: EventSource | null = null;

    const connect = () => {
      if (cancelled) return;
      source = new EventSource(`/api/control/jobs/${jobId}/events?stream=1`);

      source.onmessage = (message) => {
        attempts = 0; // reset backoff on success
        try {
          const event = JSON.parse(message.data) as JobEvent;
          setLoadedEvents((current) => mergeEvents(current, [event]));
        } catch (error) {
          console.error("Failed to parse streamed event", error);
        }
      };

      source.onerror = () => {
        source?.close();
        source = null;
        if (cancelled) return;
        attempts += 1;
        if (attempts >= MAX_RECONNECT_ATTEMPTS) return; // give up silently after 5 failures
        const delay = Math.min(RECONNECT_BASE_MS * 2 ** (attempts - 1), RECONNECT_MAX_MS);
        timeoutId = setTimeout(connect, delay);
      };
    };

    connect();

    return () => {
      cancelled = true;
      source?.close();
      if (timeoutId) clearTimeout(timeoutId);
    };
  }, [enabled, jobId, jobStatus, optimistic]);

  return {
    events: useMemo(() => mergeEvents(persistedEvents, loadedEvents), [loadedEvents, persistedEvents]),
    streaming: Boolean(jobId && enabled && !optimistic && ["pending", "executing"].includes(jobStatus || "")),
  };
}
