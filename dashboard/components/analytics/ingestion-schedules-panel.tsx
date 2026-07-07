"use client";

import {
  BarChart3,
  Brain,
  Clock,
  Database,
  FileSpreadsheet,
  GitBranch,
  Layers,
  MapPinned,
  Network,
  Wind,
  type LucideIcon,
} from "lucide-react";
import { useTranslations } from "next-intl";

import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import type { ChartDataPoint } from "@/lib/analytics-types";
import { cn } from "@/lib/utils";

const SOURCE_ICONS: Record<string, LucideIcon> = {
  cams: Wind,
  eea: Database,
  osm: MapPinned,
  eurostat: BarChart3,
  sentinel: Layers,
  openeo: Layers,
  scorpio: Network,
  ml: Brain,
  reports: FileSpreadsheet,
};

const CRON_LABELS: Record<string, string> = {
  "0 */6 * * *": "Every 6 hours",
  "30 2 * * *": "Daily at 02:30 UTC",
  "0 3 * * 0": "Weekly on Sunday at 03:00 UTC",
  "0 4 1 * *": "Monthly on the 1st at 04:00 UTC",
  "15 */12 * * *": "Every 12 hours at :15",
  "0 5 * * 1": "Weekly on Monday at 05:00 UTC",
  "0 6 * * *": "Daily at 06:00 UTC",
  "30 6 * * 1": "Weekly on Monday at 06:30 UTC",
  "30 6 * * *": "Daily at 06:30 UTC",
  "0 7 * * 1": "Weekly on Monday at 07:00 UTC",
  "0 8 * * 1": "Weekly on Monday at 08:00 UTC",
};

type IngestionSchedulesPanelProps = {
  schedules: ChartDataPoint[];
  title: string;
  description: string;
};

function scheduleIcon(source: string | null | undefined): LucideIcon {
  if (source && SOURCE_ICONS[source]) {
    return SOURCE_ICONS[source];
  }
  return GitBranch;
}

function scheduleLabel(cron: string | null | undefined, t: (key: string) => string): string {
  if (!cron) {
    return t("ingestion_schedule_unknown");
  }
  return CRON_LABELS[cron] ?? cron;
}

export function IngestionSchedulesPanel({
  schedules,
  title,
  description,
}: IngestionSchedulesPanelProps) {
  const t = useTranslations("analytics");

  return (
    <Card className="border-border/70">
      <CardHeader className="pb-2">
        <div className="flex items-start justify-between gap-3">
          <div className="space-y-1">
            <CardTitle className="text-base">{title}</CardTitle>
            <CardDescription>{description}</CardDescription>
          </div>
          <span className="shrink-0 rounded-full border border-border bg-muted px-2.5 py-0.5 text-xs font-medium tabular-nums text-muted-foreground">
            {t("ingestion_schedules_summary", { count: schedules.length })}
          </span>
        </div>
      </CardHeader>
      <CardContent className="pt-0">
        {schedules.length === 0 ? (
          <p className="py-4 text-center text-sm text-muted-foreground">
            {t("ingestion_schedules_empty")}
          </p>
        ) : (
          <ul className="divide-y divide-border/60">
            {schedules.map((job) => {
              const Icon = scheduleIcon(job.metric);
              const cron = job.category ?? null;
              const source = job.metric ?? null;

              return (
                <li
                  key={`${job.name}-${cron ?? "unknown"}`}
                  className="flex items-start gap-3 py-3 first:pt-0 last:pb-0"
                >
                  <div className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
                    <Icon className="size-4" />
                  </div>
                  <div className="min-w-0 flex-1 space-y-1">
                    <p className="text-sm font-medium leading-snug">{job.name}</p>
                    <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                      <span className="inline-flex items-center gap-1">
                        <Clock className="size-3 shrink-0" aria-hidden />
                        {scheduleLabel(cron, t)}
                      </span>
                      {source ? (
                        <span className="rounded-full border border-border px-2 py-0.5 font-medium uppercase tracking-wide">
                          {source}
                        </span>
                      ) : null}
                    </div>
                    {cron && !CRON_LABELS[cron] ? (
                      <p className="font-mono text-[11px] text-muted-foreground">{cron}</p>
                    ) : null}
                  </div>
                  <span
                    className={cn(
                      "shrink-0 rounded-full border px-2 py-0.5 text-xs font-medium",
                      "border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
                    )}
                  >
                    {t("ingestion_scheduled")}
                  </span>
                </li>
              );
            })}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
