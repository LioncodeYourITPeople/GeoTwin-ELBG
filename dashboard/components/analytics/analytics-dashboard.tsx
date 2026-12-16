"use client";

import { useCallback, useMemo, useState } from "react";
import {
  Activity,
  BarChart3,
  Brain,
  Database,
  Download,
  GitBranch,
  Layers,
  LoaderCircle,
  MapPinned,
  Network,
  Wind,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { ChartWithTable } from "@/components/ui/chart-with-table";
import { AiNoticeBanner } from "@/components/compliance/ai-notice-banner";
import { IngestionSchedulesPanel } from "@/components/analytics/ingestion-schedules-panel";
import { KpiEvidencePanel } from "@/components/analytics/kpi-evidence-panel";
import { MlArtifactReadiness } from "@/components/analytics/ml-artifact-readiness";
import { DataHealthPanel } from "@/components/data-health/data-health-panel";
import {
  CHART_AXIS,
  CHART_GRID,
  CHART_TOOLTIP_STYLE,
  chartColor,
} from "@/components/analytics/chart-theme";
import { ReportsPanel } from "@/components/analytics/reports-panel";
import { PageHeader } from "@/components/page-header";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { FilterSelect } from "@/components/ui/filter-select";
import { Separator } from "@/components/ui/separator";
import type {
  AnalyticsWindowDays,
  MunicipalReportList,
  PlatformAnalytics,
  RegionalComparisonRow,
  RegionalTrendPoint,
} from "@/lib/analytics-types";
import { ANALYTICS_WINDOW_DAYS } from "@/lib/analytics-types";
import type { PlatformHealth, ServiceStatus } from "@/lib/health-types";
import {
  canExportAnalytics,
  PROFILE_DESC_TKEYS,
  PROFILE_TKEYS,
  userIsAdmin,
} from "@/lib/roles";
import { highlightIconClass } from "@/lib/theme-highlights";
import type { AuthUser } from "@/lib/session";
import { useTranslations } from "next-intl";
import { cn } from "@/lib/utils";

type AnalyticsDashboardProps = {
  analytics: PlatformAnalytics;
  health: PlatformHealth;
  user: AuthUser;
  reports: MunicipalReportList;
  loadError?: string | null;
  days: AnalyticsWindowDays;
  onDaysChange: (days: AnalyticsWindowDays) => void;
  refreshing?: boolean;
};

type KpiCard = {
  label: string;
  value: string;
  description: string;
  icon: LucideIcon;
};

function formatNumber(value: number): string {
  return value.toLocaleString();
}

function formatPollutant(value: number | null | undefined): string {
  if (value === null || value === undefined) {
    return "—";
  }
  return value.toFixed(1);
}

function pivotRegionalTrends(points: RegionalTrendPoint[]) {
  const dates = [...new Set(points.map((point) => point.name))];
  const regions = [...new Set(points.map((point) => point.region))];
  return dates.map((name) => {
    const row: Record<string, string | number> = { name };
    for (const region of regions) {
      row[region] =
        points.find((point) => point.name === name && point.region === region)?.value ?? 0;
    }
    return row;
  });
}

function buildRegionalKpiCards(
  rows: RegionalComparisonRow[],
  profile: PlatformAnalytics["profile"],
  days: number,
  t: (key: string, values?: Record<string, string | number | Date>) => string,
): KpiCard[] {
  const primary = rows[0];
  if (!primary) {
    return [];
  }

  if (profile === "research" && rows.length > 1) {
    const totalObs = rows.reduce((sum, row) => sum + row.observations, 0);
    const avgPm25 =
      rows.reduce((sum, row) => sum + (row.pm25_avg ?? 0), 0) / rows.length;
    return [
      {
        label: t('pilot_municipalities'),
        value: String(rows.length),
        description: t('pilot_muni_desc'),
        icon: MapPinned,
      },
      {
        label: t('combined_obs'),
        value: formatNumber(totalObs),
        description: t('combined_obs_desc', { days }),
        icon: Database,
      },
      {
        label: t('avg_pm25'),
        value: `${avgPm25.toFixed(1)} µg/m³`,
        description: t('avg_pm25_desc'),
        icon: Wind,
      },
      {
        label: t('raster_layers'),
        value: formatNumber(rows.reduce((sum, row) => sum + row.raster_layers, 0)),
        description: t('raster_layers_desc'),
        icon: Layers,
      },
    ];
  }

  return [
    {
      label: t('pm25_avg_window', { days }),
      value: `${formatPollutant(primary.pm25_avg)} µg/m³`,
      description: t('pm25_avg_window_desc', { municipality: primary.municipality }),
      icon: Wind,
    },
    {
      label: t('no2_avg_window', { days }),
      value: `${formatPollutant(primary.no2_avg)} µg/m³`,
      description: t('no2_avg_window_desc', { municipality: primary.municipality }),
      icon: Activity,
    },
    {
      label: t('pm10_avg_window', { days }),
      value: `${formatPollutant(primary.pm10_avg)} µg/m³`,
      description: t('pm10_avg_window_desc', { municipality: primary.municipality }),
      icon: Wind,
    },
    {
      label: t('o3_avg_window', { days }),
      value: `${formatPollutant(primary.o3_avg)} µg/m³`,
      description: t('o3_avg_window_desc', { municipality: primary.municipality }),
      icon: Activity,
    },
    {
      label: t('observations'),
      value: formatNumber(primary.observations),
      description: t('observations_desc'),
      icon: Database,
    },
    {
      label: t('raster_env'),
      value: formatNumber(primary.raster_layers),
      description: t('raster_env_desc'),
      icon: Layers,
    },
    {
      label: t('live_entities'),
      value: formatNumber(primary.live_entities),
      description: t('live_entities_desc'),
      icon: Network,
    },
    {
      label: t('vulnerability_idx'),
      value: formatPollutant(primary.vulnerability_avg),
      description: t('vulnerability_idx_desc'),
      icon: MapPinned,
    },
  ];
}

function buildAdminKpiCards(summary: PlatformAnalytics["summary"], t: (key: string) => string): KpiCard[] {
  return [
    {
      label: t('open_datasets'),
      value: formatNumber(summary.open_datasets),
      description: t('open_datasets_desc'),
      icon: BarChart3,
    },
    {
      label: t('ml_artifacts_kpi'),
      value: `${summary.ml_artifacts_ready}/${summary.ml_artifacts_total}`,
      description: t('ml_artifacts_kpi_desc'),
      icon: Brain,
    },
    {
      label: t('ingestion_pipelines'),
      value: `${summary.ingestion_jobs} jobs · ${summary.pipeline_graphs} graphs`,
      description: t('ingestion_pipelines_desc'),
      icon: GitBranch,
    },
  ];
}

function healthStatusLabel(status: ServiceStatus, t: (key: string) => string): string {
  if (status === "ok") {
    return t('operational');
  }
  if (status === "not_configured") {
    return "Not configured";
  }
  return "Unavailable";
}

function buildHealthBreakdown(health: PlatformHealth, t: (key: string) => string) {
  const counts = new Map<string, number>();
  for (const item of [...health.services, ...health.sources]) {
    const label = healthStatusLabel(item.status, t);
    counts.set(label, (counts.get(label) ?? 0) + 1);
  }
  return Array.from(counts.entries()).map(([name, value]) => ({ name, value }));
}

function buildEntityComparison(analytics: PlatformAnalytics) {
  const live = new Map(
    analytics.live_by_entity_type.map((point) => [point.name, point.value]),
  );
  const historized = new Map(
    analytics.historized_by_entity_type.map((point) => [point.name, point.value]),
  );
  const names = new Set([...live.keys(), ...historized.keys()]);

  return Array.from(names).map((name) => ({
    name: name.replace("AirQualityObserved", "AQO").replace("WeatherObserved", "Weather"),
    live: live.get(name) ?? 0,
    historized: historized.get(name) ?? 0,
  }));
}

function buildComparisonChartData(rows: RegionalComparisonRow[]) {
  return rows.map((row) => ({
    municipality: row.municipality,
    "PM2.5 avg": row.pm25_avg ?? 0,
    "NO₂ avg": row.no2_avg ?? 0,
    "PM10 avg": row.pm10_avg ?? 0,
    "O₃ avg": row.o3_avg ?? 0,
  }));
}

function ChartCard({
  title,
  description,
  children,
  className,
}: {
  title: string;
  description: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <Card className={cn("border-border/70", className)}>
      <CardHeader className="pb-2">
        <CardTitle className="text-base">{title}</CardTitle>
        <CardDescription>{description}</CardDescription>
      </CardHeader>
      <CardContent className="h-[280px] min-h-[280px] pt-0">{children}</CardContent>
    </Card>
  );
}

function KpiGrid({ cards }: { cards: KpiCard[] }) {
  return (
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
      {cards.map((card, index) => (
        <Card key={card.label} className="border-border/70">
          <CardHeader className="flex flex-row items-start justify-between space-y-0 pb-2">
            <div className="space-y-1">
              <CardDescription>{card.label}</CardDescription>
              <CardTitle className="text-2xl tabular-nums">{card.value}</CardTitle>
            </div>
            <div
              className={cn(
                "flex size-9 shrink-0 items-center justify-center rounded-lg",
                highlightIconClass(index),
              )}
            >
              <card.icon className="size-4" />
            </div>
          </CardHeader>
          <CardContent>
            <p className="text-xs text-muted-foreground">{card.description}</p>
          </CardContent>
        </Card>
      ))}
    </div>
  );
}

export function AnalyticsDashboard({
  analytics,
  health,
  user,
  reports,
  loadError,
  days,
  onDaysChange,
  refreshing = false,
}: AnalyticsDashboardProps) {
  const t = useTranslations("analytics");
  const tr = useTranslations("roles");
  const [exporting, setExporting] = useState(false);
  const windowDays = analytics.window_days || days;
  const regionalKpis = buildRegionalKpiCards(
    analytics.regional_comparison,
    analytics.profile,
    windowDays,
    t,
  );
  const adminKpis = analytics.show_platform_operations
    ? buildAdminKpiCards(analytics.summary, t)
    : [];
  const trendData = useMemo(
    () => pivotRegionalTrends(analytics.regional_observation_trends),
    [analytics.regional_observation_trends],
  );
  const trendRegions = useMemo(
    () => [...new Set(analytics.regional_observation_trends.map((point) => point.region))],
    [analytics.regional_observation_trends],
  );
  const comparisonData = buildComparisonChartData(analytics.regional_comparison);
  const entityComparison = buildEntityComparison(analytics);
  const healthBreakdown = buildHealthBreakdown(health, t);
  const showRegionalComparison = analytics.regional_comparison.length > 1;
  const isAdmin = userIsAdmin(user.roles);

  const exportCsv = useCallback(async () => {
    setExporting(true);
    try {
      const params = new URLSearchParams({ days: String(days) });
      if (analytics.primary_pilot_case) {
        params.set("pilot_case", analytics.primary_pilot_case);
      }
      const response = await fetch(
        `/api/backend/api/platform/analytics/export?${params.toString()}`,
      );
      if (!response.ok) {
        throw new Error("Export failed");
      }
      const blob = await response.blob();
      const disposition = response.headers.get("Content-Disposition") ?? "";
      const match = disposition.match(/filename="([^"]+)"/);
      const filename = match?.[1] ?? "geotwin-analytics.csv";
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = filename;
      anchor.click();
      URL.revokeObjectURL(url);
    } finally {
      setExporting(false);
    }
  }, [analytics.primary_pilot_case, days]);

  const overallHealthLabel =
    health.overall === "healthy"
      ? "All systems operational"
      : health.overall === "degraded"
        ? "Degraded performance"
        : "Critical issues detected";

  return (
    <>
      <PageHeader
        icon={BarChart3}
        title={tr(PROFILE_TKEYS[analytics.profile])}
        description={tr(PROFILE_DESC_TKEYS[analytics.profile])}
        meta={
          analytics.profile === "municipal" && analytics.primary_pilot_case
            ? t('pilot', { pilot: analytics.regional_comparison[0]?.municipality ?? analytics.primary_pilot_case })
            : analytics.show_platform_operations
              ? t('last_health', { time: new Date(health.checkedAt).toLocaleString(), status: overallHealthLabel })
              : t('regions', { regions: analytics.allowed_pilot_cases.join(", ") })
        }
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <FilterSelect
              label={t("window_label")}
              className="rounded-md border border-border bg-background px-2 py-1 text-sm"
              value={String(days)}
              disabled={refreshing}
              onChange={(event) => {
                const next = Number(event.target.value) as AnalyticsWindowDays;
                if ((ANALYTICS_WINDOW_DAYS as readonly number[]).includes(next)) {
                  onDaysChange(next);
                }
              }}
            >
              {ANALYTICS_WINDOW_DAYS.map((value) => (
                <option key={value} value={value}>
                  {t("window_option", { days: value })}
                </option>
              ))}
            </FilterSelect>
            {refreshing ? (
              <LoaderCircle className="size-4 animate-spin text-muted-foreground" />
            ) : null}
            {canExportAnalytics(user.roles) ? (
              <Button size="sm" onClick={exportCsv} disabled={exporting || refreshing}>
                {exporting ? (
                  <LoaderCircle className="size-4 animate-spin" />
                ) : (
                  <Download className="size-4" />
                )}
                {t("export_csv")}
              </Button>
            ) : null}
          </div>
        }
      />

      <AiNoticeBanner feature="analytics" />

      {loadError ? (
        <Alert variant="destructive" className="mb-8">
          <AlertTitle>{t('unavailable_title')}</AlertTitle>
          <AlertDescription>{t('unavailable_desc')}</AlertDescription>
        </Alert>
      ) : null}

      <Separator className="my-8" />

      <section className="space-y-4">
        <div className="space-y-1">
          <h2 className="text-xl font-semibold tracking-tight">{t('key_indicators')}</h2>
          <p className="text-sm text-muted-foreground">
            {analytics.profile === "municipal"
              ? t("env_kpis", { days: windowDays })
              : t("regional_kpis", { days: windowDays })}
          </p>
        </div>
        <KpiGrid cards={regionalKpis} />
        {adminKpis.length > 0 ? (
          <div className="grid gap-4 md:grid-cols-3">
            {adminKpis.map((card, index) => (
              <Card key={card.label} className="border-border/70">
                <CardHeader className="flex flex-row items-start justify-between space-y-0 pb-2">
                  <div className="space-y-1">
                    <CardDescription>{card.label}</CardDescription>
                    <CardTitle className="text-xl tabular-nums">{card.value}</CardTitle>
                  </div>
                  <div
                    className={cn(
                      "flex size-9 shrink-0 items-center justify-center rounded-lg",
                      highlightIconClass(index),
                    )}
                  >
                    <card.icon className="size-4" />
                  </div>
                </CardHeader>
                <CardContent>
                  <p className="text-xs text-muted-foreground">{card.description}</p>
                </CardContent>
              </Card>
            ))}
          </div>
        ) : null}
      </section>

      <Separator className="my-8" />

      <section className="grid gap-4 lg:grid-cols-2">
        <Card className="border-border/70 lg:col-span-2">
          <CardHeader className="pb-2">
            <CardTitle className="text-base">{t("obs_trend_title")}</CardTitle>
            <CardDescription>{t("obs_trend_desc", { days: windowDays })}</CardDescription>
          </CardHeader>
          <CardContent className="pt-0">
            <ChartWithTable
              ariaLabel={t("obs_trend_desc", { days: windowDays })}
              data={trendData}
              height={280}
              columns={[
                { key: "name", header: t("obs_trend_title") },
                ...trendRegions.map((region) => ({
                  key: region,
                  header: region,
                })),
              ]}
            >
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={trendData} margin={{ top: 8, right: 8, left: 0, bottom: 0 }} accessibilityLayer>
                  <CartesianGrid {...CHART_GRID} />
                  <XAxis dataKey="name" {...CHART_AXIS} />
                  <YAxis {...CHART_AXIS} allowDecimals={false} width={36} />
                  <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  {trendRegions.map((region, index) => (
                    <Line
                      key={region}
                      type="monotone"
                      dataKey={region}
                      stroke={chartColor(index)}
                      strokeWidth={2}
                      dot={false}
                    />
                  ))}
                </LineChart>
              </ResponsiveContainer>
            </ChartWithTable>
          </CardContent>
        </Card>

        {showRegionalComparison ? (
          <ChartCard
            title={t('regional_comp_title')}
            description={t("regional_comp_desc", { days: windowDays })}
            className="lg:col-span-2"
          >
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={comparisonData} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                <CartesianGrid {...CHART_GRID} />
                <XAxis dataKey="municipality" {...CHART_AXIS} />
                <YAxis {...CHART_AXIS} width={40} />
                <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="PM2.5 avg" fill="var(--chart-1)" radius={[4, 4, 0, 0]} />
                <Bar dataKey="NO₂ avg" fill="var(--chart-2)" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </ChartCard>
        ) : null}

        <ChartCard
          title={t('raster_by_muni_title')}
          description={t('raster_by_muni_desc')}
        >
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={analytics.layers_by_pilot_region} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
              <CartesianGrid {...CHART_GRID} />
              <XAxis dataKey="name" {...CHART_AXIS} />
              <YAxis {...CHART_AXIS} allowDecimals={false} width={36} />
              <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
              <Bar dataKey="value" name="Layers" radius={[4, 4, 0, 0]}>
                {analytics.layers_by_pilot_region.map((_, index) => (
                  <Cell key={`region-layer-${index}`} fill={chartColor(index)} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard
          title={t('pollutant_by_muni_title')}
          description={t("pollutant_by_muni_desc", { days: windowDays })}
        >
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={analytics.pollutant_kpis} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
              <CartesianGrid {...CHART_GRID} />
              <XAxis dataKey="name" {...CHART_AXIS} />
              <YAxis {...CHART_AXIS} width={40} />
              <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
              <Bar dataKey="value" name="µg/m³" radius={[4, 4, 0, 0]}>
                {analytics.pollutant_kpis.map((point) => (
                  <Cell
                    key={`${point.name}-${point.category}`}
                    fill={point.category === "NO₂ avg" ? "var(--chart-2)" : "var(--chart-1)"}
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard
          title={t('local_obs_title')}
          description={t('local_obs_desc')}
        >
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={analytics.observations_by_day} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
              <defs>
                <linearGradient id="obsFill" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="var(--chart-3)" stopOpacity={0.35} />
                  <stop offset="95%" stopColor="var(--chart-3)" stopOpacity={0.02} />
                </linearGradient>
              </defs>
              <CartesianGrid {...CHART_GRID} />
              <XAxis dataKey="name" {...CHART_AXIS} />
              <YAxis {...CHART_AXIS} allowDecimals={false} width={36} />
              <Tooltip
                contentStyle={CHART_TOOLTIP_STYLE}
                formatter={(value) => [formatNumber(Number(value)), t('observations')]}
              />
              <Area
                type="monotone"
                dataKey="value"
                stroke="var(--chart-3)"
                fill="url(#obsFill)"
                strokeWidth={2}
              />
            </AreaChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard
          title={t('raster_by_ind_title')}
          description={t('raster_by_ind_desc')}
        >
          <ResponsiveContainer width="100%" height="100%">
            <BarChart
              data={analytics.layers_by_indicator}
              layout="vertical"
              margin={{ top: 8, right: 8, left: 8, bottom: 0 }}
            >
              <CartesianGrid {...CHART_GRID} horizontal={false} />
              <XAxis type="number" {...CHART_AXIS} allowDecimals={false} />
              <YAxis type="category" dataKey="name" {...CHART_AXIS} width={88} />
              <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
              <Bar dataKey="value" name="Layers" radius={[0, 4, 4, 0]}>
                {analytics.layers_by_indicator.map((_, index) => (
                  <Cell key={`layer-${index}`} fill={chartColor(index)} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        {analytics.show_platform_operations ? (
          <>
            <ChartCard
              title={t('entity_inv_title')}
              description={t('entity_inv_desc')}
            >
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={entityComparison} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                  <CartesianGrid {...CHART_GRID} />
                  <XAxis dataKey="name" {...CHART_AXIS} />
                  <YAxis {...CHART_AXIS} allowDecimals={false} width={36} />
                  <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Bar dataKey="live" name="Live" fill="var(--chart-2)" radius={[4, 4, 0, 0]} />
                  <Bar
                    dataKey="historized"
                    name="Historized"
                    fill="var(--chart-1)"
                    radius={[4, 4, 0, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            </ChartCard>

            <ChartCard
              title={t('service_health_title')}
              description={t('service_health_desc')}
            >
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={healthBreakdown}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="50%"
                    innerRadius={56}
                    outerRadius={88}
                    paddingAngle={3}
                  >
                    {healthBreakdown.map((_, index) => (
                      <Cell key={`health-${index}`} fill={chartColor(index)} />
                    ))}
                  </Pie>
                  <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                </PieChart>
              </ResponsiveContainer>
            </ChartCard>

            <MlArtifactReadiness
              artifacts={analytics.ml_artifacts}
              title={t('ml_artifacts_title')}
              description={t('ml_artifacts_desc')}
            />

            <IngestionSchedulesPanel
              schedules={analytics.ingestion_schedules}
              title={t('ingestion_title')}
              description={t('ingestion_desc')}
            />

            <DataHealthPanel
              userRoles={user.roles}
              className="lg:col-span-2"
            />
          </>
        ) : null}
      </section>

      <Separator className="my-8" />

      <ReportsPanel
        initialReports={reports}
        user={user}
        primaryPilotCase={analytics.primary_pilot_case}
      />

      {isAdmin ? (
        <>
          <Separator className="my-8" />
          <KpiEvidencePanel />
        </>
      ) : null}
    </>
  );
}
