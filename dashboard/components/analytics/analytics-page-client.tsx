"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { BarChart3, LoaderCircle } from "lucide-react";
import { useTranslations } from "next-intl";

import { AnalyticsDashboard } from "@/components/analytics/analytics-dashboard";
import { PageHeader } from "@/components/page-header";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import type {
  AnalyticsWindowDays,
  MunicipalReportList,
  PlatformAnalytics,
} from "@/lib/analytics-types";
import { DEFAULT_ANALYTICS_WINDOW_DAYS } from "@/lib/analytics-types";
import type { PlatformHealth } from "@/lib/health-types";
import type { AuthUser } from "@/lib/session";

const EMPTY_REPORTS: MunicipalReportList = { items: [] };

const FALLBACK_HEALTH: PlatformHealth = {
  checkedAt: new Date(0).toISOString(),
  overall: "degraded",
  services: [],
  sources: [],
};

function normalizePlatformHealth(data: unknown): PlatformHealth {
  if (!data || typeof data !== "object") {
    return FALLBACK_HEALTH;
  }

  const health = data as Partial<PlatformHealth>;
  return {
    checkedAt:
      typeof health.checkedAt === "string"
        ? health.checkedAt
        : FALLBACK_HEALTH.checkedAt,
    overall:
      health.overall === "healthy" ||
      health.overall === "degraded" ||
      health.overall === "unhealthy"
        ? health.overall
        : FALLBACK_HEALTH.overall,
    services: Array.isArray(health.services) ? health.services : [],
    sources: Array.isArray(health.sources) ? health.sources : [],
  };
}

type LoadedAnalytics = {
  analytics: PlatformAnalytics;
  reports: MunicipalReportList;
  health: PlatformHealth;
};

type AnalyticsPageClientProps = {
  user: AuthUser;
};

export function AnalyticsPageClient({ user }: AnalyticsPageClientProps) {
  const t = useTranslations("analytics");
  const [days, setDays] = useState<AnalyticsWindowDays>(DEFAULT_ANALYTICS_WINDOW_DAYS);
  const [data, setData] = useState<LoadedAnalytics | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const hasLoadedRef = useRef(false);

  useEffect(() => {
    let mounted = true;

    async function loadAnalyticsPage() {
      const isInitial = !hasLoadedRef.current;
      if (!isInitial) {
        setRefreshing(true);
      }

      try {
        const [analyticsRes, reportsRes, healthRes] = await Promise.all([
          fetch(`/api/backend/api/platform/analytics?days=${days}`, {
            cache: "no-store",
          }),
          fetch("/api/backend/api/platform/reports", { cache: "no-store" }),
          fetch("/api/health", { cache: "no-store" }),
        ]);

        if (!analyticsRes.ok) {
          throw new Error("Could not load analytics data");
        }

        const analytics = (await analyticsRes.json()) as PlatformAnalytics;
        const reports = reportsRes.ok
          ? ((await reportsRes.json()) as MunicipalReportList)
          : EMPTY_REPORTS;
        const health = healthRes.ok
          ? normalizePlatformHealth(await healthRes.json())
          : FALLBACK_HEALTH;

        if (!mounted) {
          return;
        }

        setData({ analytics, reports, health });
        setLoadError(null);
        hasLoadedRef.current = true;
      } catch (error) {
        if (!mounted) {
          return;
        }
        setLoadError(
          error instanceof Error ? error.message : "Could not load analytics data",
        );
      } finally {
        if (mounted) {
          setRefreshing(false);
        }
      }
    }

    void loadAnalyticsPage();

    return () => {
      mounted = false;
    };
  }, [days]);

  const handleDaysChange = useCallback((next: AnalyticsWindowDays) => {
    setDays(next);
  }, []);

  if (!data) {
    return (
      <div className="space-y-8">
        <PageHeader
          icon={BarChart3}
          title={t("loading_title")}
          description={t("loading_desc")}
        />
        <Alert>
          <LoaderCircle className="size-4 animate-spin" />
          <AlertTitle>{t("loading_title")}</AlertTitle>
          <AlertDescription>{t("loading_desc")}</AlertDescription>
        </Alert>
        {loadError ? (
          <Alert variant="destructive">
            <AlertTitle>{t("unavailable_title")}</AlertTitle>
            <AlertDescription>{loadError}</AlertDescription>
          </Alert>
        ) : null}
      </div>
    );
  }

  return (
    <AnalyticsDashboard
      analytics={data.analytics}
      health={data.health}
      user={user}
      reports={data.reports}
      loadError={loadError}
      days={days}
      onDaysChange={handleDaysChange}
      refreshing={refreshing}
    />
  );
}
