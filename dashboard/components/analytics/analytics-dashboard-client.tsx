"use client";

import { useEffect, useState } from "react";
import { BarChart3, LoaderCircle } from "lucide-react";
import { useTranslations } from "next-intl";

import { AnalyticsDashboard } from "@/components/analytics/analytics-dashboard";
import { PageHeader } from "@/components/page-header";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import type { MunicipalReportList, PlatformAnalytics } from "@/lib/analytics-types";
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

type AnalyticsDashboardClientProps = {
  user: AuthUser;
};

export function AnalyticsDashboardClient({ user }: AnalyticsDashboardClientProps) {
  const t = useTranslations("analytics");
  const [analytics, setAnalytics] = useState<PlatformAnalytics | null>(null);
  const [health, setHealth] = useState<PlatformHealth | null>(null);
  const [reports, setReports] = useState<MunicipalReportList>(EMPTY_REPORTS);
  const [loadError, setLoadError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;

    async function loadInitialData() {
      try {
        const [analyticsRes, healthRes, reportsRes] = await Promise.all([
          fetch("/api/backend/api/platform/analytics", { cache: "no-store" }),
          fetch("/api/health", { cache: "no-store" }),
          fetch("/api/backend/api/platform/reports", { cache: "no-store" }),
        ]);

        if (!analyticsRes.ok) {
          throw new Error(t("unavailable_desc"));
        }

        const analyticsData = (await analyticsRes.json()) as PlatformAnalytics;
        if (!mounted) {
          return;
        }

        setAnalytics(analyticsData);

        if (healthRes.ok) {
          setHealth(normalizePlatformHealth(await healthRes.json()));
        } else {
          setHealth(FALLBACK_HEALTH);
        }

        if (reportsRes.ok) {
          setReports((await reportsRes.json()) as MunicipalReportList);
        } else {
          setReports(EMPTY_REPORTS);
        }
      } catch (error) {
        if (!mounted) {
          return;
        }
        setLoadError(
          error instanceof Error ? error.message : t("unavailable_desc"),
        );
        setHealth(FALLBACK_HEALTH);
      }
    }

    void loadInitialData();

    return () => {
      mounted = false;
    };
  }, [t]);

  if (!analytics) {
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
      analytics={analytics}
      health={health ?? FALLBACK_HEALTH}
      user={user}
      reports={reports}
      loadError={loadError}
    />
  );
}
