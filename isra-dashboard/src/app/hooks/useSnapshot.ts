"use client";

import { useEffect, useRef, useState } from "react";
import { fetchControlJson, KNOWN_INSTALL_TYPES } from "../lib/utils";
import type { ControlPlaneSnapshot, EndpointRecord, InventoryItem, WorkerScanStatus } from "../types";

const BASE_POLL_MS = 5_000;
const ACTIVE_JOB_POLL_MS = 2_000;
const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

function isUuidLike(value?: string | null) {
  return Boolean(value && UUID_RE.test(value));
}

function validateSnapshot(snapshot: ControlPlaneSnapshot) {
  const artifacts = Array.isArray(snapshot.artifacts) ? snapshot.artifacts : [];
  const endpoints = Array.isArray(snapshot.endpoints) ? snapshot.endpoints : [];
  const workers = Array.isArray(snapshot.workers) ? snapshot.workers : [];
  const jobs = Array.isArray(snapshot.jobs) ? snapshot.jobs : [];

  const invalidEndpoint = endpoints.find((endpoint) => endpoint?.id && !isUuidLike(endpoint.id));
  if (invalidEndpoint) {
    throw new Error(
      `Snapshot payload looks invalid. Endpoint id "${invalidEndpoint.id}" is not a control-plane UUID. The deployed dashboard may be serving stale or mocked data.`,
    );
  }

  const invalidArtifactEndpoint = artifacts.find((artifact) => artifact?.endpoint_id && !isUuidLike(artifact.endpoint_id));
  if (invalidArtifactEndpoint) {
    throw new Error(
      `Snapshot payload looks invalid. Artifact "${invalidArtifactEndpoint.name}" points at non-UUID endpoint "${invalidArtifactEndpoint.endpoint_id}".`,
    );
  }

  const invalidInstallType = artifacts.find(
    (artifact) => artifact?.install_type && !KNOWN_INSTALL_TYPES.has(artifact.install_type),
  );
  if (invalidInstallType) {
    throw new Error(
      `Snapshot payload looks invalid. Install type "${invalidInstallType.install_type}" is not recognized by this dashboard.`,
    );
  }

  return {
    artifacts,
    endpoints,
    workers,
    jobs,
  } satisfies ControlPlaneSnapshot;
}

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
          const rawSnapshot = await fetchControlJson<ControlPlaneSnapshot>(`/snapshot?_=${Date.now()}`);
          const snapshot = validateSnapshot(rawSnapshot);
          if (!activeRef.current) return null;
          setInventory(snapshot.artifacts);
          setEndpoints(snapshot.endpoints);
          setWorkers(snapshot.workers);
          setLoading(false);
          setError(null);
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
