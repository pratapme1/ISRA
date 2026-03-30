"use client";

import { CheckCircle2, LoaderCircle, RefreshCw, Search } from "lucide-react";
import { memo, useMemo, useState } from "react";
import { formatDate } from "../lib/utils";
import { inventoryTaskKey } from "../lib/utils";
import type { AppStatusFilter, InventoryCard, InventoryItem, JobRecord, SortMode, WorkerScanStatus } from "../types";
import { AppCard } from "./AppCard";
import { EmptyState } from "./EmptyState";
import { SkeletonGrid } from "./SkeletonCard";
import { StatusPill } from "./StatusPill";

const INITIAL_VISIBLE_CARDS = 120;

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
          <AppCard
            key={card.parent.artifact_id}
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
  cards,
  search,
  setSearch,
  statusFilter,
  setStatusFilter,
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
  cards: InventoryCard[];
  search: string;
  setSearch: (value: string) => void;
  statusFilter: AppStatusFilter;
  setStatusFilter: (value: AppStatusFilter) => void;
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
  const paginationKey = `${search}::${statusFilter}::${sortMode}`;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.24em] text-textFaint">Apps</p>
          <h3 className="mt-2 text-2xl font-semibold md:text-3xl">Installed software</h3>
          <p className="mt-2 max-w-2xl text-sm text-muted">
            Open a card to inspect linked items or watch a removal.
          </p>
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
              <span className="text-sm text-muted">· {worker.last_sync_artifact_count} artifacts</span>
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

      <div className="surface-card flex flex-col gap-3 rounded-[28px] p-4 md:flex-row md:items-center md:p-5">
        <label className="relative flex-1">
          <Search className="pointer-events-none absolute left-4 top-1/2 size-4 -translate-y-1/2 text-textFaint" />
          <input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Search apps"
            className="w-full rounded-2xl border border-border bg-surfaceInset py-3 pl-11 pr-4 text-sm outline-none transition focus:border-brand"
          />
        </label>
        <div className="flex flex-wrap gap-2">
          {(["All", "Active", "Attention"] as AppStatusFilter[]).map((value) => (
            <button
              key={value}
              type="button"
              onClick={() => setStatusFilter(value)}
              className={`rounded-2xl px-4 py-3 text-sm font-medium transition ${
                statusFilter === value ? "bg-brand text-white" : "bg-surfaceInset text-textMuted hover:text-foreground"
              }`}
            >
              {value}
            </button>
          ))}
          <select
            value={sortMode}
            onChange={(event) => setSortMode(event.target.value as SortMode)}
            className="rounded-2xl border border-border bg-surfaceInset px-4 py-3 text-sm text-textMuted outline-none"
          >
            <option value="Recent">Sort: Recent</option>
            <option value="Name">Sort: Name</option>
            <option value="Size">Sort: Size</option>
          </select>
        </div>
      </div>

      {loading && cards.length === 0 ? (
        <SkeletonGrid count={6} />
      ) : cards.length === 0 ? (
        <EmptyState
          title="No apps match the current view"
          description="Try clearing the search or switching the card filter."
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
