"use client";

import { AlertTriangle } from "lucide-react";
import { AnimatePresence, motion } from "framer-motion";
import { startTransition, useCallback, useEffect, useMemo, useState } from "react";
import { fetchControlJson, formatScopeLabel, inventoryTaskKey, taskStillAppliesToItem } from "./lib/utils";
import { mergeJobs } from "./lib/jobs";
import type {
  AppStatusFilter,
  ControlPlaneSnapshot,
  InventoryCard,
  InventoryScopeFilter,
  InventoryItem,
  JobRecord,
  NavTab,
  SortMode,
} from "./types";
import { useTheme } from "./hooks/useTheme";
import { useSnapshot } from "./hooks/useSnapshot";
import { useSupabaseRealtime } from "./hooks/useSupabaseRealtime";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { Header } from "./components/Header";
import { Sidebar } from "./components/Sidebar";
import { AppsView } from "./components/AppsView";
import { FleetView } from "./components/FleetView";
import { LogsView } from "./components/LogsView";

const INSTALL_TYPE_PRIORITY: Record<string, number> = {
  snap_package: 0,
  flatpak_app: 0,
  apt_package: 1,
  rpm_package: 1,
  pacman_package: 1,
  cargo_package: 2,
  portable_binary: 3,
  desktop_gui_app: 4,
  pip_package: 5,
  npm_package: 5,
};

const ALL_ENDPOINTS = "all";

function inventoryGroupKey(item: InventoryItem) {
  return `${item.endpoint_id}:${(item.normalized_name || item.name).toLowerCase()}`;
}

function inventoryPriority(item: InventoryItem) {
  return INSTALL_TYPE_PRIORITY[item.install_type || ""] ?? 100;
}

function matchesScopeFilter(item: InventoryItem, scopeFilter: InventoryScopeFilter) {
  const scopeLabel = formatScopeLabel(item);
  if (scopeFilter === "All installs") return true;
  if (scopeFilter === "Root-owned") return (item.owner_user || "").toLowerCase() === "root";
  return scopeLabel === scopeFilter;
}

export default function Dashboard() {
  const [activeTab, setActiveTab] = useState<NavTab>("Apps");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [search, setSearch] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<AppStatusFilter>("All");
  const [scopeFilter, setScopeFilter] = useState<InventoryScopeFilter>("All installs");
  const [sortMode, setSortMode] = useState<SortMode>("Recent");
  const [selectedEndpointId, setSelectedEndpointId] = useState<string>(ALL_ENDPOINTS);
  const [queueingKeys, setQueueingKeys] = useState<string[]>([]);
  const [expandedCards, setExpandedCards] = useState<string[]>([]);
  const [expandedLogs, setExpandedLogs] = useState<string[]>([]);
  const [scanTriggering, setScanTriggering] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const { themeMode, setThemeMode } = useTheme();
  const queueingKeySet = useMemo(() => new Set(queueingKeys), [queueingKeys]);
  const normalizedSearchQuery = useMemo(() => searchQuery.trim().toLowerCase(), [searchQuery]);

  const [jobs, setJobs] = useState<JobRecord[]>([]);
  const upsertJob = (job: JobRecord) =>
    setJobs((current) => mergeJobs(current, [job]));

  const activeJobCount = useMemo(
    () => jobs.filter((job) => ["pending", "executing"].includes(job.status)).length + queueingKeys.length,
    [jobs, queueingKeys],
  );

  const { inventory, endpoints, workers, loading, error: snapshotError, refreshRef } = useSnapshot({
    activeJobCount,
    onSnapshot: (snapshot) => {
      setJobs((current) => mergeJobs(current, snapshot.jobs || []));
    },
  });

  useSupabaseRealtime((updated) => {
    upsertJob(updated);
  });

  const endpointById = useMemo(
    () => new Map(endpoints.map((endpoint) => [endpoint.id, endpoint])),
    [endpoints],
  );
  const workerByEndpointId = useMemo(
    () => new Map(workers.map((worker) => [worker.endpoint_id, worker])),
    [workers],
  );

  useEffect(() => {
    if (selectedEndpointId === ALL_ENDPOINTS) return;
    if (!endpointById.has(selectedEndpointId)) {
      setSelectedEndpointId(ALL_ENDPOINTS);
    }
  }, [endpointById, selectedEndpointId]);

  const childrenByOwner = useMemo(() => {
    const map = new Map<string, InventoryItem[]>();
    for (const item of inventory) {
      if (!item.owner_artifact_id) continue;
      const children = map.get(item.owner_artifact_id) || [];
      children.push(item);
      map.set(item.owner_artifact_id, children);
    }
    return map;
  }, [inventory]);

  const cards = useMemo(() => {
    const groups = new Map<string, InventoryItem[]>();

    for (const item of inventory) {
      if (item.owner_artifact_id) continue;
      if (item.status === "removed") continue;
      if (item.artifact_role === "library") continue;

      const key = inventoryGroupKey(item);
      const group = groups.get(key) || [];
      group.push(item);
      groups.set(key, group);
    }

    return [...groups.values()].map((group) => {
      const sortedParents = [...group].sort((left, right) => {
        const priorityDelta = inventoryPriority(left) - inventoryPriority(right);
        if (priorityDelta !== 0) return priorityDelta;
        return left.name.localeCompare(right.name);
      });
      const parent = sortedParents[0];
      const groupedChildren = sortedParents.flatMap((candidate, index) => {
        const ownedChildren = childrenByOwner.get(candidate.artifact_id) || [];
        if (index === 0) return ownedChildren;
        return [candidate, ...ownedChildren];
      });
      const children = [...groupedChildren].sort((left, right) => left.name.localeCompare(right.name));
      const totalSizeBytes = [...sortedParents, ...groupedChildren].reduce(
        (sum, item) => sum + (item.size_bytes || 0),
        0,
      );

      return {
        parent,
        children,
        endpoint: endpointById.get(parent.endpoint_id),
        totalSizeBytes,
      } satisfies InventoryCard;
    });
  }, [childrenByOwner, endpointById, inventory]);

  const endpointOptions = useMemo(
    () => [
      { value: ALL_ENDPOINTS, label: "All devices" },
      ...endpoints
        .slice()
        .sort((left, right) => left.hostname.localeCompare(right.hostname))
        .map((endpoint) => ({
          value: endpoint.id,
          label: `${endpoint.hostname} · ${endpoint.id.slice(0, 8)}`,
        })),
    ],
    [endpoints],
  );

  const scopedCards = useMemo(
    () =>
      selectedEndpointId === ALL_ENDPOINTS
        ? cards
        : cards.filter((card) => card.parent.endpoint_id === selectedEndpointId),
    [cards, selectedEndpointId],
  );

  const scopedJobs = useMemo(
    () =>
      selectedEndpointId === ALL_ENDPOINTS
        ? jobs
        : jobs.filter((job) => job.endpoint_id === selectedEndpointId),
    [jobs, selectedEndpointId],
  );

  const selectedEndpoint = useMemo(
    () => (selectedEndpointId === ALL_ENDPOINTS ? null : endpointById.get(selectedEndpointId) || null),
    [endpointById, selectedEndpointId],
  );
  const primaryWorker = useMemo(
    () => (selectedEndpointId === ALL_ENDPOINTS ? workers[0] || null : workerByEndpointId.get(selectedEndpointId) || null),
    [selectedEndpointId, workerByEndpointId, workers],
  );

  const relevantJobsByCard = useMemo(() => {
    const map = new Map<string, JobRecord>();
    for (const card of scopedCards) {
      const job = scopedJobs.find((entry) => {
        if (entry.endpoint_id !== card.parent.endpoint_id) return false;
        const matchesArtifact =
          Boolean(entry.artifact_id) && entry.artifact_id === card.parent.artifact_id;
        const matchesName = entry.artifact_name === card.parent.name;
        if (!matchesArtifact && !matchesName) return false;
        return taskStillAppliesToItem(card.parent, entry);
      });
      if (job) map.set(card.parent.artifact_id, job);
    }
    return map;
  }, [scopedCards, scopedJobs]);

  const inventorySummary = useMemo(() => {
    const systemCount = scopedCards.filter((card) => formatScopeLabel(card.parent) === "System").length;
    const userCount = scopedCards.filter((card) => formatScopeLabel(card.parent) === "User").length;
    const rootOwnedCount = scopedCards.filter((card) => (card.parent.owner_user || "").toLowerCase() === "root").length;
    const attentionCount = scopedCards.filter((card) => {
      const job = relevantJobsByCard.get(card.parent.artifact_id);
      return Boolean(job?.status === "failed" || ["critical", "high"].includes(card.parent.risk_level));
    }).length;

    return {
      total: scopedCards.length,
      systemCount,
      userCount,
      rootOwnedCount,
      attentionCount,
    };
  }, [relevantJobsByCard, scopedCards]);

  const filteredCards = useMemo(() => {
    return [...scopedCards]
      .filter((card) => {
        const haystacks = [
          card.parent.name,
          card.parent.normalized_name || "",
          card.parent.publisher || "",
          card.parent.install_type || "",
          card.parent.install_scope || "",
          card.parent.owner_user || "",
          card.endpoint?.hostname || "",
          ...card.children.map(
            (child) =>
              `${child.name} ${child.normalized_name || ""} ${child.publisher || ""} ${child.install_type || ""} ${child.install_scope || ""} ${child.owner_user || ""}`,
          ),
        ]
          .join(" ")
          .toLowerCase();
        if (normalizedSearchQuery && !haystacks.includes(normalizedSearchQuery)) return false;
        if (!matchesScopeFilter(card.parent, scopeFilter)) return false;
        const job = relevantJobsByCard.get(card.parent.artifact_id);
        if (statusFilter === "Active") {
          return (
            queueingKeySet.has(inventoryTaskKey(card.parent)) ||
            Boolean(job && ["pending", "executing"].includes(job.status))
          );
        }
        if (statusFilter === "Attention") {
          return Boolean(job?.status === "failed" || ["critical", "high"].includes(card.parent.risk_level));
        }
        return true;
      })
      .sort((left, right) => {
        if (sortMode === "Name") return left.parent.name.localeCompare(right.parent.name);
        if (sortMode === "Size") return right.totalSizeBytes - left.totalSizeBytes;
        const leftTs = new Date(left.parent.last_seen_at || left.parent.install_date || 0).getTime();
        const rightTs = new Date(right.parent.last_seen_at || right.parent.install_date || 0).getTime();
        return rightTs - leftTs;
      });
  }, [normalizedSearchQuery, queueingKeySet, relevantJobsByCard, scopeFilter, scopedCards, sortMode, statusFilter]);

  const findExistingTask = useCallback((snapshot: ControlPlaneSnapshot | null, item: InventoryItem) => {
    if (!snapshot) return null;
    return (
      snapshot.jobs.find(
        (job) =>
          job.endpoint_id === item.endpoint_id &&
          job.artifact_id === item.artifact_id &&
          ["pending", "executing"].includes(job.status),
      ) ||
      snapshot.jobs.find(
        (job) =>
          job.endpoint_id === item.endpoint_id &&
          job.artifact_name === item.name &&
          ["pending", "executing"].includes(job.status),
      ) ||
      null
    );
  }, []);

  const findReplacementArtifact = useCallback((snapshot: ControlPlaneSnapshot | null, item: InventoryItem) => {
    if (!snapshot) return null;
    return (
      snapshot.artifacts.find(
        (candidate) =>
          candidate.endpoint_id === item.endpoint_id && candidate.artifact_id === item.artifact_id,
      ) ||
      snapshot.artifacts.find(
        (candidate) => candidate.endpoint_id === item.endpoint_id && candidate.name === item.name,
      ) ||
      snapshot.artifacts.find(
        (candidate) =>
          candidate.endpoint_id === item.endpoint_id &&
          Boolean(item.normalized_name) &&
          candidate.normalized_name === item.normalized_name,
      ) ||
      null
    );
  }, []);

  const handleSearchChange = useCallback((value: string) => {
    setSearch(value);
    startTransition(() => {
      setSearchQuery(value);
    });
  }, []);

  const handleInventoryRefresh = useCallback(async () => {
    if (!primaryWorker) {
      setErrorMessage("No connected agent worker is available for an inventory scan.");
      return;
    }
    setScanTriggering(true);
    try {
      await fetchControlJson<{ status: string; requested: number }>("/inventory/refresh", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ endpoint_id: primaryWorker?.endpoint_id || null }),
      });
      await refreshRef.current?.();
      setErrorMessage(null);
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : "Failed to request inventory refresh.");
    } finally {
      setScanTriggering(false);
    }
  }, [primaryWorker, refreshRef]);

  const handleUninstall = useCallback(async (item: InventoryItem) => {
    const itemKey = inventoryTaskKey(item);
    const optimisticJobId = `optimistic-${itemKey}`;
    const clearOptimisticJob = () =>
      setJobs((current) => current.filter((job) => job.id !== optimisticJobId));
    const activeJob = scopedJobs.find(
      (job) =>
        job.endpoint_id === item.endpoint_id &&
        ["pending", "executing"].includes(job.status) &&
        ((job.artifact_id && job.artifact_id === item.artifact_id) || job.artifact_name === item.name),
    );
    if (activeJob) {
      setExpandedCards((current) =>
        current.includes(item.artifact_id) ? current : [...current, item.artifact_id],
      );
      return;
    }
    if (queueingKeySet.has(itemKey)) return;
    setQueueingKeys((current) => (current.includes(itemKey) ? current : [...current, itemKey]));
    setExpandedCards((current) =>
      current.includes(item.artifact_id) ? current : [...current, item.artifact_id],
    );
    setErrorMessage(null);
    upsertJob({
      id: optimisticJobId,
      endpoint_id: item.endpoint_id,
      artifact_id: item.artifact_id,
      artifact_name: item.name,
      issuer: "Admin Dashboard",
      status: "pending",
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    });

    try {
      const queueRequest = async (target: InventoryItem) =>
        fetchControlJson<{ task: JobRecord }>("/removals", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            endpoint_id: target.endpoint_id,
            artifact_id: target.artifact_id,
            artifact_name: target.name,
            issuer: "Admin Dashboard",
          }),
        });

      const response = await queueRequest(item);
      clearOptimisticJob();
      upsertJob(response.task);
      await refreshRef.current?.();
      setErrorMessage(null);
    } catch (error) {
      const message = error instanceof Error ? error.message : "Unknown error";
      if (message.includes("no longer present in inventory")) {
        const refreshed = (await refreshRef.current?.()) ?? null;
        const existingTask = findExistingTask(refreshed, item);
        if (existingTask) {
          upsertJob(existingTask);
          return;
        }
        const replacement = findReplacementArtifact(refreshed, item);
        if (replacement) {
          const retryResponse = await fetchControlJson<{ task: JobRecord }>("/removals", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              endpoint_id: replacement.endpoint_id,
              artifact_id: replacement.artifact_id,
              artifact_name: replacement.name,
              issuer: "Admin Dashboard",
            }),
          });
          clearOptimisticJob();
          upsertJob(retryResponse.task);
          await refreshRef.current?.();
          return;
        }
      }
      setErrorMessage(message);
    } finally {
      setQueueingKeys((current) => current.filter((key) => key !== itemKey));
      setJobs((current) => current.filter((job) => job.id !== optimisticJobId));
    }
  }, [findExistingTask, findReplacementArtifact, queueingKeySet, refreshRef, scopedJobs]);

  return (
    <div className="flex min-h-screen bg-background text-foreground">
      <Sidebar
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        sidebarOpen={sidebarOpen}
        setSidebarOpen={setSidebarOpen}
      />

      <div className="flex min-h-screen flex-1 flex-col">
        <Header
          activeTab={activeTab}
          loading={loading}
          themeMode={themeMode}
          setThemeMode={setThemeMode}
          setSidebarOpen={setSidebarOpen}
          onRefresh={() => void refreshRef.current?.()}
        />

        <main className="flex-1 bg-background">
          <div className="mx-auto flex max-w-7xl flex-col gap-6 px-4 py-6 md:px-6 md:py-8">
            {snapshotError && (
              <div className="surface-card flex items-start gap-3 rounded-3xl border border-warning/30 bg-warningSoft px-4 py-3 text-warning">
                <AlertTriangle className="mt-0.5 size-5 shrink-0" />
                <div>
                  <p className="font-medium">Could not load inventory — retrying automatically</p>
                  <p className="text-sm opacity-80">{snapshotError}</p>
                </div>
              </div>
            )}

            {errorMessage && (
              <div className="surface-card flex items-start gap-3 rounded-3xl border border-danger/30 bg-dangerSoft px-4 py-3 text-danger">
                <AlertTriangle className="mt-0.5 size-5 shrink-0" />
                <div>
                  <p className="font-medium">Dashboard action failed</p>
                  <p className="text-sm">{errorMessage}</p>
                </div>
              </div>
            )}

            <AnimatePresence mode="wait">
              <motion.div
                key={activeTab}
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -12 }}
                transition={{ duration: 0.18, ease: "easeOut" }}
              >
                {activeTab === "Apps" && (
                  <ErrorBoundary>
                    <AppsView
                      allCards={scopedCards}
                      cards={filteredCards}
                      inventorySummary={inventorySummary}
                      endpointOptions={endpointOptions}
                      selectedEndpointId={selectedEndpointId}
                      setSelectedEndpointId={setSelectedEndpointId}
                      selectedEndpoint={selectedEndpoint}
                      search={search}
                      setSearch={handleSearchChange}
                      statusFilter={statusFilter}
                      setStatusFilter={setStatusFilter}
                      scopeFilter={scopeFilter}
                      setScopeFilter={setScopeFilter}
                      sortMode={sortMode}
                      setSortMode={setSortMode}
                      expandedCards={expandedCards}
                      setExpandedCards={setExpandedCards}
                      relevantJobsByCard={relevantJobsByCard}
                      queueingKeySet={queueingKeySet}
                      onUninstall={handleUninstall}
                      onInventoryRefresh={handleInventoryRefresh}
                      loading={loading}
                      scanTriggering={scanTriggering}
                      worker={primaryWorker}
                    />
                  </ErrorBoundary>
                )}
                {activeTab === "Fleet" && (
                  <ErrorBoundary>
                    <FleetView endpoints={endpoints} />
                  </ErrorBoundary>
                )}
                {activeTab === "Logs" && (
                  <ErrorBoundary>
                    <LogsView
                      jobs={scopedJobs}
                      endpointsById={endpointById}
                      endpointOptions={endpointOptions}
                      selectedEndpointId={selectedEndpointId}
                      setSelectedEndpointId={setSelectedEndpointId}
                      expandedLogs={expandedLogs}
                      setExpandedLogs={setExpandedLogs}
                    />
                  </ErrorBoundary>
                )}
              </motion.div>
            </AnimatePresence>
          </div>
        </main>
      </div>

      {sidebarOpen && (
        <button
          type="button"
          className="fixed inset-0 z-40 bg-slate-950/35 lg:hidden"
          onClick={() => setSidebarOpen(false)}
          aria-label="Close navigation"
        />
      )}
    </div>
  );
}
