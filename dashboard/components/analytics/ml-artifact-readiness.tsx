"use client";

import { CheckCircle2, CircleDashed, Database, Brain, GitBranch, type LucideIcon } from "lucide-react";
import Link from "next/link";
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

const ARTIFACT_ICONS: Record<string, LucideIcon> = {
  "Training dataset": Database,
  "LSTM forecaster": Brain,
  "Random Forest classifier": GitBranch,
};

type MlArtifactReadinessProps = {
  artifacts: ChartDataPoint[];
  title: string;
  description: string;
};

function artifactIcon(name: string): LucideIcon {
  return ARTIFACT_ICONS[name] ?? Database;
}

export function MlArtifactReadiness({
  artifacts,
  title,
  description,
}: MlArtifactReadinessProps) {
  const t = useTranslations("analytics");
  const tMl = useTranslations("ml");

  const readyCount = artifacts.filter((artifact) => artifact.value === 1).length;
  const totalCount = artifacts.length;
  const progress = totalCount > 0 ? (readyCount / totalCount) * 100 : 0;
  const allReady = totalCount > 0 && readyCount === totalCount;

  return (
    <Card className="border-border/70">
      <CardHeader className="pb-2">
        <div className="flex items-start justify-between gap-3">
          <div className="space-y-1">
            <CardTitle className="text-base">{title}</CardTitle>
            <CardDescription>{description}</CardDescription>
          </div>
          <span
            className={cn(
              "shrink-0 rounded-full border px-2.5 py-0.5 text-xs font-medium tabular-nums",
              allReady
                ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300"
                : "border-border bg-muted text-muted-foreground",
            )}
          >
            {t("ml_artifacts_summary", { ready: readyCount, total: totalCount })}
          </span>
        </div>
        <div
          className="mt-3 h-1.5 overflow-hidden rounded-full bg-muted"
          role="progressbar"
          aria-valuenow={readyCount}
          aria-valuemin={0}
          aria-valuemax={totalCount}
          aria-label={t("ml_artifacts_summary", { ready: readyCount, total: totalCount })}
        >
          <div
            className={cn(
              "h-full rounded-full transition-all",
              allReady ? "bg-emerald-500" : "bg-primary",
            )}
            style={{ width: `${progress}%` }}
          />
        </div>
      </CardHeader>
      <CardContent className="space-y-2 pt-0">
        {artifacts.length === 0 ? (
          <p className="py-4 text-center text-sm text-muted-foreground">{t("ml_artifacts_empty")}</p>
        ) : (
          <ul className="divide-y divide-border/60">
            {artifacts.map((artifact) => {
              const ready = artifact.value === 1;
              const Icon = artifactIcon(artifact.name);
              const StatusIcon = ready ? CheckCircle2 : CircleDashed;

              return (
                <li
                  key={artifact.name}
                  className="flex items-center gap-3 py-3 first:pt-0 last:pb-0"
                >
                  <div
                    className={cn(
                      "flex size-9 shrink-0 items-center justify-center rounded-lg",
                      ready
                        ? "bg-emerald-500/10 text-emerald-700 dark:text-emerald-300"
                        : "bg-muted text-muted-foreground",
                    )}
                  >
                    <Icon className="size-4" />
                  </div>
                  <div className="min-w-0 flex-1 space-y-0.5">
                    <p className="truncate text-sm font-medium">{artifact.name}</p>
                    <p className="text-xs text-muted-foreground">
                      {ready ? tMl("ready") : tMl("not_found_status")}
                    </p>
                  </div>
                  <StatusIcon
                    className={cn(
                      "size-4 shrink-0",
                      ready
                        ? "text-emerald-600 dark:text-emerald-400"
                        : "text-muted-foreground",
                    )}
                    aria-hidden
                  />
                </li>
              );
            })}
          </ul>
        )}
        <p className="pt-1 text-xs text-muted-foreground">
          <Link href="/ml" className="font-medium text-primary hover:underline">
            {t("ml_artifacts_manage")}
          </Link>
        </p>
      </CardContent>
    </Card>
  );
}
