"use client";

import { CheckCircle2, LoaderCircle, RefreshCw, Search } from "lucide-react";
import { memo, useMemo, useState } from "react";
import { formatDate } from "../lib/utils";
import { inventoryTaskKey } from "../lib/utils";
import type {
  AppStatusFilter,
  EndpointRecord,
  InventoryCard,
  InventoryItem,
  InventoryScopeFilter,
  JobRecord,
  SortMode,
  WorkerScanStatus,
} from "../types";
import { AppCard } from "./AppCard";
import { EmptyState } from "./EmptyState";
import { SkeletonGrid } from "./SkeletonCard";
import { StatusPill } from "./StatusPill";

const INITIAL_VISIBLE_CARDS = 120;

function SummaryTile({
  label,
  value,
  hint,
}: {
  label: string;
  value: string;
  hint: string;
}) {
  return (
    <div className="surface-card rounded-[24px] p-4">
      <p className="text-[11px] font-semibold uppercase tracking-[0.2em] text-textFaint">{label}</p>
      <p className="mt-3 text-2xl font-semibold text-foreground">{value}</p>
      <p className="mt-2 text-sm text-muted">{hint}</p>
    </div>
  );
}

function FilterSelect({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: string;
  options: Array<{ value: string; label: string }>;
  onChange: (value: string) => void;
}) {
  return (
    <label className="block min-w-[180px]">
      <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-textFaint">{label}</p>
      <select
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="mt-2 w-full rounded-2xl border border-border bg-surfaceInset px-4 py-3 text-sm text-textMuted outline-none transition focus:border-brand focus:text-foreground"
      >
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </label>
  );
}

const AppsCardGrid = memo(function AppsCardGrid({
  cards,
  expandedCards,
  setExpandedCards,
  relevantJobsByCard,
  queueingKeySet,
  onUninstall,
}: {
  cards: InventoryCard[];
  expandedCards: string[];
  setExpandedCards: (value: string[] | ((current: string[]) => string[])) => void;
  relevantJobsByCard: Map<string, JobRecord>;
  queueingKeySet: Set<string>;
  onUninstall: (item: InventoryItem) => void;
}) {
  const expandedSet = useMemo(() => new Set(expandedCards), [expandedCards]);

  return (
    <div className="grid gap-4 xl:grid-cols-2">
      {cards.map((card) => {
        const expanded = expandedSet.has(card.parent.artifact_id);
        const job = relevantJobsByCard.get(card.parent.artifact_id) || null;
        const queueing = queueingKeySet.has(inventoryTaskKey(card.parent));
        return (
          <div key={card.parent.artifact_id} className={expanded ? "xl:col-span-2" : ""}>
            <AppCard
              card={card}
              job={job}
              queueing={queueing}
              expanded={expanded}
              onToggle={() =>
                setExpandedCards((current) =>
                  current.includes(card.parent.artifact_id)
                    ? current.filter((value) => value !== card.parent.artifact_id)
                    : [...current, card.parent.artifact_id],
                )
              }
              onUninstall={() => onUninstall(card.parent)}
            />
          </div>
        );
      })}
    </div>
  );
});

function PaginatedApps({
  cards,
  expandedCards,
  setExpandedCards,
  relevantJobsByCard,
  queueingKeySet,
  onUninstall,
}: {
  cards: InventoryCard[];
  expandedCards: string[];
  setExpandedCards: (value: string[] | ((current: string[]) => string[])) => void;
  relevantJobsByCard: Map<string, JobRecord>;
  queueingKeySet: Set<string>;
  onUninstall: (item: InventoryItem) => void;
}) {
  const [visibleCount, setVisibleCount] = useState(INITIAL_VISIBLE_CARDS);
  const visibleCards = useMemo(() => cards.slice(0, visibleCount), [cards, visibleCount]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 text-sm text-muted">
        <p>
          {cards.length.toLocaleString()} matching app{cards.length === 1 ? "" : "s"}
          {cards.length > visibleCount ? ` · showing ${visibleCount.toLocaleString()}` : ""}
        </p>
      </div>
      <AppsCardGrid
        cards={visibleCards}
        expandedCards={expandedCards}
        setExpandedCards={setExpandedCards}
        relevantJobsByCard={relevantJobsByCard}
        queueingKeySet={queueingKeySet}
        onUninstall={onUninstall}
      />
      {cards.length > visibleCount && (
        <div className="flex justify-center">
          <button
            type="button"
            onClick={() => setVisibleCount((current) => current + INITIAL_VISIBLE_CARDS)}
            className="surface-muted rounded-2xl px-4 py-3 text-sm font-medium text-textMuted hover:text-foreground"
          >
            Load more apps
          </button>
        </div>
      )}
    </div>
  );
}

export function AppsView({
  allCards,
  cards,
  inventorySummary,
  endpointOptions,
  selectedEndpointId,
  setSelectedEndpointId,
  selectedEndpoint,
  search,
  setSearch,
  statusFilter,
  setStatusFilter,
  scopeFilter,
  setScopeFilter,
  sortMode,
  setSortMode,
  expandedCards,
  setExpandedCards,
  relevantJobsByCard,
  queueingKeySet,
  onUninstall,
  onInventoryRefresh,
  loading,
  scanTriggering,
  worker,
}: {
  allCards: InventoryCard[];
  cards: InventoryCard[];
  inventorySummary: {
    total: number;
    systemCount: number;
    userCount: number;
    rootOwnedCount: number;
    attentionCount: number;
  };
  endpointOptions: Array<{ value: string; label: string }>;
  selectedEndpointId: string;
  setSelectedEndpointId: (value: string) => void;
  selectedEndpoint: EndpointRecord | null;
  search: string;
  setSearch: (value: string) => void;
  statusFilter: AppStatusFilter;
  setStatusFilter: (value: AppStatusFilter) => void;
  scopeFilter: InventoryScopeFilter;
  setScopeFilter: (value: InventoryScopeFilter) => void;
  sortMode: SortMode;
  setSortMode: (value: SortMode) => void;
  expandedCards: string[];
  setExpandedCards: (value: string[] | ((current: string[]) => string[])) => void;
  relevantJobsByCard: Map<string, JobRecord>;
  queueingKeySet: Set<string>;
  onUninstall: (item: InventoryItem) => void;
  onInventoryRefresh: () => void;
  loading: boolean;
  scanTriggering: boolean;
  worker: WorkerScanStatus | null;
}) {
  const scanRunning = Boolean(worker?.in_progress);
  const paginationKey = `${search}::${statusFilter}::${scopeFilter}::${sortMode}`;
  const scopeOptions: InventoryScopeFilter[] = ["All installs", "System", "User", "Root-owned", "Unknown"];
  const statusOptions: Array<{ value: AppStatusFilter; label: string }> = [
    { value: "All", label: "All apps" },
    { value: "Active", label: "Removal activity" },
    { value: "Attention", label: "Needs attention" },
  ];
  const scopeSelectOptions = scopeOptions.map((option) => ({ value: option, label: option }));
  const sortOptions: Array<{ value: SortMode; label: string }> = [
    { value: "Recent", label: "Recently seen" },
    { value: "Name", label: "Name" },
    { value: "Size", label: "Footprint" },
  ];
  const summaryCards = useMemo(
    () => [
      {
        label: "Logical apps",
        value: inventorySummary.total.toLocaleString(),
        hint: "Primary app cards after deduplication and grouping.",
      },
      {
        label: "System installed",
        value: inventorySummary.systemCount.toLocaleString(),
        hint: "Apps managed at the machine level.",
      },
      {
        label: "User installed",
        value: inventorySummary.userCount.toLocaleString(),
        hint: "Apps discovered under a user scope.",
      },
      {
        label: "Root owned",
        value: inventorySummary.rootOwnedCount.toLocaleString(),
        hint: "Records whose owner is explicitly root.",
      },
    ],
    [inventorySummary],
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.24em] text-textFaint">Apps</p>
          <h3 className="mt-2 text-2xl font-semibold md:text-3xl">Installed software</h3>
          <p className="mt-2 max-w-2xl text-sm text-muted">
            Each card represents one logical app. Expand a card to inspect install source, scope, ownership,
            related traces, and removal activity.
          </p>
          {selectedEndpoint && (
            <p className="mt-2 text-sm text-textMuted">
              Viewing inventory for <span className="font-medium text-foreground">{selectedEndpoint.hostname}</span>
            </p>
          )}
        </div>
        <div
          className={`inline-flex items-center gap-2 rounded-full px-3 py-2 text-sm font-medium ${
            loading ? "bg-warningSoft text-warning" : "bg-successSoft text-success"
          }`}
        >
          {loading ? <LoaderCircle className="size-4 animate-spin" /> : <CheckCircle2 className="size-4" />}
          {loading ? "Refreshing" : "Ready"}
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {summaryCards.map((summary) => (
          <SummaryTile key={summary.label} label={summary.label} value={summary.value} hint={summary.hint} />
        ))}
      </div>

      <div className="surface-card flex flex-col gap-3 rounded-[28px] p-4 md:flex-row md:items-center md:justify-between">
        <div className="min-w-0">
          <p className="text-xs font-semibold uppercase tracking-[0.22em] text-textFaint">Inventory scan</p>
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <StatusPill
              label={scanRunning ? "Scanning" : worker?.last_sync_status === "failed" ? "Attention" : "Idle"}
              tone={scanRunning ? "brand" : worker?.last_sync_status === "failed" ? "danger" : "success"}
            />
            <span className="text-sm text-muted">
              {worker?.last_sync_completed_at
                ? `Last sync ${formatDate(worker.last_sync_completed_at)}`
                : "No completed scan yet"}
            </span>
            {typeof worker?.last_sync_artifact_count === "number" && worker.last_sync_artifact_count > 0 && (
              <span className="text-sm text-muted">· {worker.last_sync_artifact_count} records discovered</span>
            )}
          </div>
          {worker?.last_sync_error && !scanRunning && (
            <p className="mt-2 text-sm text-danger">{worker.last_sync_error}</p>
          )}
        </div>
        <button
          type="button"
          onClick={onInventoryRefresh}
          disabled={scanTriggering || scanRunning || !worker}
          className={`inline-flex items-center gap-2 rounded-2xl px-4 py-2 text-sm font-medium transition ${
            scanTriggering || scanRunning
              ? "cursor-wait bg-brandSoft text-brand"
              : !worker
                ? "cursor-not-allowed bg-surfaceInset text-textFaint"
                : "bg-surfaceInset text-foreground hover:border-brand hover:text-brand"
          }`}
        >
          <RefreshCw className={`size-4 ${scanTriggering || scanRunning ? "animate-spin" : ""}`} />
          {!worker ? "Agent offline" : scanRunning ? "Scanning…" : scanTriggering ? "Requesting…" : "Scan inventory"}
        </button>
      </div>

      <div className="surface-card rounded-[28px] p-4 md:p-5">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.22em] text-textFaint">Explore inventory</p>
            <p className="mt-2 text-sm text-muted">
              Search apps, publishers, package names, owners, and related traces.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <div className="rounded-2xl bg-surfaceInset px-4 py-3 text-sm text-textMuted">
              Showing {cards.length.toLocaleString()} of {allCards.length.toLocaleString()} apps
            </div>
            {inventorySummary.attentionCount > 0 && (
              <div className="rounded-2xl bg-warningSoft px-4 py-3 text-sm text-warning">
                {inventorySummary.attentionCount} need attention
              </div>
            )}
          </div>
        </div>

        <div className="mt-4 grid gap-3 xl:grid-cols-[minmax(0,1.2fr)_repeat(4,minmax(180px,1fr))]">
          <label className="relative block">
            <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-textFaint">Search</p>
            <Search className="pointer-events-none absolute left-4 top-[calc(50%+12px)] size-4 -translate-y-1/2 text-textFaint" />
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search by app, publisher, package name, endpoint, or owner"
              className="mt-2 w-full rounded-2xl border border-border bg-surfaceInset py-3 pl-11 pr-4 text-sm outline-none transition focus:border-brand"
            />
          </label>

          <FilterSelect
            label="Device"
            value={selectedEndpointId}
            options={endpointOptions}
            onChange={setSelectedEndpointId}
          />

          <FilterSelect
            label="Removal activity"
            value={statusFilter}
            options={statusOptions}
            onChange={(value) => setStatusFilter(value as AppStatusFilter)}
          />

          <FilterSelect
            label="Install scope"
            value={scopeFilter}
            options={scopeSelectOptions}
            onChange={(value) => setScopeFilter(value as InventoryScopeFilter)}
          />

          <FilterSelect
            label="Sort"
            value={sortMode}
            options={sortOptions}
            onChange={(value) => setSortMode(value as SortMode)}
          />
        </div>

        {(selectedEndpointId !== "all" || statusFilter !== "All" || scopeFilter !== "All installs" || sortMode !== "Recent") && (
          <div className="mt-3 flex flex-wrap gap-2 text-sm text-textMuted">
            {selectedEndpointId !== "all" && selectedEndpoint && (
              <span className="inline-flex items-center rounded-full bg-surfaceInset px-3 py-1.5">
                Device: {selectedEndpoint.hostname}
              </span>
            )}
            {statusFilter !== "All" && (
              <span className="inline-flex items-center rounded-full bg-surfaceInset px-3 py-1.5">
                Removal: {statusOptions.find((option) => option.value === statusFilter)?.label}
              </span>
            )}
            {scopeFilter !== "All installs" && (
              <span className="inline-flex items-center rounded-full bg-surfaceInset px-3 py-1.5">
                Scope: {scopeFilter}
              </span>
            )}
            {sortMode !== "Recent" && (
              <span className="inline-flex items-center rounded-full bg-surfaceInset px-3 py-1.5">
                Sort: {sortOptions.find((option) => option.value === sortMode)?.label}
              </span>
            )}
          </div>
        )}
      </div>

      {loading && cards.length === 0 ? (
        <SkeletonGrid count={6} />
      ) : cards.length === 0 ? (
        <EmptyState
          title="No apps match the current view"
          description="Try clearing the search, widening the install-scope filter, or switching the removal-state filter."
        />
      ) : (
        <PaginatedApps
          key={paginationKey}
          cards={cards}
          expandedCards={expandedCards}
          setExpandedCards={setExpandedCards}
          relevantJobsByCard={relevantJobsByCard}
          queueingKeySet={queueingKeySet}
          onUninstall={onUninstall}
        />
      )}
    </div>
  );
}
