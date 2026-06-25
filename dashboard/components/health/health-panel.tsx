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

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import type { PlatformHealth, ServiceCheck, ServiceStatus } from "@/lib/health-types";
import { cn } from "@/lib/utils";

type HealthPanelProps = {
  initialHealth: PlatformHealth;
};

const statusMeta: Record<
  ServiceStatus,
  { label: string; className: string; icon: typeof CheckCircle2 }
> = {
  ok: {
    label: "OK",
    className: "text-emerald-600 dark:text-emerald-400",
    icon: CheckCircle2,
  },
  unavailable: {
    label: "Unavailable",
    className: "text-destructive",
    icon: XCircle,
  },
  not_configured: {
    label: "Not configured",
    className: "text-muted-foreground",
    icon: CircleDashed,
  },
};

const overallMeta: Record<
  PlatformHealth["overall"],
  { label: string; description: string; className: string }
> = {
  healthy: {
    label: "All systems operational",
    description: "Every configured service responded successfully.",
    className: "border-emerald-500/30 bg-emerald-500/5",
  },
  degraded: {
    label: "Degraded",
    description: "One or more optional services are unavailable.",
    className: "border-amber-500/30 bg-amber-500/5",
  },
  unhealthy: {
    label: "Unhealthy",
    description: "A critical service is unavailable.",
    className: "border-destructive/30 bg-destructive/5",
  },
};

function formatCheckedAt(iso: string): string {
  return new Date(iso).toLocaleString();
}

function ServiceRow({ service }: { service: ServiceCheck }) {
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
              "border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
            service.status === "unavailable" &&
              "border-destructive/30 bg-destructive/10 text-destructive",
            service.status === "not_configured" &&
              "border-border bg-muted text-muted-foreground",
          )}
        >
          {meta.label}
        </span>
        {service.latencyMs !== null ? (
          <span className="text-xs text-muted-foreground">
            {service.latencyMs} ms
          </span>
        ) : null}
      </div>
    </div>
  );
}

export function HealthPanel({ initialHealth }: HealthPanelProps) {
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

  const summary = overallMeta[health.overall];

  return (
    <div className="space-y-6">
      <section className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div className="space-y-2">
          <div className="flex items-center gap-2">
            <Activity className="size-5 text-primary" />
            <h1 className="page-title-accent text-3xl font-semibold tracking-tight">
              System health
            </h1>
          </div>
          <p className="max-w-2xl text-muted-foreground">
            Live status for platform services and external data sources. Checks
            run from the dashboard server against your local infrastructure and
            the REST API.
          </p>
          <p className="text-sm text-muted-foreground">
            Last checked: {formatCheckedAt(health.checkedAt)}
          </p>
        </div>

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
      </section>

      {error ? (
        <Alert variant="destructive">
          <CircleAlert className="size-4" />
          <AlertTitle>Refresh failed</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}

      <Card className={cn("border", summary.className)}>
        <CardHeader>
          <CardTitle>{summary.label}</CardTitle>
          <CardDescription>{summary.description}</CardDescription>
        </CardHeader>
      </Card>

      <Card className="border-border/70">
        <CardHeader>
          <CardTitle>Platform services</CardTitle>
          <CardDescription>
            REST API, PostgreSQL, Garage, Scorpio, Keycloak, catalog API, and EDC
          </CardDescription>
        </CardHeader>
        <CardContent className="pt-0">
          {health.services.map((service) => (
            <ServiceRow key={service.id} service={service} />
          ))}
        </CardContent>
      </Card>

      <Card className="border-border/70">
        <CardHeader>
          <CardTitle>External data sources</CardTitle>
          <CardDescription>
            Copernicus, EEA, Eurostat, and OSM data providers
          </CardDescription>
        </CardHeader>
        <CardContent className="pt-0">
          {health.sources.map((source) => (
            <ServiceRow key={source.id} service={source} />
          ))}
        </CardContent>
      </Card>
    </div>
  );
}
