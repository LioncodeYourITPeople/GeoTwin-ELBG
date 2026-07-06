"use client";

import {
  isThemeMode,
  THEME_COOKIE,
  THEME_COOKIE_OPTIONS,
  type ThemeMode,
} from "@/lib/theme-config";

export function applyTheme(theme: ThemeMode) {
  document.documentElement.classList.toggle("dark", theme === "dark");
}

export function readThemeFromDocument(): ThemeMode {
  return document.documentElement.classList.contains("dark") ? "dark" : "light";
}

export function setUserTheme(theme: ThemeMode) {
  if (!isThemeMode(theme)) {
    return;
  }

  document.cookie = `${THEME_COOKIE}=${theme};path=${THEME_COOKIE_OPTIONS.path};max-age=${THEME_COOKIE_OPTIONS.maxAge};samesite=${THEME_COOKIE_OPTIONS.sameSite}`;
  applyTheme(theme);
}
