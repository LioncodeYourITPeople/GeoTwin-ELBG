"use client";

import { useEffect, useMemo, useState } from "react";
import { Database, LoaderCircle, RefreshCw, Table2 } from "lucide-react";
import { useTranslations } from "next-intl";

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
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  fetchObservationSummary,
  fetchObservations,
  OBSERVATION_ENTITY_TYPES,
} from "@/lib/observations";
import type {
  FlatObservation,
  ObservationEntityType,
  ObservationSummaryResponse,
} from "@/lib/observations-types";
import { clientAllowedPilots } from "@/lib/client-pilot-scope";
import type { AuthUser } from "@/lib/session";
import { cn } from "@/lib/utils";

const PAGE_SIZE = 50;

function formatTimestamp(value: string | null | undefined): string {
  if (!value) {
    return "—";
  }
  return new Date(value).toLocaleString();
}

function formatNumber(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined) {
    return "—";
  }
  return value.toFixed(digits);
}

function formatOptionalPollutant(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined) {
    return "—";
  }
  // Historized CAMS rows stored missing optional pollutants as 0 before the merge fix.
  if (value === 0) {
    return "—";
  }
  return value.toFixed(digits);
}

function entityTypeLabel(
  entityType: ObservationEntityType,
  t: (key: string) => string,
): string {
  if (entityType === "AirQualityObserved") {
    return t("type_air_quality");
  }
  if (entityType === "WeatherObserved") {
    return t("type_weather");
  }
  return t("type_facilities");
}

function SummaryCards({ summary }: { summary: ObservationSummaryResponse }) {
  const t = useTranslations("observations");

  return (
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <Card className="border-border/70">
        <CardHeader className="pb-2">
          <CardDescription>{t("summary_total")}</CardDescription>
          <CardTitle className="text-2xl tabular-nums">
            {summary.total.toLocaleString()}
          </CardTitle>
        </CardHeader>
      </Card>
      {summary.by_type.map((item) => (
        <Card key={item.entity_type} className="border-border/70">
          <CardHeader className="pb-2">
            <CardDescription>{entityTypeLabel(item.entity_type, t)}</CardDescription>
            <CardTitle className="text-2xl tabular-nums">
              {item.count.toLocaleString()}
            </CardTitle>
            <p className="text-xs text-muted-foreground">
              {t("summary_latest", { time: formatTimestamp(item.latest_observed_at) })}
            </p>
          </CardHeader>
        </Card>
      ))}
    </div>
  );
}

function AirQualityTable({ items }: { items: FlatObservation[] }) {
  const t = useTranslations("observations");

  return (
    <ObservationTable
      items={items}
      emptyLabel={t("empty_air_quality")}
      columns={[
        { key: "observed_at", label: t("col_observed"), render: (row) => formatTimestamp(row.observed_at) },
        { key: "pilot_case", label: t("col_pilot"), render: (row) => row.pilot_case ?? "—" },
        { key: "municipality", label: t("col_municipality"), render: (row) => row.municipality ?? "—" },
        { key: "pm25", label: t("col_pm25"), render: (row) => formatOptionalPollutant(row.pm25) },
        { key: "no2", label: t("col_no2"), render: (row) => formatOptionalPollutant(row.no2) },
        { key: "pm10", label: t("col_pm10"), render: (row) => formatOptionalPollutant(row.pm10) },
        { key: "o3", label: t("col_o3"), render: (row) => formatOptionalPollutant(row.o3) },
        { key: "air_quality_index", label: t("col_aqi"), render: (row) => formatOptionalPollutant(row.air_quality_index, 0) },
        { key: "data_source", label: t("col_source"), render: (row) => row.data_source ?? row.source },
        {
          key: "is_forecast",
          label: t("col_forecast"),
          render: (row) => (row.is_forecast ? t("yes") : t("no")),
        },
      ]}
    />
  );
}

function WeatherTable({ items }: { items: FlatObservation[] }) {
  const t = useTranslations("observations");

  return (
    <ObservationTable
      items={items}
      emptyLabel={t("empty_weather")}
      columns={[
        { key: "observed_at", label: t("col_observed"), render: (row) => formatTimestamp(row.observed_at) },
        { key: "pilot_case", label: t("col_pilot"), render: (row) => row.pilot_case ?? "—" },
        { key: "municipality", label: t("col_municipality"), render: (row) => row.municipality ?? "—" },
        { key: "temperature", label: t("col_temperature"), render: (row) => formatNumber(row.temperature) },
        { key: "relative_humidity", label: t("col_humidity"), render: (row) => formatNumber(row.relative_humidity, 0) },
        { key: "wind_speed", label: t("col_wind"), render: (row) => formatNumber(row.wind_speed) },
        { key: "data_source", label: t("col_source"), render: (row) => row.data_source ?? row.source },
      ]}
    />
  );
}

function FacilitiesTable({ items }: { items: FlatObservation[] }) {
  const t = useTranslations("observations");

  return (
    <ObservationTable
      items={items}
      emptyLabel={t("empty_facilities")}
      columns={[
        { key: "observed_at", label: t("col_observed"), render: (row) => formatTimestamp(row.observed_at) },
        { key: "name", label: t("col_name"), render: (row) => row.name ?? "—" },
        { key: "facility_type", label: t("col_facility_type"), render: (row) => row.facility_type ?? "—" },
        { key: "category", label: t("col_category"), render: (row) => row.category ?? "—" },
        { key: "pilot_case", label: t("col_pilot"), render: (row) => row.pilot_case ?? "—" },
        { key: "municipality", label: t("col_municipality"), render: (row) => row.municipality ?? "—" },
        {
          key: "vulnerability_score",
          label: t("col_vulnerability"),
          render: (row) => formatNumber(row.vulnerability_score, 2),
        },
      ]}
    />
  );
}

type TableColumn = {
  key: string;
  label: string;
  render: (row: FlatObservation) => string;
};

function ObservationTable({
  items,
  columns,
  emptyLabel,
}: {
  items: FlatObservation[];
  columns: TableColumn[];
  emptyLabel: string;
}) {
  if (items.length === 0) {
    return <p className="py-8 text-center text-sm text-muted-foreground">{emptyLabel}</p>;
  }

  return (
    <div className="overflow-x-auto rounded-lg border border-border/70">
      <table className="w-full min-w-[960px] text-left text-sm">
        <thead className="bg-muted/40 text-xs uppercase tracking-wide text-muted-foreground">
          <tr>
            {columns.map((column) => (
              <th key={column.key} className="px-3 py-2 font-medium">
                {column.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-border/60">
          {items.map((row) => (
            <tr key={`${row.id}-${row.observed_at}`} className="hover:bg-muted/20">
              {columns.map((column) => (
                <td key={column.key} className="px-3 py-2 align-top">
                  {column.render(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function ObservationsPanel({ user }: { user: AuthUser | null }) {
  const t = useTranslations("observations");
  const scopedPilots = useMemo(() => clientAllowedPilots(user), [user]);
  const defaultPilot = scopedPilots.length === 1 ? scopedPilots[0] : "all";
  const [entityType, setEntityType] = useState<ObservationEntityType>("AirQualityObserved");
  const [pilotCase, setPilotCase] = useState<string>(defaultPilot);
  const [offset, setOffset] = useState(0);
  const [summary, setSummary] = useState<ObservationSummaryResponse | null>(null);
  const [availablePilots, setAvailablePilots] = useState<string[]>([...scopedPilots]);
  const [items, setItems] = useState<FlatObservation[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function load(isRefresh = false) {
    if (isRefresh) {
      setRefreshing(true);
    } else {
      setLoading(true);
    }
    setError(null);

    try {
      const pilotFilter = pilotCase === "all" ? undefined : pilotCase;
      const [summaryPayload, listPayload] = await Promise.all([
        fetchObservationSummary(pilotFilter),
        fetchObservations({
          entityType,
          pilotCase: pilotFilter,
          limit: PAGE_SIZE,
          offset,
        }),
      ]);
      setSummary(summaryPayload);
      // Keep the filter options within the user's allowed pilot scope.
      const fromSummary = summaryPayload.pilot_cases.filter((pilot) =>
        scopedPilots.includes(pilot as (typeof scopedPilots)[number]),
      );
      if (!pilotFilter && fromSummary.length > 0) {
        setAvailablePilots(fromSummary);
      } else if (scopedPilots.length > 0) {
        setAvailablePilots([...scopedPilots]);
      }
      setItems(listPayload.items);
      setTotal(listPayload.total);
    } catch (loadError) {
      setError(
        loadError instanceof Error ? loadError.message : t("load_failed"),
      );
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }

  useEffect(() => {
    // Intentional data fetch on mount / dependency change; load() manages its
    // own loading state.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- reload when filters change
  }, [entityType, offset, pilotCase, scopedPilots, t]);

  const page = Math.floor(offset / PAGE_SIZE) + 1;
  const pageCount = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const canPrev = offset > 0;
  const canNext = offset + PAGE_SIZE < total;

  return (
    <div className="space-y-6">
      <PageHeader
        icon={Table2}
        title={t("page_title")}
        description={t("page_desc")}
        actions={
          <Button
            type="button"
            variant="outline"
            disabled={refreshing}
            onClick={() => void load(true)}
          >
            {refreshing ? (
              <LoaderCircle className="size-4 animate-spin" />
            ) : (
              <RefreshCw className="size-4" />
            )}
            {t("refresh")}
          </Button>
        }
      />

      {error ? (
        <Alert variant="destructive">
          <AlertTitle>{t("load_failed")}</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}

      {loading && !summary ? (
        <Alert>
          <LoaderCircle className="size-4 animate-spin" />
          <AlertTitle>{t("loading_title")}</AlertTitle>
          <AlertDescription>{t("loading_desc")}</AlertDescription>
        </Alert>
      ) : null}

      {summary ? <SummaryCards summary={summary} /> : null}

      <Card className="border-border/70">
        <CardHeader className="pb-3">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="space-y-1">
              <CardTitle className="text-base">{t("browse_title")}</CardTitle>
              <CardDescription>{t("browse_desc")}</CardDescription>
            </div>
            <div className="flex flex-wrap gap-2">
              <PilotFilter
                value={pilotCase}
                allowed={availablePilots}
                onChange={(next) => {
                  setPilotCase(next);
                  setOffset(0);
                }}
              />
            </div>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          <Tabs
            value={entityType}
            onValueChange={(value) => {
              setEntityType(value as ObservationEntityType);
              setOffset(0);
            }}
          >
            <TabsList>
              {OBSERVATION_ENTITY_TYPES.map((type) => (
                <TabsTrigger key={type} value={type}>
                  {entityTypeLabel(type, t)}
                </TabsTrigger>
              ))}
            </TabsList>

            <TabsContent value="AirQualityObserved" className="mt-4 space-y-3">
              <p className="text-xs text-muted-foreground">{t("air_quality_zeros_note")}</p>
              <AirQualityTable items={items} />
            </TabsContent>
            <TabsContent value="WeatherObserved" className="mt-4">
              <WeatherTable items={items} />
            </TabsContent>
            <TabsContent value="PointOfInterest" className="mt-4">
              <FacilitiesTable items={items} />
            </TabsContent>
          </Tabs>

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border/60 pt-4 text-sm text-muted-foreground">
            <span>
              {t("pagination", {
                from: total === 0 ? 0 : offset + 1,
                to: Math.min(offset + PAGE_SIZE, total),
                total,
              })}
            </span>
            <div className="flex items-center gap-2">
              <Button
                type="button"
                size="sm"
                variant="outline"
                disabled={!canPrev || loading}
                onClick={() => setOffset((current) => Math.max(0, current - PAGE_SIZE))}
              >
                {t("prev_page")}
              </Button>
              <span className="tabular-nums">
                {t("page_of", { page, pages: pageCount })}
              </span>
              <Button
                type="button"
                size="sm"
                variant="outline"
                disabled={!canNext || loading}
                onClick={() => setOffset((current) => current + PAGE_SIZE)}
              >
                {t("next_page")}
              </Button>
            </div>
          </div>
        </CardContent>
      </Card>

      <Card className="border-border/70">
        <CardHeader className="pb-2">
          <div className="flex items-center gap-2">
            <Database className="size-4 text-muted-foreground" />
            <CardTitle className="text-base">{t("about_title")}</CardTitle>
          </div>
          <CardDescription>{t("about_desc")}</CardDescription>
        </CardHeader>
      </Card>
    </div>
  );
}

function PilotFilter({
  value,
  allowed,
  onChange,
}: {
  value: string;
  allowed: string[];
  onChange: (value: string) => void;
}) {
  const t = useTranslations("observations");
  const options = allowed.length > 1 ? ["all", ...allowed] : allowed;

  return (
    <div className="flex flex-wrap gap-2">
      {options.map((option) => (
        <button
          key={option}
          type="button"
          onClick={() => onChange(option)}
          className={cn(
            "rounded-full border px-3 py-1 text-xs capitalize transition-colors",
            value === option
              ? "border-primary bg-primary/10 text-primary"
              : "border-border text-muted-foreground hover:border-primary/40",
          )}
        >
          {option === "all" ? t("pilot_all") : option}
        </button>
      ))}
    </div>
  );
}
