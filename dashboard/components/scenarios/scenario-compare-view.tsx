"use client";

import { useMemo, useState } from "react";
import { Download, GitCompare, LoaderCircle, Trophy } from "lucide-react";
import { useTranslations } from "next-intl";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { ChartWithTable } from "@/components/ui/chart-with-table";
import {
  CHART_AXIS,
  CHART_GRID,
  CHART_TOOLTIP_STYLE,
} from "@/components/analytics/chart-theme";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import type { ImpactSummary, ScenarioCompareResponse, ScenarioRun } from "@/lib/scenario-types";
import {
  compareRuns,
  downloadCompareExport,
} from "@/lib/scenarios";
import {
  formatDelta,
  impactRowKey,
  pilotLabel,
  trendBadgeClass,
} from "@/lib/scenario-utils";
import { cn } from "@/lib/utils";

const MAX_COMPARE = 3;

type ScenarioCompareViewProps = {
  runs: ScenarioRun[];
  onError?: (message: string) => void;
};

function deltaBarColor(delta: number): string {
  if (delta < -0.01) {
    return "var(--chart-1)";
  }
  if (delta > 0.01) {
    return "var(--chart-4)";
  }
  return "var(--muted-foreground)";
}

function matrixRows(
  baselineImpacts: ImpactSummary[],
  entries: ScenarioCompareResponse["entries"],
): Array<{
  key: string;
  pilot_case: string;
  horizon_hours: number;
  baseline: ImpactSummary | undefined;
  scenarios: Map<string, ImpactSummary>;
}> {
  const keys = new Set<string>();
  for (const impact of baselineImpacts) {
    keys.add(impactRowKey(impact));
  }
  for (const entry of entries) {
    for (const impact of entry.impacts) {
      keys.add(impactRowKey(impact));
    }
  }

  return [...keys].sort().map((key) => {
    const [pilot_case, horizon] = key.split("-");
    const horizon_hours = Number.parseInt(horizon, 10);
    const scenarios = new Map<string, ImpactSummary>();
    for (const entry of entries) {
      const match = entry.impacts.find(
        (impact) =>
          impact.pilot_case === pilot_case && impact.horizon_hours === horizon_hours,
      );
      if (match) {
        scenarios.set(entry.run_id, match);
      }
    }
    return {
      key,
      pilot_case,
      horizon_hours,
      baseline: baselineImpacts.find(
        (impact) =>
          impact.pilot_case === pilot_case && impact.horizon_hours === horizon_hours,
      ),
      scenarios,
    };
  });
}

export function ScenarioCompareView({ runs, onError }: ScenarioCompareViewProps) {
  const t = useTranslations("scenarios");
  const [baselineRunId, setBaselineRunId] = useState("");
  const [compareRunIds, setCompareRunIds] = useState<string[]>([]);
  const [comparison, setComparison] = useState<ScenarioCompareResponse | null>(null);
  const [isComparing, setIsComparing] = useState(false);
  const [isExporting, setIsExporting] = useState(false);

  const baselineRun = useMemo(
    () => runs.find((run) => run.run_id === baselineRunId) ?? null,
    [runs, baselineRunId],
  );

  const toggleCompareRun = (runId: string) => {
    if (runId === baselineRunId) {
      return;
    }
    setCompareRunIds((current) => {
      if (current.includes(runId)) {
        return current.filter((id) => id !== runId);
      }
      if (current.length >= MAX_COMPARE) {
        onError?.(`Select at most ${MAX_COMPARE} scenarios to compare.`);
        return current;
      }
      return [...current, runId];
    });
  };

  const handleCompare = async () => {
    if (!baselineRunId) {
      onError?.("Select a baseline run.");
      return;
    }
    if (compareRunIds.length === 0) {
      onError?.("Select at least one scenario run to compare.");
      return;
    }
    setIsComparing(true);
    try {
      const result = await compareRuns(baselineRunId, compareRunIds);
      setComparison(result);
    } catch (error) {
      onError?.(error instanceof Error ? error.message : "Compare failed");
    } finally {
      setIsComparing(false);
    }
  };

  const rows = comparison
    ? matrixRows(baselineRun?.impacts ?? [], comparison.entries)
    : [];

  const winnerId = comparison?.ranked_by_pm25_improvement[0] ?? null;

  return (
    <div className="space-y-4">
      <div className="grid gap-4 md:grid-cols-2">
        <div className="space-y-2">
          <Label htmlFor="baseline-run">{t('baseline_run')}</Label>
          <select
            id="baseline-run"
            className="h-9 w-full rounded-md border border-input bg-transparent px-3 text-sm"
            value={baselineRunId}
            onChange={(event) => {
              setBaselineRunId(event.target.value);
              setCompareRunIds((current) =>
                current.filter((id) => id !== event.target.value),
              );
              setComparison(null);
            }}
          >
            <option value="">{t('select_baseline_placeholder')}</option>
            {runs.map((run) => (
              <option key={run.run_id} value={run.run_id}>
                {run.scenario_name} ({run.run_id.slice(0, 8)})
              </option>
            ))}
          </select>
        </div>
        <div className="space-y-2">
          <Label>{t('scenarios_to_compare', { max: MAX_COMPARE })}</Label>
          <div className="max-h-40 space-y-2 overflow-y-auto rounded-md border border-border/70 p-3">
            {runs.length === 0 ? (
              <p className="text-sm text-muted-foreground">{t('no_runs_available')}</p>
            ) : (
              runs
                .filter((run) => run.run_id !== baselineRunId)
                .map((run) => (
                  <label key={run.run_id} className="flex items-center gap-2 text-sm">
                    <input
                      type="checkbox"
                      checked={compareRunIds.includes(run.run_id)}
                      onChange={() => toggleCompareRun(run.run_id)}
                    />
                    {run.scenario_name}
                    <span className="font-mono text-xs text-muted-foreground">
                      {run.run_id.slice(0, 8)}
                    </span>
                  </label>
                ))
            )}
          </div>
          {compareRunIds.length > 0 ? (
            <div className="flex flex-wrap gap-2">
              {compareRunIds.map((runId) => {
                const run = runs.find((item) => item.run_id === runId);
                return (
                  <span
                    key={runId}
                    className="rounded-full border border-border px-2 py-0.5 text-xs"
                  >
                    {run?.scenario_name ?? runId.slice(0, 8)}
                  </span>
                );
              })}
            </div>
          ) : null}
        </div>
      </div>

      <div className="flex flex-wrap gap-2">
        <Button type="button" onClick={() => void handleCompare()} disabled={isComparing}>
          {isComparing ? (
            <LoaderCircle className="size-4 animate-spin" />
          ) : (
            <GitCompare className="size-4" />
          )}
          {t('compare_selected')}
        </Button>
        {comparison ? (
          <Button
            type="button"
            variant="outline"
            disabled={isExporting}
            onClick={() => {
              setIsExporting(true);
              void downloadCompareExport(comparison.baseline_run_id, compareRunIds)
                .catch((error) => {
                  onError?.(
                    error instanceof Error ? error.message : "Compare export failed",
                  );
                })
                .finally(() => setIsExporting(false));
            }}
          >
            <Download className="size-4" />
            {t('csv')}
          </Button>
        ) : null}
      </div>

      {comparison ? (
        <div className="space-y-4">
          <p className="text-sm text-muted-foreground">
            {t('baseline_label', { name: comparison.baseline_scenario_name })}
          </p>

          {winnerId ? (
            <Alert>
              <Trophy className="size-4" />
              <AlertTitle>{t('best_pm25_improvement')}</AlertTitle>
              <AlertDescription>
                {comparison.entries.find((entry) => entry.run_id === winnerId)?.scenario_name ??
                  winnerId}
              </AlertDescription>
            </Alert>
          ) : null}

          <div className="overflow-x-auto rounded-lg border border-border/70">
            <table className="w-full min-w-[720px] text-left text-sm">
              <thead className="bg-muted/40 text-xs uppercase tracking-wide text-muted-foreground">
                <tr>
                  <th className="px-3 py-2">{t('pilot_horizon_header')}</th>
                  <th className="px-3 py-2">{t('baseline_delta_pm25')}</th>
                  {comparison.entries.map((entry) => (
                    <th
                      key={entry.run_id}
                      className={cn(
                        "px-3 py-2",
                        entry.run_id === winnerId && "bg-emerald-500/10",
                      )}
                    >
                      {entry.scenario_name}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr key={row.key} className="border-t border-border/50">
                    <td className="px-3 py-2 font-medium">
                      {pilotLabel(row.pilot_case)} · {row.horizon_hours}h
                    </td>
                    <td className="px-3 py-2 font-mono text-xs">
                      {formatDelta(row.baseline?.delta_pm25)}
                    </td>
                    {comparison.entries.map((entry) => {
                      const impact = row.scenarios.get(entry.run_id);
                      return (
                        <td
                          key={entry.run_id}
                          className={cn(
                            "px-3 py-2",
                            entry.run_id === winnerId && "bg-emerald-500/5",
                          )}
                        >
                          <div className="font-mono text-xs">
                            {formatDelta(impact?.delta_pm25)}
                          </div>
                          {impact ? (
                            <span className={trendBadgeClass(impact.trend)}>
                              {impact.trend}
                            </span>
                          ) : (
                            <span className="text-muted-foreground">—</span>
                          )}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="grid gap-4 lg:grid-cols-2 xl:grid-cols-3">
            {comparison.entries.map((entry) => {
              const chartData = entry.impacts.map((impact) => ({
                label: `${pilotLabel(impact.pilot_case)} ${impact.horizon_hours}h`,
                delta_pm25: impact.delta_pm25,
              }));
              return (
                <div
                  key={entry.run_id}
                  className={cn(
                    "rounded-lg border border-border/70 p-3",
                    entry.run_id === winnerId && "border-emerald-500/40",
                  )}
                >
                  <h4 className="mb-2 text-sm font-medium">{entry.scenario_name}</h4>
                  <ChartWithTable
                    title={entry.scenario_name}
                    ariaLabel={`${entry.scenario_name} ${t("pollution_deltas")}`}
                    data={chartData}
                    height={176}
                    columns={[
                      { key: "label", header: t("pilot") },
                      { key: "delta_pm25", header: t("delta_pm25") },
                    ]}
                  >
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart
                        data={chartData}
                        layout="vertical"
                        margin={{ top: 4, right: 4, left: 4, bottom: 0 }}
                        accessibilityLayer
                      >
                        <CartesianGrid {...CHART_GRID} horizontal={false} />
                        <XAxis type="number" {...CHART_AXIS} />
                        <YAxis type="category" dataKey="label" {...CHART_AXIS} width={72} />
                        <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
                        <Bar dataKey="delta_pm25" name="Δ PM2.5" radius={[0, 4, 4, 0]}>
                          {chartData.map((row) => (
                            <Cell
                              key={`${entry.run_id}-${row.label}`}
                              fill={deltaBarColor(row.delta_pm25)}
                            />
                          ))}
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  </ChartWithTable>
                </div>
              );
            })}
          </div>

          <div className="overflow-x-auto rounded-lg border border-border/70">
            <table className="w-full min-w-[560px] text-left text-sm">
              <thead className="bg-muted/40 text-xs uppercase tracking-wide text-muted-foreground">
                <tr>
                  <th className="px-3 py-2">{t('rank')}</th>
                  <th className="px-3 py-2">{t('scenario')}</th>
                  <th className="px-3 py-2">{t('avg_delta_pm25')}</th>
                  <th className="px-3 py-2">{t('avg_delta_no2')}</th>
                  <th className="px-3 py-2">{t('improved')}</th>
                  <th className="px-3 py-2">{t('worsened')}</th>
                </tr>
              </thead>
              <tbody>
                {comparison.ranked_by_pm25_improvement.map((runId, index) => {
                  const entry = comparison.entries.find((item) => item.run_id === runId);
                  if (!entry) {
                    return null;
                  }
                  return (
                    <tr
                      key={runId}
                      className={cn(
                        "border-t border-border/50",
                        runId === winnerId && "bg-emerald-500/5",
                      )}
                    >
                      <td className="px-3 py-2">{index + 1}</td>
                      <td className="px-3 py-2 font-medium">{entry.scenario_name}</td>
                      <td className="px-3 py-2 font-mono text-xs">
                        {formatDelta(entry.avg_delta_pm25)}
                      </td>
                      <td className="px-3 py-2 font-mono text-xs">
                        {formatDelta(entry.avg_delta_no2)}
                      </td>
                      <td className="px-3 py-2">{entry.improved_count}</td>
                      <td className="px-3 py-2">{entry.worsened_count}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      ) : null}
    </div>
  );
}
