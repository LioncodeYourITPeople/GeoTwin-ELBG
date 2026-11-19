"use client";

import { useTranslations } from "next-intl";

import { HEALTH_NAV_DOT_CLASS, type PlatformHealthOverall } from "@/lib/health-nav";
import { cn } from "@/lib/utils";

const STATUS_LABEL_KEY: Record<PlatformHealthOverall, "all_operational" | "degraded" | "unhealthy"> =
  {
    healthy: "all_operational",
    degraded: "degraded",
    unhealthy: "unhealthy",
  };

type HealthNavDotProps = {
  overall: PlatformHealthOverall | null;
  className?: string;
};

export function HealthNavDot({ overall, className }: HealthNavDotProps) {
  const t = useTranslations("health");

  const statusLabel = overall ? t(STATUS_LABEL_KEY[overall]) : t("nav_checking");

  return (
    <span
      className={cn(
        "ml-auto size-2 shrink-0 rounded-full",
        overall ? HEALTH_NAV_DOT_CLASS[overall] : "bg-muted-foreground/30",
        className,
      )}
      title={statusLabel}
      aria-hidden
    />
  );
}