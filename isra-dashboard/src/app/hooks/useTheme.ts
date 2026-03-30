"use client";

import { useEffect, useState } from "react";
import type { ThemeMode } from "../types";

export function useTheme() {
  const [themeMode, setThemeMode] = useState<ThemeMode>("system");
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
    const stored = window.localStorage.getItem("isra-theme-mode");
    if (stored === "light" || stored === "dark" || stored === "system") {
      setThemeMode(stored);
    }
  }, []);

  useEffect(() => {
    document.documentElement.dataset.theme = resolvedTheme;
    window.localStorage.setItem("isra-theme-mode", themeMode);
  }, [resolvedTheme, themeMode]);

  return { themeMode, setThemeMode, resolvedTheme };
}
