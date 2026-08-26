"use client";

import Link from "next/link";
import { useCallback, useMemo, useState } from "react";
import { useTranslations } from "next-intl";
import { AiNoticeBanner } from "@/components/compliance/ai-notice-banner";
import { LoaderCircle, Map as MapIcon, RefreshCw, TriangleAlert } from "lucide-react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { PageHeader } from "@/components/page-header";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import type { ActiveAlertItem, ActiveAlertListResponse } from "@/lib/alert-types";
import { cn } from "@/lib/utils";
import { FilterSelect } from "@/components/ui/filter-select";
import { LINK_HIGHLIGHT, SELECTED_LIST_ITEM } from "@/lib/theme-highlights";

type AlertsPanelProps = {
  initialAlerts: ActiveAlertItem[];
};

const DEFAULT_MAX_AGE_HOURS = 6;

function riskBadgeClass(level: string): string {
  switch (level.toLowerCase()) {
    case "critical":
    case "high":
      return "bg-rose-500/15 text-rose-700 dark:text-rose-300";
    case "medium":
    case "moderate":
    case "warning":
      return "bg-amber-500/15 text-amber-800 dark:text-amber-200";
    default:
      return "bg-slate-500/10 text-slate-700 dark:text-slate-300";
  }
}

function formatTimestamp(value: string | null | undefined): string {
  if (!value) return "—";
  return new Date(value).toLocaleString();
}

function formatNumber(value: number | null | undefined): string {
  if (value == null || Number.isNaN(value)) return "—";
  return Number.isInteger(value) ? String(value) : value.toFixed(1);
}

export function AlertsPanel({ initialAlerts }: AlertsPanelProps) {
  const [alerts, setAlerts] = useState(initialAlerts);
  const [pilotFilter, setPilotFilter] = useState("all");
  const [riskFilter, setRiskFilter] = useState("all");
  const [federationFilter, setFederationFilter] = useState("all");
  const [pollutantFilter, setPollutantFilter] = useState("all");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const t = useTranslations("alerts");
  const tc = useTranslations("common");

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await fetch(
        `/api/backend/api/alerts/active?max_age_hours=${DEFAULT_MAX_AGE_HOURS}`,
        { cache: "no-store" },
      );
      if (!response.ok) {
        throw new Error(await response.text());
      }
      const payload = (await response.json()) as ActiveAlertListResponse;
      setAlerts(payload.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load alerts");
    } finally {
      setLoading(false);
    }
  }, []);

  const pollutantOptions = useMemo(() => {
    const set = new Set(alerts.map((a) => a.pollutant).filter(Boolean));
    return Array.from(set).sort();
  }, [alerts]);

  const filtered = useMemo(() => {
    return alerts.filter((alert) => {
      if (pilotFilter !== "all" && alert.pilot_case !== pilotFilter) return false;
      if (riskFilter !== "all" && alert.risk_level.toLowerCase() !== riskFilter) {
        return false;
      }
      if (
        federationFilter !== "all" &&
        alert.federation_kind.toLowerCase() !== federationFilter
      ) {
        return false;
      }
      if (pollutantFilter !== "all" && alert.pollutant !== pollutantFilter) {
        return false;
      }
      return true;
    });
  }, [alerts, federationFilter, pilotFilter, pollutantFilter, riskFilter]);

  return (
    <div className="space-y-6">
      <PageHeader
        title={t("page_title")}
        description={t("page_desc")}
        icon={TriangleAlert}
      />

      <AiNoticeBanner feature="alerts" />

      {error ? (
        <Alert variant="destructive">
          <AlertTitle>{t("could_not_load")}</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}

      <Card>
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3">
          <div>
            <CardTitle>{t("active_queue")}</CardTitle>
            <CardDescription>{t("active_queue_desc")}</CardDescription>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => void refresh()}
              disabled={loading}
            >
              {loading ? (
                <LoaderCircle className="size-4 animate-spin" />
              ) : (
                <RefreshCw className="size-4" />
              )}
              {tc("refresh")}
            </Button>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-wrap gap-2">
            <FilterSelect
              label={t("filter_pilot")}
              className="rounded-md border border-border bg-background px-2 py-1 text-sm"
              value={pilotFilter}
              onChange={(e) => setPilotFilter(e.target.value)}
            >
              <option value="all">{t("all_pilots")}</option>
              <option value="nestos">{t("pilot_nestos")}</option>
              <option value="sandanski">{t("pilot_sandanski")}</option>
            </FilterSelect>
            <FilterSelect
              label={t("filter_risk")}
              className="rounded-md border border-border bg-background px-2 py-1 text-sm"
              value={riskFilter}
              onChange={(e) => setRiskFilter(e.target.value)}
            >
              <option value="all">{t("all_risks")}</option>
              <option value="high">{t("risk_high")}</option>
              <option value="critical">{t("risk_critical")}</option>
              <option value="medium">{t("risk_medium")}</option>
              <option value="low">{t("risk_low")}</option>
            </FilterSelect>
            <FilterSelect
              label={t("filter_federation")}
              className="rounded-md border border-border bg-background px-2 py-1 text-sm"
              value={federationFilter}
              onChange={(e) => setFederationFilter(e.target.value)}
            >
              <option value="all">{t("all_federation")}</option>
              <option value="local">{t("federation_local")}</option>
              <option value="federated">{t("federation_federated")}</option>
            </FilterSelect>
            <FilterSelect
              label={t("filter_pollutant")}
              className="rounded-md border border-border bg-background px-2 py-1 text-sm"
              value={pollutantFilter}
              onChange={(e) => setPollutantFilter(e.target.value)}
            >
              <option value="all">{t("all_pollutants")}</option>
              {pollutantOptions.map((pollutant) => (
                <option key={pollutant} value={pollutant}>
                  {pollutant.toUpperCase()}
                </option>
              ))}
            </FilterSelect>
          </div>

          {filtered.length === 0 ? (
            <p className="text-sm text-muted-foreground">{t("no_match")}</p>
          ) : (
            <ul className="space-y-2">
              {filtered.map((alert) => {
                const isFederated = alert.federation_kind.toLowerCase() === "federated";
                const proposalsHref = `/proposals?source_type=inference_alert&pilot_case=${encodeURIComponent(alert.pilot_case)}`;
                return (
                  <li key={alert.entity_id}>
                    <div
                      className={cn(
                        "rounded-lg border px-4 py-3",
                        SELECTED_LIST_ITEM.replace("border-primary", "border-border/70"),
                      )}
                    >
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div className="min-w-0 flex-1">
                          <p className="font-medium leading-snug">
                            {alert.pollutant.toUpperCase()} · {alert.risk_level}
                          </p>
                          <p className="mt-1 text-sm text-muted-foreground">
                            {t("value_vs_threshold", {
                              value: formatNumber(alert.value),
                              threshold: formatNumber(alert.threshold),
                            })}
                          </p>
                          <p className="mt-2 text-xs text-muted-foreground">
                            {alert.pilot_case}
                            {isFederated
                              ? ` · ${t("origin_pilot", { pilot: alert.origin_pilot })}`
                              : null}
                            {" · "}
                            {formatTimestamp(alert.observed_at)}
                          </p>
                        </div>
                        <div className="flex shrink-0 flex-wrap items-center gap-2">
                          <span
                            className={cn(
                              "rounded-full px-2 py-0.5 text-xs font-medium",
                              riskBadgeClass(alert.risk_level),
                            )}
                          >
                            {alert.risk_level}
                          </span>
                          {isFederated ? (
                            <span className="rounded-full bg-amber-500/15 px-2 py-0.5 text-xs font-medium text-amber-800 dark:text-amber-200">
                              {t("federation_federated")}
                            </span>
                          ) : (
                            <span className="rounded-full bg-slate-500/10 px-2 py-0.5 text-xs font-medium text-slate-700 dark:text-slate-300">
                              {t("federation_local")}
                            </span>
                          )}
                        </div>
                      </div>
                      <div className="mt-3 flex flex-wrap gap-3 text-sm">
                        <Link href={proposalsHref} className={LINK_HIGHLIGHT}>
                          {t("review_proposals")}
                        </Link>
                        <Link href="/map" className={cn(LINK_HIGHLIGHT, "inline-flex items-center gap-1")}>
                          <MapIcon className="size-3.5" aria-hidden />
                          {t("view_map")}
                        </Link>
                      </div>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
