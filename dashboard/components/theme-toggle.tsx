"use client";

import { Moon, Sun } from "lucide-react";
import { useTranslations } from "next-intl";
import { useSyncExternalStore } from "react";

import { readThemeFromDocument, setUserTheme } from "@/lib/theme";
import type { ThemeMode } from "@/lib/theme-config";
import { cn } from "@/lib/utils";

type ThemeToggleProps = {
  className?: string;
};

function subscribeToTheme(onStoreChange: () => void) {
  const observer = new MutationObserver(onStoreChange);
  observer.observe(document.documentElement, {
    attributes: true,
    attributeFilter: ["class"],
  });
  return () => observer.disconnect();
}

function getServerThemeSnapshot(): ThemeMode {
  return "light";
}

export function ThemeToggle({ className }: ThemeToggleProps) {
  const t = useTranslations("theme");
  const theme = useSyncExternalStore(
    subscribeToTheme,
    readThemeFromDocument,
    getServerThemeSnapshot,
  );
  const mounted = useSyncExternalStore(
    () => () => {},
    () => true,
    () => false,
  );

  function onToggle() {
    const next: ThemeMode = theme === "dark" ? "light" : "dark";
    setUserTheme(next);
  }

  return (
    <button
      type="button"
      onClick={onToggle}
      aria-label={t("toggle")}
      title={theme === "dark" ? t("light") : t("dark")}
      className={cn(
        "inline-flex size-7 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-muted/60 hover:text-foreground",
        className,
      )}
    >
      {mounted ? (
        theme === "dark" ? (
          <Sun className="size-3.5" aria-hidden />
        ) : (
          <Moon className="size-3.5" aria-hidden />
        )
      ) : (
        <Moon className="size-3.5 opacity-0" aria-hidden />
      )}
    </button>
  );
}
