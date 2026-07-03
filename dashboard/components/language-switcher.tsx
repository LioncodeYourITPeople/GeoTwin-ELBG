"use client";

import { useLocale } from "next-intl";
import { useTransition } from "react";

import { routing } from "@/i18n/routing";
import { setUserLocale } from "@/lib/locale";
import { cn } from "@/lib/utils";

type LanguageSwitcherProps = {
  className?: string;
};

export function LanguageSwitcher({ className }: LanguageSwitcherProps) {
  const locale = useLocale();
  const [isPending, startTransition] = useTransition();

  function onLocaleChange(nextLocale: string) {
    startTransition(() => {
      setUserLocale(nextLocale);
    });
  }

  return (
    <div className={cn("flex items-center gap-1", className)}>
      {routing.locales.map((lang) => {
        const active = lang === locale;
        return (
          <button
            key={lang}
            type="button"
            disabled={active || isPending}
            aria-current={active ? "true" : undefined}
            onClick={() => onLocaleChange(lang)}
            className={cn(
              "inline-flex items-center justify-center rounded-md px-2 py-1 text-xs font-medium transition-colors",
              active
                ? "bg-primary/10 text-primary"
                : "text-muted-foreground hover:bg-muted/60 hover:text-foreground",
              isPending && "pointer-events-none opacity-50",
            )}
          >
            {lang === "en" ? "EN" : "EL"}
          </button>
        );
      })}
    </div>
  );
}
