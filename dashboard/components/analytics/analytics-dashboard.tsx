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

import {
  CHART_AXIS,
  CHART_COLORS,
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
import { Separator } from "@/components/ui/separator";
import type {
  MunicipalReportList,
  PlatformAnalytics,
  RegionalComparisonRow,
  RegionalTrendPoint,
} from "@/lib/analytics-types";
import type { PlatformHealth, ServiceStatus } from "@/lib/health-types";
import {
  canExportAnalytics,
  profileDescription,
  profileTitle,
} from "@/lib/roles";
import { highlightIconClass } from "@/lib/theme-highlights";
import type { AuthUser } from "@/lib/session";
import { cn } from "@/lib/utils";

type AnalyticsDashboardProps = {
  analytics: PlatformAnalytics;
  health: PlatformHealth;
  user: AuthUser;
  reports: MunicipalReportList;
  loadError?: string | null;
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
        label: "Pilot municipalities",
        value: String(rows.length),
        description: "Cross-border comparison regions",
        icon: MapPinned,
      },
      {
        label: "Combined observations",
        value: formatNumber(totalObs),
        description: "Air quality readings (30 days)",
        icon: Database,
      },
      {
        label: "Average PM2.5",
        value: `${avgPm25.toFixed(1)} µg/m³`,
        description: "Mean across pilot municipalities",
        icon: Wind,
      },
      {
        label: "Raster layers",
        value: formatNumber(rows.reduce((sum, row) => sum + row.raster_layers, 0)),
        description: "Sentinel indicator composites",
        icon: Layers,
      },
    ];
  }

  return [
    {
      label: "PM2.5 (30-day avg)",
      value: `${formatPollutant(primary.pm25_avg)} µg/m³`,
      description: `${primary.municipality} air quality`,
      icon: Wind,
    },
    {
      label: "NO₂ (30-day avg)",
      value: `${formatPollutant(primary.no2_avg)} µg/m³`,
      description: `${primary.municipality} nitrogen dioxide`,
      icon: Activity,
    },
    {
      label: "Observations",
      value: formatNumber(primary.observations),
      description: "Historized air quality readings",
      icon: Database,
    },
    {
      label: "Raster layers",
      value: formatNumber(primary.raster_layers),
      description: "Environmental indicator composites",
      icon: Layers,
    },
    {
      label: "Live entities",
      value: formatNumber(primary.live_entities),
      description: "Current Scorpio NGSI-LD entities",
      icon: Network,
    },
    {
      label: "Vulnerability index",
      value: formatPollutant(primary.vulnerability_avg),
      description: "Mean facility vulnerability score",
      icon: MapPinned,
    },
  ];
}

function buildAdminKpiCards(summary: PlatformAnalytics["summary"]): KpiCard[] {
  return [
    {
      label: "Open datasets",
      value: formatNumber(summary.open_datasets),
      description: "DCAT-AP catalog entries",
      icon: BarChart3,
    },
    {
      label: "ML artifacts",
      value: `${summary.ml_artifacts_ready}/${summary.ml_artifacts_total}`,
      description: "Training outputs ready for inference",
      icon: Brain,
    },
    {
      label: "Ingestion pipelines",
      value: `${summary.ingestion_jobs} jobs · ${summary.pipeline_graphs} graphs`,
      description: "Scheduled cron and Bonobo pipelines",
      icon: GitBranch,
    },
  ];
}

function healthStatusLabel(status: ServiceStatus): string {
  if (status === "ok") {
    return "Operational";
  }
  if (status === "not_configured") {
    return "Not configured";
  }
  return "Unavailable";
}

function buildHealthBreakdown(health: PlatformHealth) {
  const counts = new Map<string, number>();
  for (const item of [...health.services, ...health.sources]) {
    const label = healthStatusLabel(item.status);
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

function buildMlReadiness(analytics: PlatformAnalytics) {
  return analytics.ml_artifacts.map((artifact) => ({
    name: artifact.name,
    ready: artifact.value,
    notReady: artifact.value === 1 ? 0 : 1,
  }));
}

function buildComparisonChartData(rows: RegionalComparisonRow[]) {
  return rows.map((row) => ({
    municipality: row.municipality,
    "PM2.5 avg": row.pm25_avg ?? 0,
    "NO₂ avg": row.no2_avg ?? 0,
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
}: AnalyticsDashboardProps) {
  const [exporting, setExporting] = useState(false);
  const regionalKpis = buildRegionalKpiCards(analytics.regional_comparison, analytics.profile);
  const adminKpis = analytics.show_platform_operations
    ? buildAdminKpiCards(analytics.summary)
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
  const healthBreakdown = buildHealthBreakdown(health);
  const mlReadiness = buildMlReadiness(analytics);
  const showRegionalComparison = analytics.regional_comparison.length > 1;

  const exportCsv = useCallback(async () => {
    setExporting(true);
    try {
      const query = analytics.primary_pilot_case
        ? `?pilot_case=${encodeURIComponent(analytics.primary_pilot_case)}`
        : "";
      const response = await fetch(`/api/backend/api/platform/analytics/export${query}`);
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
  }, [analytics.primary_pilot_case]);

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
        title={profileTitle(analytics.profile)}
        description={profileDescription(analytics.profile)}
        meta={
          analytics.profile === "municipal" && analytics.primary_pilot_case
            ? `Pilot: ${analytics.regional_comparison[0]?.municipality ?? analytics.primary_pilot_case}`
            : analytics.show_platform_operations
              ? `Last health check: ${new Date(health.checkedAt).toLocaleString()} · ${overallHealthLabel}`
              : `Regions: ${analytics.allowed_pilot_cases.join(", ")}`
        }
        actions={
          canExportAnalytics(user.roles) ? (
            <Button size="sm" onClick={exportCsv} disabled={exporting}>
              {exporting ? (
                <LoaderCircle className="size-4 animate-spin" />
              ) : (
                <Download className="size-4" />
              )}
              Export CSV
            </Button>
          ) : null
        }
      />

      {loadError ? (
        <Alert variant="destructive" className="mb-8">
          <AlertTitle>Analytics data unavailable</AlertTitle>
          <AlertDescription>
            The platform analytics API returned an error: {loadError}. Ensure the REST API
            is running and try refreshing the page.
          </AlertDescription>
        </Alert>
      ) : null}

      <Separator className="my-8" />

      <section className="space-y-4">
        <div className="space-y-1">
          <h2 className="text-xl font-semibold tracking-tight">Key indicators</h2>
          <p className="text-sm text-muted-foreground">
            {analytics.profile === "municipal"
              ? "Environmental KPIs for your municipality (last 30 days)."
              : "Regional environmental KPIs across pilot municipalities."}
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
        <ChartCard
          title="Observation ingestion trends"
          description="Historized NGSI-LD observations per day by municipality (14 days)"
          className="lg:col-span-2"
        >
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={trendData} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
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
        </ChartCard>

        {showRegionalComparison ? (
          <ChartCard
            title="Regional comparison"
            description="Average pollutant levels across pilot municipalities (30 days)"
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
          title="Raster layers by municipality"
          description="Sentinel openEO environmental composites in PostGIS"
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
          title="Pollutant levels by municipality"
          description="30-day average PM2.5 and NO₂ readings"
        >
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={analytics.pollutant_kpis} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
              <CartesianGrid {...CHART_GRID} />
              <XAxis dataKey="name" {...CHART_AXIS} />
              <YAxis {...CHART_AXIS} width={40} />
              <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
              <Bar dataKey="value" name="µg/m³" radius={[4, 4, 0, 0]}>
                {analytics.pollutant_kpis.map((point, index) => (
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
          title="Local observation trend"
          description="Daily historized observations for your scope"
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
                formatter={(value) => [formatNumber(Number(value)), "Observations"]}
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
          title="Raster layers by indicator"
          description="Environmental indicator composites in your scope"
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
              title="Entity inventory"
              description="Live Scorpio entities vs historized observations by type"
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
              title="Service health"
              description="Infrastructure and external data source status"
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

            <ChartCard
              title="ML artifact readiness"
              description="Training dataset and model outputs"
            >
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={mlReadiness} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                  <CartesianGrid {...CHART_GRID} />
                  <XAxis dataKey="name" {...CHART_AXIS} interval={0} angle={-12} textAnchor="end" height={56} />
                  <YAxis {...CHART_AXIS} allowDecimals={false} domain={[0, 1]} ticks={[0, 1]} width={28} />
                  <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Bar dataKey="ready" name="Ready" stackId="ml" fill="var(--chart-2)" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="notReady" name="Not ready" stackId="ml" fill="var(--chart-5)" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </ChartCard>

            <ChartCard
              title="Ingestion schedules"
              description="Cron jobs pulling upstream environmental data"
            >
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={analytics.ingestion_schedules}
                  layout="vertical"
                  margin={{ top: 8, right: 8, left: 8, bottom: 0 }}
                >
                  <CartesianGrid {...CHART_GRID} horizontal={false} />
                  <XAxis type="number" hide />
                  <YAxis type="category" dataKey="name" {...CHART_AXIS} width={120} />
                  <Tooltip
                    contentStyle={CHART_TOOLTIP_STYLE}
                    formatter={(_, __, item) => {
                      const payload = item?.payload as { category?: string } | undefined;
                      return [payload?.category ?? "—", "Schedule"];
                    }}
                  />
                  <Bar dataKey="value" name="Active" radius={[0, 4, 4, 0]}>
                    {analytics.ingestion_schedules.map((_, index) => (
                      <Cell key={`ingest-${index}`} fill={CHART_COLORS[index % CHART_COLORS.length]} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </ChartCard>
          </>
        ) : null}
      </section>

      <Separator className="my-8" />

      <ReportsPanel
        initialReports={reports}
        user={user}
        primaryPilotCase={analytics.primary_pilot_case}
      />
    </>
  );
}
