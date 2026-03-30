"use client";

import { Menu, RefreshCw } from "lucide-react";
import type { NavTab, ThemeMode } from "../types";
import { ThemePicker } from "./ThemePicker";

export function Header({
  activeTab,
  loading,
  themeMode,
  setThemeMode,
  setSidebarOpen,
  onRefresh,
}: {
  activeTab: NavTab;
  loading: boolean;
  themeMode: ThemeMode;
  setThemeMode: (mode: ThemeMode) => void;
  setSidebarOpen: (open: boolean | ((current: boolean) => boolean)) => void;
  onRefresh: () => void;
}) {
  return (
    <header className="sticky top-0 z-40 border-b border-border bg-surface/80 backdrop-blur-xl">
      <div className="mx-auto flex max-w-7xl flex-col gap-4 px-4 py-4 md:px-6 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => setSidebarOpen((current) => !current)}
            className="surface-muted rounded-2xl p-2 text-textMuted hover:text-foreground lg:hidden"
          >
            <Menu className="size-4" />
          </button>
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.24em] text-textFaint">{activeTab}</p>
            <h2 className="text-xl font-semibold md:text-2xl">ISRA dashboard</h2>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div
            className={`inline-flex items-center gap-2 rounded-full px-3 py-2 text-sm font-medium ${
              loading ? "bg-warningSoft text-warning" : "bg-successSoft text-success"
            }`}
          >
            <span className={`size-2 rounded-full ${loading ? "bg-warning" : "bg-success"}`} />
            {loading ? "Syncing" : "Live"}
          </div>
          <ThemePicker themeMode={themeMode} onChange={setThemeMode} />
          <button
            type="button"
            onClick={onRefresh}
            className="surface-muted inline-flex items-center gap-2 rounded-2xl px-3 py-2 text-sm font-medium text-textMuted hover:text-foreground"
          >
            <RefreshCw className={`size-4 ${loading ? "animate-spin" : ""}`} />
            Reload
          </button>
        </div>
      </div>
    </header>
  );
}
