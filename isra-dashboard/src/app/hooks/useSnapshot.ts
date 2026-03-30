"use client";

import { startTransition, useEffect, useRef, useState } from "react";
import { fetchControlJson } from "../lib/utils";
import type { ControlPlaneSnapshot, EndpointRecord, InventoryItem, WorkerScanStatus } from "../types";

const BASE_POLL_MS = 5_000;
const ACTIVE_JOB_POLL_MS = 2_000;

export function useSnapshot({
  activeJobCount = 0,
  onSnapshot,
}: {
  activeJobCount?: number;
  onSnapshot?: (snapshot: ControlPlaneSnapshot) => void;
} = {}) {
  const [inventory, setInventory] = useState<InventoryItem[]>([]);
  const [endpoints, setEndpoints] = useState<EndpointRecord[]>([]);
  const [workers, setWorkers] = useState<WorkerScanStatus[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refreshRef = useRef<(() => Promise<ControlPlaneSnapshot | null>) | null>(null);
  const refreshPromiseRef = useRef<Promise<ControlPlaneSnapshot | null> | null>(null);
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const activeRef = useRef(true);
  // Keep a stable ref to onSnapshot so we don't re-run the effect when it changes
  const onSnapshotRef = useRef(onSnapshot);
  onSnapshotRef.current = onSnapshot;
  // Keep active job count in a ref so the polling interval reads the latest value
  const activeJobCountRef = useRef(activeJobCount);
  activeJobCountRef.current = activeJobCount;

  useEffect(() => {
    activeRef.current = true;

    const fetchData = async (showSpinner: boolean): Promise<ControlPlaneSnapshot | null> => {
      if (refreshPromiseRef.current) return refreshPromiseRef.current;
      if (showSpinner) setLoading(true);

      const request = (async () => {
        try {
          const snapshot = await fetchControlJson<ControlPlaneSnapshot>(`/snapshot?_=${Date.now()}`);
          if (!activeRef.current) return null;
          startTransition(() => {
            setInventory(snapshot.artifacts || []);
            setEndpoints(snapshot.endpoints || []);
            setWorkers(snapshot.workers || []);
            setLoading(false);
            setError(null);
          });
          onSnapshotRef.current?.(snapshot);
          return snapshot;
        } catch (err) {
          if (activeRef.current) {
            setLoading(false);
            setError(err instanceof Error ? err.message : "Failed to load inventory data. Retrying…");
          }
          return null;
        } finally {
          refreshPromiseRef.current = null;
        }
      })();

      refreshPromiseRef.current = request;
      return request;
    };

    const schedulePolling = () => {
      if (intervalRef.current) clearInterval(intervalRef.current);
      const ms = activeJobCountRef.current > 0 ? ACTIVE_JOB_POLL_MS : BASE_POLL_MS;
      intervalRef.current = setInterval(async () => {
        if (document.visibilityState === "hidden") return;
        await fetchData(false);
        // Re-schedule with updated active count after each tick
        schedulePolling();
      }, ms);
    };

    refreshRef.current = () => fetchData(false);

    fetchData(true).then((result) => {
      if (result && activeRef.current) schedulePolling();
    });

    const onVisibilityChange = () => {
      if (document.visibilityState === "visible") {
        void fetchData(false);
      }
    };
    document.addEventListener("visibilitychange", onVisibilityChange);

    return () => {
      activeRef.current = false;
      refreshRef.current = null;
      refreshPromiseRef.current = null;
      if (intervalRef.current) clearInterval(intervalRef.current);
      document.removeEventListener("visibilitychange", onVisibilityChange);
    };
  }, []);

  return { inventory, endpoints, workers, loading, error, refreshRef };
}
