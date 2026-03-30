"use client";

import { PanelLeftClose, PanelLeftOpen, Shield, XCircle } from "lucide-react";
import { NAV_ITEMS } from "../types";
import type { NavTab } from "../types";

export function Sidebar({
  activeTab,
  setActiveTab,
  sidebarOpen,
  setSidebarOpen,
}: {
  activeTab: NavTab;
  setActiveTab: (tab: NavTab) => void;
  sidebarOpen: boolean;
  setSidebarOpen: (open: boolean | ((current: boolean) => boolean)) => void;
}) {
  return (
    <aside
      className={`surface-card-strong fixed inset-y-0 left-0 z-50 flex w-72 flex-col border-r border-borderStrong transition-transform duration-300 lg:static lg:translate-x-0 ${
        sidebarOpen
          ? "pointer-events-auto translate-x-0"
          : "pointer-events-none -translate-x-full lg:w-24 lg:translate-x-0 lg:pointer-events-auto"
      }`}
    >
      <div className="flex h-[72px] items-center justify-between border-b border-border px-5 py-4">
        <div className="flex items-center gap-3 overflow-hidden">
          <div className="flex size-11 items-center justify-center rounded-2xl bg-brandSoft text-brand ring-brand">
            <Shield className="size-5" />
          </div>
          <div
            className={`${sidebarOpen ? "opacity-100" : "opacity-0 lg:hidden"} min-w-0 transition-opacity`}
          >
            <p className="text-xs font-semibold uppercase tracking-[0.24em] text-textFaint">ISRA</p>
            <h1 className="truncate text-lg font-semibold">Operations Console</h1>
          </div>
        </div>
        <button
          type="button"
          onClick={() => setSidebarOpen((current) => !current)}
          className="rounded-xl border border-border bg-surfaceMuted p-2 text-textMuted hover:text-foreground lg:hidden"
        >
          <XCircle className="size-4" />
        </button>
        <button
          type="button"
          onClick={() => setSidebarOpen((current) => !current)}
          className="hidden rounded-xl border border-border bg-surfaceMuted p-2 text-textMuted hover:text-foreground lg:inline-flex"
          aria-label={sidebarOpen ? "Collapse navigation" : "Expand navigation"}
        >
          {sidebarOpen ? <PanelLeftClose className="size-4" /> : <PanelLeftOpen className="size-4" />}
        </button>
      </div>

      <div className="flex flex-1 flex-col gap-6 px-4 py-5">
        <nav className="space-y-2">
          {NAV_ITEMS.map(({ label, icon: Icon }) => (
            <button
              key={label}
              type="button"
              onClick={() => {
                setActiveTab(label);
                if (window.innerWidth < 1024) setSidebarOpen(false);
              }}
              className={`flex w-full items-center gap-3 rounded-2xl px-4 py-3 text-left transition ${
                activeTab === label
                  ? "bg-brand text-white shadow-[0_16px_30px_rgba(15,111,255,0.25)]"
                  : "bg-transparent text-textMuted hover:bg-surfaceMuted hover:text-foreground"
              }`}
            >
              <Icon className="size-4 shrink-0" />
              <span
                className={`${sidebarOpen ? "opacity-100" : "opacity-0 lg:hidden"} font-medium transition-opacity`}
              >
                {label}
              </span>
            </button>
          ))}
        </nav>
      </div>
    </aside>
  );
}
