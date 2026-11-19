"use client";

import { useTranslations } from "next-intl";
import { Clock, FolderOpen, GitCompare, Hash, Tag } from "lucide-react";

import { MlOpsMetricCharts } from "@/components/ml/ml-ops-metric-charts";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { formatDataPath } from "@/lib/format-data-path";
import type { MlRun } from "@/lib/ml-ops-types";
import { cn } from "@/lib/utils";

function formatTimestamp(value: string | null | undefined): string {
  if (!value) {
    return "—";
  }
  return new Date(value).toLocaleString();
}

function formatMetric(value: unknown): string {
  if (value === null || value === undefined) {
    return "—";
  }
  if (typeof value === "number") {
    return Number.isInteger(value) ? String(value) : value.toFixed(4);
  }
  return String(value);
}

function formatDuration(run: MlRun): string {
  if (!run.created_at || !run.ended_at) {
    return "—";
  }
  const ms = new Date(run.ended_at).getTime() - new Date(run.created_at).getTime();
  if (ms < 0) {
    return "—";
  }
  const seconds = Math.round(ms / 1000);
  if (seconds < 60) {
    return `${seconds}s`;
  }
  const minutes = Math.floor(seconds / 60);
  const rem = seconds % 60;
  return `${minutes}m ${rem}s`;
}

function statusClass(status: string): string {
  switch (status) {
    case "finished":
      return "border-emerald-500/40 bg-emerald-500/10 text-emerald-800 dark:text-emerald-300";
    case "failed":
      return "border-red-500/40 bg-red-500/10 text-red-800 dark:text-red-300";
    case "running":
      return "border-amber-500/40 bg-amber-500/10 text-amber-900 dark:text-amber-200";
    default:
      return "border-border bg-muted text-muted-foreground";
  }
}

type MlOpsRunDetailProps = {
  run: MlRun | null;
  compareRun?: MlRun | null;
  className?: string;
};

function KeyValueTable({
  rows,
  compareRows,
  labels,
}: {
  rows: [string, string][];
  compareRows?: [string, string][];
  labels: { key: string; value: string; compare: string };
}) {
  const compareMap = compareRows ? Object.fromEntries(compareRows) : null;
  if (rows.length === 0) {
    return <p className="px-2 py-3 text-xs text-muted-foreground">—</p>;
  }
  return (
    <div className="max-h-56 overflow-y-auto">
      <table className="w-full text-left text-xs">
        <thead className="sticky top-0 bg-card">
          <tr className="border-b text-[10px] text-muted-foreground">
            <th className="py-1 pr-2 font-medium">{labels.key}</th>
            <th className="py-1 font-medium">{labels.value}</th>
            {compareMap ? (
              <th className="py-1 pl-2 font-medium">{labels.compare}</th>
            ) : null}
          </tr>
        </thead>
        <tbody>
          {rows.map(([key, value]) => (
            <tr key={key} className="border-b border-border/40 last:border-0">
              <td className="py-1.5 pr-2 font-medium text-muted-foreground">{key}</td>
              <td className="py-1.5 font-mono">{value}</td>
              {compareMap ? (
                <td className="py-1.5 pl-2 font-mono text-muted-foreground">
                  {compareMap[key] ?? "—"}
                </td>
              ) : null}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function MlOpsRunDetail({ run, compareRun, className }: MlOpsRunDetailProps) {
  const t = useTranslations("mlops");

  if (!run) {
    return (
      <div
        className={cn(
          "flex min-h-[360px] flex-col items-center justify-center border border-dashed border-border bg-muted/15 p-8 text-center",
          className,
        )}
      >
        <Hash className="mb-3 size-8 text-muted-foreground/50" />
        <p className="text-sm text-muted-foreground">{t("select_run_hint")}</p>
      </div>
    );
  }

  const metricRows = Object.entries(run.metrics ?? {})
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([key, value]) => [key, formatMetric(value)] as [string, string]);
  const compareMetricRows = compareRun
    ? Object.entries(compareRun.metrics ?? {})
        .sort(([a], [b]) => a.localeCompare(b))
        .map(([key, value]) => [key, formatMetric(value)] as [string, string])
    : undefined;

  const paramRows = Object.entries(run.params ?? {})
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([key, value]) => [key, formatMetric(value)] as [string, string]);

  const tagRows = Object.entries(run.tags ?? {})
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([key, value]) => [key, value] as [string, string]);

  const metricHistory = run.metric_history ?? {};
  const kvLabels = {
    key: t("kv_key"),
    value: t("kv_value"),
    compare: t("compare_baseline"),
  };

  return (
    <div
      className={cn(
        "flex min-h-[360px] flex-col overflow-hidden border border-border bg-card shadow-sm",
        className,
      )}
    >
      <div className="border-b border-border/80 bg-muted/30 px-3 py-2.5">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold">
              {run.run_name ?? run.id.slice(0, 12)}
            </p>
            <p className="text-[11px] text-muted-foreground">{run.experiment_name}</p>
          </div>
          <span
            className={cn(
              "inline-flex shrink-0 border px-1.5 py-0.5 text-[11px] font-medium capitalize",
              statusClass(run.status),
            )}
          >
            {run.status}
          </span>
        </div>
        {compareRun ? (
          <p className="mt-2 flex items-center gap-1 text-[11px] text-amber-800 dark:text-amber-200">
            <GitCompare className="size-3" />
            {t("compare_baseline")}: {compareRun.run_name ?? compareRun.id.slice(0, 8)}
          </p>
        ) : null}
        <div className="mt-2 flex flex-wrap gap-3 text-[10px] text-muted-foreground">
          <span className="inline-flex items-center gap-1">
            <Clock className="size-3" />
            {t("duration")}: {formatDuration(run)}
          </span>
          <span className="inline-flex items-center gap-1 font-mono">
            <Hash className="size-3" />
            {run.id.slice(0, 16)}…
          </span>
        </div>
      </div>

      <Tabs defaultValue="metrics" className="flex min-h-0 flex-1 flex-col">
        <TabsList className="h-9 w-full justify-start rounded-none border-b bg-transparent px-2">
          <TabsTrigger value="metrics" className="text-xs">
            {t("detail_metrics")}
          </TabsTrigger>
          <TabsTrigger value="params" className="text-xs">
            {t("detail_params")}
          </TabsTrigger>
          <TabsTrigger value="tags" className="text-xs">
            {t("detail_tags")}
          </TabsTrigger>
          <TabsTrigger value="artifacts" className="text-xs">
            {t("detail_artifacts")}
          </TabsTrigger>
        </TabsList>

        <TabsContent value="metrics" className="mt-0 min-h-0 flex-1 overflow-y-auto">
          <MlOpsMetricCharts metricHistory={metricHistory} />
          {metricRows.length > 0 ? (
            <div className="border-t border-border/60">
              <header className="px-3 py-1.5 text-[11px] font-medium text-muted-foreground">
                {t("detail_metrics")}
              </header>
              <KeyValueTable
                rows={metricRows}
                compareRows={compareMetricRows}
                labels={kvLabels}
              />
            </div>
          ) : null}
        </TabsContent>

        <TabsContent value="params" className="mt-0 flex-1 overflow-y-auto p-0">
          <KeyValueTable rows={paramRows} labels={kvLabels} />
        </TabsContent>

        <TabsContent value="tags" className="mt-0 flex-1 overflow-y-auto p-0">
          <header className="flex items-center gap-1 border-b border-border/50 px-3 py-1.5 text-[11px] font-medium text-muted-foreground">
            <Tag className="size-3" />
            {t("detail_tags")}
          </header>
          <KeyValueTable rows={tagRows} labels={kvLabels} />
        </TabsContent>

        <TabsContent value="artifacts" className="mt-0 flex-1 overflow-y-auto">
          <header className="flex items-center gap-1 border-b border-border/50 px-3 py-1.5 text-[11px] font-medium text-muted-foreground">
            <FolderOpen className="size-3" />
            {t("detail_artifacts")}
          </header>
          <div className="space-y-2 px-3 py-2 text-xs">
            <p>
              <span className="text-muted-foreground">{t("created")}: </span>
              {formatTimestamp(run.created_at)}
            </p>
            <p>
              <span className="text-muted-foreground">{t("ended")}: </span>
              {formatTimestamp(run.ended_at)}
            </p>
            <p className="break-all rounded-md bg-muted/40 p-2 font-mono text-[10px] text-muted-foreground">
              {run.artifact_dir ? formatDataPath(run.artifact_dir) : t("no_artifact_dir")}
            </p>
          </div>
        </TabsContent>
      </Tabs>
    </div>
  );
}