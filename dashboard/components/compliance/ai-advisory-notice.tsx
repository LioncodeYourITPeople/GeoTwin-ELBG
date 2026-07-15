"use client";

import { Info } from "lucide-react";
import { useTranslations } from "next-intl";

import { cn } from "@/lib/utils";

type AiAdvisoryNoticeProps = {
  className?: string;
};

/** Persistent EU AI Act limited-risk disclosure for AI-powered views. */
export function AiAdvisoryNotice({ className }: AiAdvisoryNoticeProps) {
  const t = useTranslations("ai_disclosure");

  return (
    <div
      role="note"
      aria-label={t("title")}
      className={cn(
        "flex items-start gap-3 rounded-lg border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-sm",
        className,
      )}
    >
      <Info className="mt-0.5 size-4 shrink-0 text-amber-600 dark:text-amber-400" />
      <p className="text-foreground">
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
    </div>
  );
}
