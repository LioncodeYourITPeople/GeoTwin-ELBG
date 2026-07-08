"use client";

import { useMemo } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useTranslations } from "next-intl";

import { ChartWithTable } from "@/components/ui/chart-with-table";
import {
  CHART_AXIS,
  CHART_GRID,
  CHART_TOOLTIP_STYLE,
} from "@/components/analytics/chart-theme";
import type { ImpactSummary } from "@/lib/scenario-types";
import { formatDelta, pilotLabel, trendBadgeClass } from "@/lib/scenario-utils";

type ScenarioImpactChartsProps = {
  impacts: ImpactSummary[];
  compact?: boolean;
};

function chartLabel(impact: ImpactSummary): string {
  return `${pilotLabel(impact.pilot_case)} ${impact.horizon_hours}h`;
}

function deltaBarColor(delta: number): string {
  if (delta < -0.01) {
    return "var(--chart-1)";
  }
  if (delta > 0.01) {
    return "var(--chart-4)";
  }
  return "var(--muted-foreground)";
}

export function ScenarioImpactCharts({
  impacts,
  compact = false,
}: ScenarioImpactChartsProps) {
  const t = useTranslations("scenarios");
  const groupedData = useMemo(
    () =>
      impacts.map((impact) => ({
        label: chartLabel(impact),
        baseline_pm25: impact.baseline_pm25,
        scenario_pm25: impact.scenario_pm25,
        baseline_no2: impact.baseline_no2,
        scenario_no2: impact.scenario_no2,
      })),
    [impacts],
  );

  const deltaData = useMemo(
    () =>
      impacts.map((impact) => ({
        label: chartLabel(impact),
        delta_pm25: impact.delta_pm25,
        delta_no2: impact.delta_no2,
        trend: impact.trend,
      })),
    [impacts],
  );

  const riskRows = useMemo(() => {
    const seen = new Set<string>();
    return impacts.filter((impact) => {
      const key = `${impact.pilot_case}-${impact.horizon_hours}`;
      if (seen.has(key)) {
        return false;
      }
      seen.add(key);
      return true;
    });
  }, [impacts]);

  if (impacts.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">{t("no_impact_data")}</p>
    );
  }

  const chartHeight = compact ? 180 : 220;

  return (
    <div className="space-y-4">
      <ChartWithTable
        title={t("baseline_vs_scenario")}
        ariaLabel={t("baseline_vs_scenario")}
        data={groupedData}
        height={chartHeight}
        columns={[
          { key: "label", header: t("pilot") },
          { key: "baseline_pm25", header: t("baseline_pm25") },
          { key: "scenario_pm25", header: t("scenario_pm25") },
          { key: "baseline_no2", header: t("baseline_no2") },
          { key: "scenario_no2", header: t("scenario_no2") },
        ]}
      >
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={groupedData} margin={{ top: 8, right: 8, left: 0, bottom: 0 }} accessibilityLayer>
            <CartesianGrid {...CHART_GRID} />
            <XAxis dataKey="label" {...CHART_AXIS} interval={0} angle={-20} textAnchor="end" height={50} />
            <YAxis {...CHART_AXIS} width={40} />
            <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
            <Legend wrapperStyle={{ fontSize: 12 }} />
            <Bar dataKey="baseline_pm25" name={t("baseline_pm25")} fill="var(--chart-1)" radius={[4, 4, 0, 0]} />
            <Bar dataKey="scenario_pm25" name={t("scenario_pm25")} fill="var(--chart-2)" radius={[4, 4, 0, 0]} />
            <Bar dataKey="baseline_no2" name={t("baseline_no2")} fill="var(--chart-3)" radius={[4, 4, 0, 0]} />
            <Bar dataKey="scenario_no2" name={t("scenario_no2")} fill="var(--chart-5)" radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </ChartWithTable>

      <ChartWithTable
        title={t("pollution_deltas")}
        ariaLabel={t("pollution_deltas")}
        data={deltaData}
        height={chartHeight}
        columns={[
          { key: "label", header: t("pilot") },
          { key: "delta_pm25", header: t("delta_pm25") },
          { key: "delta_no2", header: t("delta_no2") },
          { key: "trend", header: t("trend") },
        ]}
      >
        <ResponsiveContainer width="100%" height="100%">
          <BarChart
            data={deltaData}
            layout="vertical"
            margin={{ top: 8, right: 8, left: 8, bottom: 0 }}
            accessibilityLayer
          >
            <CartesianGrid {...CHART_GRID} horizontal={false} />
            <XAxis type="number" {...CHART_AXIS} />
            <YAxis type="category" dataKey="label" {...CHART_AXIS} width={88} />
            <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
            <Bar dataKey="delta_pm25" name={t("delta_pm25")} radius={[0, 4, 4, 0]}>
              {deltaData.map((row) => (
                <Cell key={`pm25-${row.label}`} fill={deltaBarColor(row.delta_pm25)} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </ChartWithTable>

      <div className="space-y-2">
        <h4 className="text-sm font-medium">{t("risk_transitions")}</h4>
        <div className="flex flex-wrap gap-2" role="list">
          {riskRows.map((impact) => (
            <div
              key={`${impact.pilot_case}-${impact.horizon_hours}`}
              role="listitem"
              className="rounded-lg border border-border/70 px-3 py-2 text-xs"
            >
              <div className="font-medium">
                {pilotLabel(impact.pilot_case)} · {impact.horizon_hours}h
              </div>
              <div className="mt-1 text-muted-foreground">
                {impact.baseline_risk_level ?? "—"} → {impact.scenario_risk_level ?? "—"}
              </div>
              <span className={`mt-1 inline-flex ${trendBadgeClass(impact.trend)}`}>
                {impact.trend}
              </span>
              <div className="mt-1 font-mono text-xs">
                {t("delta_display", { pm25: formatDelta(impact.delta_pm25), no2: formatDelta(impact.delta_no2) })}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
