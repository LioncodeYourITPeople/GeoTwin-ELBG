"use client";

import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  CheckCircle2,
  CircleAlert,
  CircleDashed,
  LoaderCircle,
  RefreshCw,
  XCircle,
} from "lucide-react";
import { useTranslations } from "next-intl";

import { DataHealthPanel } from "@/components/data-health/data-health-panel";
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
import type { PlatformHealth, ServiceCheck, ServiceStatus } from "@/lib/health-types";
import { STATUS_BADGE_DESTRUCTIVE } from "@/lib/theme-highlights";
import { cn } from "@/lib/utils";

type HealthPanelProps = {
  initialHealth: PlatformHealth;
  userRoles?: string[];
};

const statusMeta: Record<
  ServiceStatus,
  { className: string; icon: typeof CheckCircle2 }
> = {
  ok: {
    className: "text-emerald-600 dark:text-emerald-400",
    icon: CheckCircle2,
  },
  unavailable: {
    className: "text-destructive",
    icon: XCircle,
  },
  not_configured: {
    className: "text-muted-foreground",
    icon: CircleDashed,
  },
};

const overallMeta: Record<
  PlatformHealth["overall"],
  { className: string }
> = {
  healthy: {
    className: "border-emerald-500/30 bg-emerald-500/5",
  },
  degraded: {
    className: "border-amber-500/30 bg-amber-500/5",
  },
  unhealthy: {
    className: "border-destructive/30 bg-destructive/5",
  },
};

function formatCheckedAt(iso: string): string {
  return new Date(iso).toLocaleString();
}

function ServiceRow({ service }: { service: ServiceCheck }) {
  const t = useTranslations("health");
  const meta = statusMeta[service.status];
  const Icon = meta.icon;

  return (
    <div className="flex flex-col gap-3 border-b border-border/70 py-4 last:border-b-0 sm:flex-row sm:items-start sm:justify-between">
      <div className="min-w-0 space-y-1">
        <div className="flex items-center gap-2">
          <Icon className={cn("size-4 shrink-0", meta.className)} />
          <p className="font-medium">{service.name}</p>
        </div>
        <p className="text-sm text-muted-foreground">{service.description}</p>
        <p className="truncate font-mono text-xs text-muted-foreground">
          {service.endpoint}
        </p>
        {service.message ? (
          <p className="text-sm text-muted-foreground">{service.message}</p>
        ) : null}
      </div>

      <div className="flex shrink-0 items-center gap-3 sm:flex-col sm:items-end">
        <span
          className={cn(
            "inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium",
            service.status === "ok" &&
              "border-emerald-500/30 bg-emerald-500/10 text-emerald-800 dark:text-emerald-300",
            service.status === "unavailable" && STATUS_BADGE_DESTRUCTIVE,
            service.status === "not_configured" &&
              "border-border bg-muted text-muted-foreground",
          )}
        >
          {t(service.status)}
        </span>
        {service.latencyMs !== null ? (
          <span className="text-xs text-muted-foreground">
            {t('latency_ms', { ms: service.latencyMs })}
          </span>
        ) : null}
      </div>
    </div>
  );
}

export function HealthPanel({ initialHealth, userRoles = [] }: HealthPanelProps) {
  const t = useTranslations("health");
  const [health, setHealth] = useState(initialHealth);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setIsRefreshing(true);
    setError(null);

    try {
      const response = await fetch("/api/health", { cache: "no-store" });
      if (!response.ok) {
        throw new Error(`Health check failed (${response.status})`);
      }
      const payload = (await response.json()) as PlatformHealth;
      setHealth(payload);
    } catch (refreshError) {
      setError(
        refreshError instanceof Error
          ? refreshError.message
          : "Could not refresh health status",
      );
    } finally {
      setIsRefreshing(false);
    }
  }, []);

  useEffect(() => {
    const interval = window.setInterval(() => {
      void refresh();
    }, 30_000);

    return () => window.clearInterval(interval);
  }, [refresh]);

  const overallLabelKey: Record<string, string> = {
    healthy: "all_operational",
    degraded: "degraded",
    unhealthy: "unhealthy",
  };
  const overallDescKey: Record<string, string> = {
    healthy: "all_operational_desc",
    degraded: "degraded_desc",
    unhealthy: "unhealthy_desc",
  };

  const summary = overallMeta[health.overall];

  return (
    <div className="space-y-6">
      <PageHeader
        icon={Activity}
        title="System health"
        description="Live status for platform services and external data sources. Checks run from the dashboard server against your local infrastructure and the REST API."
        meta={t('last_checked', { time: formatCheckedAt(health.checkedAt) })}
        actions={
          <Button
            type="button"
            variant="outline"
            onClick={() => void refresh()}
            disabled={isRefreshing}
          >
            {isRefreshing ? (
              <LoaderCircle className="size-4 animate-spin" />
            ) : (
              <RefreshCw className="size-4" />
            )}
            Refresh
          </Button>
        }
      />

      {error ? (
        <Alert variant="destructive">
          <CircleAlert className="size-4" />
          <AlertTitle>Refresh failed</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}

      <Card className={cn("border", summary.className)}>
        <CardHeader>
          <CardTitle>{t(overallLabelKey[health.overall])}</CardTitle>
          <CardDescription>{t(overallDescKey[health.overall])}</CardDescription>
        </CardHeader>
      </Card>

      <Card className="border-border/70">
        <CardHeader>
          <CardTitle>{t('platform_services')}</CardTitle>
          <CardDescription>{t('platform_services_desc')}</CardDescription>
        </CardHeader>
        <CardContent className="pt-0">
          {health.services.map((service) => (
            <ServiceRow key={service.id} service={service} />
          ))}
        </CardContent>
      </Card>

      <Card className="border-border/70">
        <CardHeader>
          <CardTitle>{t('external_sources')}</CardTitle>
          <CardDescription>{t('external_sources_desc')}</CardDescription>
        </CardHeader>
        <CardContent className="pt-0">
          {health.sources.map((source) => (
            <ServiceRow key={source.id} service={source} />
          ))}
        </CardContent>
      </Card>

      <DataHealthPanel userRoles={userRoles} />
    </div>
  );
}
