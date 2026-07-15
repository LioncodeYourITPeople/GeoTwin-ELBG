"use client";

import { useCallback, useState } from "react";
import { useTranslations } from "next-intl";
import { Cookie } from "lucide-react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

const COOKIE_CONSENT_KEY = "GEOTWIN_COOKIE_CONSENT";

export type CookieConsentValue = "accepted" | "rejected";

function readConsent(): CookieConsentValue | null {
  if (typeof window === "undefined") return null;
  try {
    const v = localStorage.getItem(COOKIE_CONSENT_KEY);
    if (v === "accepted" || v === "rejected") return v;
  } catch {
    // ignore
  }
  return null;
}

export function getCookieConsent(): CookieConsentValue | null {
  return readConsent();
}

function resolveInitialConsent(): CookieConsentValue | null {
  if (typeof window === "undefined") {
    // Suppress the banner during SSR; client hydration re-reads localStorage.
    return "accepted";
  }
  return readConsent();
}

export function CookieConsentBanner() {
  const t = useTranslations("cookie_consent");
  const [consent, setConsent] = useState(resolveInitialConsent);

  const handleChoice = useCallback((value: CookieConsentValue) => {
    try {
      localStorage.setItem(COOKIE_CONSENT_KEY, value);
    } catch {
      // ignore
    }
    setConsent(value);
  }, []);

  if (consent !== null) return null;

  return (
    <div
      role="dialog"
      aria-label={t("title")}
      className={cn(
        "no-print fixed bottom-0 inset-x-0 z-[160]",
        "border-t border-border bg-background/95 backdrop-blur-sm",
      )}
    >
      <div className="mx-auto flex max-w-7xl flex-col gap-3 px-4 py-4 text-sm sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-start gap-3">
          <Cookie className="mt-0.5 size-4 shrink-0 text-muted-foreground sm:mt-0" />
          <p className="text-foreground">{t("body")}</p>
        </div>
        <div className="flex shrink-0 gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => handleChoice("rejected")}
          >
            {t("reject")}
          </Button>
          <Button
            size="sm"
            onClick={() => handleChoice("accepted")}
          >
            {t("accept")}
          </Button>
        </div>
      </div>
    </div>
  );
}
