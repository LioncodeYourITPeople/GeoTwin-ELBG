"use client";

import { useCallback, useState } from "react";
import { useTranslations } from "next-intl";
import { Info } from "lucide-react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

const AI_DISCLOSURE_KEY = "GEOTWIN_AI_DISCLOSURE_SEEN";
const AI_DISCLOSURE_VERSION = "2";

function hasSeenDisclosure(): boolean {
  if (typeof window === "undefined") return true;
  try {
    const raw = localStorage.getItem(AI_DISCLOSURE_KEY);
    if (!raw) return false;
    const parsed = JSON.parse(raw) as { version?: string };
    return parsed.version === AI_DISCLOSURE_VERSION;
  } catch {
    return false;
  }
}

function markDisclosureSeen(): void {
  try {
    localStorage.setItem(
      AI_DISCLOSURE_KEY,
      JSON.stringify({ version: AI_DISCLOSURE_VERSION, seenAt: new Date().toISOString() }),
    );
  } catch {
    // Storage unavailable — ignore
  }
}

export function AiDisclosureBanner() {
  const t = useTranslations("ai_disclosure");
  const [dismissed, setDismissed] = useState(hasSeenDisclosure);

  const handleDismiss = useCallback(() => {
    markDisclosureSeen();
    setDismissed(true);
  }, []);

  if (dismissed) return null;

  return (
    <div
      role="status"
      aria-live="polite"
      className={cn(
        "no-print fixed bottom-0 inset-x-0 z-[150]",
        "border-t border-amber-500/30 bg-amber-500/10 backdrop-blur-sm",
      )}
    >
      <div className="mx-auto flex max-w-7xl items-start gap-3 px-4 py-3 text-sm sm:items-center">
        <Info className="mt-0.5 size-4 shrink-0 text-amber-600 dark:text-amber-400 sm:mt-0" />
        <p className="flex-1 text-foreground">
          <span className="font-semibold">{t("title")}</span>{" "}
          {t("body")}{" "}
          <a
            href="https://artificialintelligenceact.eu/the-act/"
            target="_blank"
            rel="noreferrer"
            className="underline underline-offset-2 hover:text-foreground"
          >
            {t("learn_more")}
          </a>
        </p>
        <Button
          variant="ghost"
          size="sm"
          className="shrink-0"
          onClick={handleDismiss}
        >
          {t("dismiss")}
        </Button>
      </div>
    </div>
  );
}
