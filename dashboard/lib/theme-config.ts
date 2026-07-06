export const THEME_COOKIE = "GEOTWIN_THEME";

export type ThemeMode = "light" | "dark";

export const THEME_COOKIE_OPTIONS = {
  path: "/",
  maxAge: 60 * 60 * 24 * 365,
  sameSite: "lax" as const,
};

export function isThemeMode(value: string): value is ThemeMode {
  return value === "light" || value === "dark";
}

export function resolveThemeMode(
  cookieValue: string | null | undefined,
): ThemeMode {
  if (cookieValue && isThemeMode(cookieValue)) {
    return cookieValue;
  }
  return "light";
}

export function themeModeToClass(theme: ThemeMode): "" | "dark" {
  return theme === "dark" ? "dark" : "";
}
