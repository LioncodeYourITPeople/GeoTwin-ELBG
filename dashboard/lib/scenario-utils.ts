/** Shared formatting helpers for scenario UI. */

import type { ImpactSummary } from "@/lib/scenario-types";
import { cn } from "@/lib/utils";

export function isScenarioBriefPath(pathname: string | null | undefined): boolean {
  return Boolean(pathname?.match(/^\/scenarios\/runs\/[^/]+\/brief\/?$/));
}

export function formatTimestamp(value: string | null | undefined): string {
  if (!value) {
    return "—";
  }
  return new Date(value).toLocaleString();
}

export function formatDelta(value: number | null | undefined, suffix = ""): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return "—";
  }
  const sign = value > 0 ? "+" : "";
  return `${sign}${value.toFixed(2)}${suffix}`;
}

export function formatSensitivityPct(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return "—";
  }
  if (Math.abs(value) < 0.05) {
    return "0.0%";
  }
  if (Math.abs(value) < 1) {
    const sign = value > 0 ? "+" : "";
    return `${sign}${value.toFixed(2)}%`;
  }
  const sign = value > 0 ? "+" : "";
  return `${sign}${value.toFixed(1)}%`;
}

export function isNegligibleSensitivityImpact(
  impactPm25Pct: number | null | undefined,
  impactPm25Abs: number,
): boolean {
  if (impactPm25Pct !== null && impactPm25Pct !== undefined && !Number.isNaN(impactPm25Pct)) {
    return Math.abs(impactPm25Pct) < 0.05;
  }
  return Math.abs(impactPm25Abs) < 0.01;
}

export function trendClass(trend: string): string {
  switch (trend) {
    case "improved":
      return "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300";
    case "worsened":
      return "bg-red-500/15 text-red-700 dark:text-red-300";
    default:
      return "bg-muted text-muted-foreground";
  }
}

export function statusClass(status: string): string {
  switch (status) {
    case "success":
      return "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300";
    case "partial":
      return "bg-amber-500/15 text-amber-800 dark:text-amber-200";
    case "failed":
      return "bg-red-500/15 text-red-700 dark:text-red-300";
    default:
      return "bg-muted text-muted-foreground";
  }
}

export function pilotLabel(pilotCase: string): string {
  return pilotCase.charAt(0).toUpperCase() + pilotCase.slice(1);
}

export function impactRowKey(impact: ImpactSummary): string {
  return `${impact.pilot_case}-${impact.horizon_hours}`;
}

export function statusBadgeClass(status: string): string {
  return cn(
    "inline-flex rounded-full px-2 py-0.5 text-xs font-medium capitalize",
    statusClass(status),
  );
}

export function trendBadgeClass(trend: string): string {
  return cn(
    "inline-flex rounded-full px-2 py-0.5 text-xs font-medium capitalize",
    trendClass(trend),
  );
}
