"use client";

import { MoonStar, MonitorCog, SunMedium } from "lucide-react";
import type { ThemeMode } from "../types";

const options: Array<{ value: ThemeMode; icon: typeof SunMedium; label: string }> = [
  { value: "light", icon: SunMedium, label: "Light" },
  { value: "dark", icon: MoonStar, label: "Dark" },
  { value: "system", icon: MonitorCog, label: "System" },
];

export function ThemePicker({
  themeMode,
  onChange,
}: {
  themeMode: ThemeMode;
  onChange: (value: ThemeMode) => void;
}) {
  return (
    <div className="surface-muted inline-flex items-center gap-1 rounded-2xl p-1">
      {options.map(({ value, icon: Icon, label }) => (
        <button
          key={value}
          type="button"
          onClick={() => onChange(value)}
          className={`inline-flex items-center gap-2 rounded-xl px-3 py-2 text-sm font-medium transition ${
            themeMode === value
              ? "bg-brand text-white shadow-[0_10px_24px_rgba(15,111,255,0.25)]"
              : "text-textMuted hover:text-foreground"
          }`}
          title={label}
        >
          <Icon className="size-4" />
          <span className="hidden sm:inline">{label}</span>
        </button>
      ))}
    </div>
  );
}
