"use client";

import { Moon, Sun } from "lucide-react";
import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";

import { readThemeFromDocument, setUserTheme } from "@/lib/theme";
import type { ThemeMode } from "@/lib/theme-config";
import { cn } from "@/lib/utils";

type ThemeToggleProps = {
  className?: string;
};

export function ThemeToggle({ className }: ThemeToggleProps) {
  const t = useTranslations("theme");
  const [theme, setTheme] = useState<ThemeMode>("light");
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setTheme(readThemeFromDocument());
    setMounted(true);
  }, []);

  function onToggle() {
    const next: ThemeMode = theme === "dark" ? "light" : "dark";
    setUserTheme(next);
    setTheme(next);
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
