"use client";

import { Info } from "lucide-react";
import { useTranslations } from "next-intl";

import { cn } from "@/lib/utils";
import Link from "next/link";

export type AiNoticeFeature =
  | "default"
  | "map"
  | "ml"
  | "scenarios"
  | "sensitivity"
  | "proposals"
  | "alerts"
  | "analytics";

type AiNoticeBannerProps = {
  feature?: AiNoticeFeature;
  variant?: "info" | "inline";
  className?: string;
};

/** EU AI Act limited-risk disclosure with per-surface i18n (Art. 50). */
export function AiNoticeBanner({
  feature = "default",
  variant = "info",
  className,
}: AiNoticeBannerProps) {
  const t = useTranslations("ai_notice");
  const title = t(`${feature}.title`);
  const body = t(`${feature}.body`);

  return (
    <div
      role="region"
      aria-label={title}
      data-testid="ai-notice"
      data-ai-notice={feature}
      className={cn(
        variant === "inline"
          ? "text-sm text-muted-foreground"
          : "flex items-start gap-3 rounded-lg border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-sm",
        className,
      )}
    >
      {variant === "info" ? (
        <Info className="mt-0.5 size-4 shrink-0 text-amber-600 dark:text-amber-400" />
      ) : null}
      <p className={variant === "inline" ? undefined : "text-foreground"}>
        <span className="font-semibold">{title}</span>{" "}
        {body}{" "}
        <Link
          href="/help/ai-transparency"
          className="underline underline-offset-2 hover:text-foreground"
        >
          {t("learn_more")}
        </Link>
      </p>
    </div>
  );
}

/** @deprecated Use AiNoticeBanner — kept for existing imports. */
export { AiNoticeBanner as AiAdvisoryNotice };
