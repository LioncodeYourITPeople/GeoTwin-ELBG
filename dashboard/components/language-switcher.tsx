"use client";

import { ChevronDown } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { useId, useTransition } from "react";

import { routing, type Locale } from "@/i18n/routing";
import { setUserLocale } from "@/lib/locale";
import { cn } from "@/lib/utils";

type LanguageSwitcherProps = {
  className?: string;
};

export function LanguageSwitcher({ className }: LanguageSwitcherProps) {
  const locale = useLocale();
  const t = useTranslations("language");
  const router = useRouter();
  const selectId = useId();
  const [isPending, startTransition] = useTransition();

  function onLocaleChange(nextLocale: string) {
    if (nextLocale === locale || !routing.locales.includes(nextLocale as Locale)) {
      return;
    }
    startTransition(() => {
      setUserLocale(nextLocale);
      router.refresh();
    });
  }

  return (
    <div className={cn("relative inline-flex", className)}>
      <label htmlFor={selectId} className="sr-only">
        {t("switch_language")}
      </label>
      <select
        id={selectId}
        value={locale}
        disabled={isPending}
        aria-label={t("switch_language")}
        onChange={(event) => onLocaleChange(event.target.value)}
        className={cn(
          "h-7 cursor-pointer appearance-none rounded-md border border-border/70 bg-background py-0.5 pl-2 pr-5 text-xs font-medium text-foreground",
          "hover:bg-muted/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
          "disabled:pointer-events-none disabled:opacity-50",
        )}
      >
        {routing.locales.map((lang) => (
          <option key={lang} value={lang}>
            {t(lang)}
          </option>
        ))}
      </select>
      <ChevronDown
        className="pointer-events-none absolute top-1/2 right-1 size-3 -translate-y-1/2 text-muted-foreground"
        aria-hidden
      />
    </div>
  );
}
