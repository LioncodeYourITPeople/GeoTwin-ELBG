"use client";

import { useMemo } from "react";
import { useTranslations } from "next-intl";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import {
  CHART_AXIS,
  CHART_GRID,
  CHART_TOOLTIP_STYLE,
} from "@/components/analytics/chart-theme";
import type { MetricHistoryPoint } from "@/lib/ml-ops-types";

type MlOpsMetricChartsProps = {
  metricHistory: Record<string, MetricHistoryPoint[]>;
};

function chartPoints(
  points: MetricHistoryPoint[],
): { index: number; value: number; stepLabel: string }[] {
  return points.map((point, index) => ({
    index,
    value: point.value,
    stepLabel:
      point.step !== null && point.step !== undefined
        ? String(point.step)
        : String(index),
  }));
}

function MetricChart({
  metricKey,
  points,
}: {
  metricKey: string;
  points: MetricHistoryPoint[];
}) {
  const data = useMemo(() => chartPoints(points), [points]);
  const hasSteps = points.some((p) => p.step !== null && p.step !== undefined);

  if (data.length <= 1) {
    return (
      <div className="rounded-md border border-border/60 bg-muted/20 px-3 py-2">
        <p className="text-[11px] font-medium text-muted-foreground">{metricKey}</p>
        <p className="font-mono text-lg tabular-nums">{data[0]?.value.toFixed(4) ?? "—"}</p>
      </div>
    );
  }

  return (
    <div className="rounded-md border border-border/60 bg-card px-2 py-2">
      <p className="mb-1 px-1 text-[11px] font-medium text-muted-foreground">
        {metricKey}
      </p>
      <div className="h-[140px] w-full">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 4, right: 8, left: 0, bottom: 0 }}>
            <CartesianGrid {...CHART_GRID} />
            <XAxis
              dataKey={hasSteps ? "stepLabel" : "index"}
              tick={CHART_AXIS.tick}
              axisLine={CHART_AXIS.axisLine}
              tickLine={CHART_AXIS.tickLine}
              fontSize={10}
            />
            <YAxis
              tick={CHART_AXIS.tick}
              axisLine={CHART_AXIS.axisLine}
              tickLine={CHART_AXIS.tickLine}
              fontSize={10}
              width={48}
              tickFormatter={(v: number) =>
                Number.isInteger(v) ? String(v) : v.toFixed(3)
              }
            />
            <Tooltip
              contentStyle={CHART_TOOLTIP_STYLE.contentStyle}
              labelStyle={CHART_TOOLTIP_STYLE.labelStyle}
              itemStyle={CHART_TOOLTIP_STYLE.itemStyle}
            />
            <Line
              type="monotone"
              dataKey="value"
              stroke="var(--chart-1)"
              strokeWidth={2}
              dot={{ r: 2 }}
              activeDot={{ r: 4 }}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

export function MlOpsMetricCharts({ metricHistory }: MlOpsMetricChartsProps) {
  const t = useTranslations("mlops");
  const keys = useMemo(
    () => Object.keys(metricHistory).sort((a, b) => a.localeCompare(b)),
    [metricHistory],
  );

  if (keys.length === 0) {
    return (
      <p className="px-2 py-4 text-xs text-muted-foreground">{t("no_metric_history")}</p>
    );
  }

  return (
    <div className="grid gap-3 p-2 sm:grid-cols-2">
      {keys.map((key) => (
        <MetricChart key={key} metricKey={key} points={metricHistory[key] ?? []} />
      ))}
    </div>
  );
}