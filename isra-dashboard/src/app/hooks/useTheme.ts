"use client";

import { useEffect, useState, useSyncExternalStore } from "react";
import type { ThemeMode } from "../types";

const THEME_STORAGE_KEY = "isra-theme-mode";
const THEME_CHANGE_EVENT = "isra-theme-mode-change";

function readStoredThemeMode(): ThemeMode {
  if (typeof window === "undefined") return "system";
  const stored = window.localStorage.getItem(THEME_STORAGE_KEY);
  return stored === "light" || stored === "dark" || stored === "system" ? stored : "system";
}

function subscribeThemeMode(callback: () => void) {
  if (typeof window === "undefined") return () => undefined;

  const onChange = () => callback();
  window.addEventListener("storage", onChange);
  window.addEventListener(THEME_CHANGE_EVENT, onChange);

  return () => {
    window.removeEventListener("storage", onChange);
    window.removeEventListener(THEME_CHANGE_EVENT, onChange);
  };
}

export function useTheme() {
  const themeMode = useSyncExternalStore<ThemeMode>(subscribeThemeMode, readStoredThemeMode, () => "system");
  const [systemTheme, setSystemTheme] = useState<"light" | "dark">("dark");
  const resolvedTheme = themeMode === "system" ? systemTheme : themeMode;

  useEffect(() => {
    const mediaQuery = window.matchMedia("(prefers-color-scheme: dark)");
    const applySystemTheme = () => setSystemTheme(mediaQuery.matches ? "dark" : "light");
    applySystemTheme();
    mediaQuery.addEventListener("change", applySystemTheme);
    return () => mediaQuery.removeEventListener("change", applySystemTheme);
  }, []);

  useEffect(() => {
    document.documentElement.dataset.theme = resolvedTheme;
  }, [resolvedTheme]);

  const setThemeMode = (nextThemeMode: ThemeMode) => {
    if (typeof window === "undefined") return;
    window.localStorage.setItem(THEME_STORAGE_KEY, nextThemeMode);
    window.dispatchEvent(new Event(THEME_CHANGE_EVENT));
  };

  return { themeMode, setThemeMode, resolvedTheme };
}
