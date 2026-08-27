"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  CheckCircle2,
  CircleDashed,
  ClipboardCopy,
  ExternalLink,
  LoaderCircle,
  Play,
  RefreshCw,
  XCircle,
} from "lucide-react";
import { useTranslations } from "next-intl";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { roleLabel, userHasMinRole } from "@/lib/api-test-roles";
import { DATA_HEALTH_ACTION_BODIES, fetchDataHealth } from "@/lib/data-health";
import type {
  DataHealthAction,
  DataHealthCheck,
  DataHealthOverall,
  DataHealthReport,
  DataHealthStatus,
} from "@/lib/data-health-types";
import { STATUS_BADGE_DESTRUCTIVE } from "@/lib/theme-highlights";
import { cn } from "@/lib/utils";

type DataHealthPanelProps = {
  userRoles: string[];
  initialReport?: DataHealthReport | null;
  compact?: boolean;
  className?: string;
};

const statusMeta: Record<
  DataHealthStatus,
  { className: string; icon: typeof CheckCircle2 }
> = {
  ok: {
    className: "text-emerald-600 dark:text-emerald-400",
    icon: CheckCircle2,
  },
  warning: {
    className: "text-amber-600 dark:text-amber-400",
    icon: AlertTriangle,
  },
  critical: {
    className: "text-destructive",
    icon: XCircle,
  },
  unknown: {
    className: "text-muted-foreground",
    icon: CircleDashed,
  },
};

const overallMeta: Record<DataHealthOverall, { className: string; labelKey: string }> = {
  healthy: {
    className: "border-emerald-500/30 bg-emerald-500/10 text-emerald-800 dark:text-emerald-300",
    labelKey: "overall_healthy",
  },
  degraded: {
    className: "border-amber-500/30 bg-amber-500/10 text-amber-800 dark:text-amber-200",
    labelKey: "overall_degraded",
  },
  unhealthy: {
    className: STATUS_BADGE_DESTRUCTIVE,
    labelKey: "overall_unhealthy",
  },
};

function formatCheckedAt(iso: string): string {
  return new Date(iso).toLocaleString();
}

function CheckRow({
  check,
  userRoles,
  onActionResult,
}: {
  check: DataHealthCheck;
  userRoles: string[];
  onActionResult: (message: string) => void;
}) {
  const t = useTranslations("data_health");
  const meta = statusMeta[check.status];
  const Icon = meta.icon;

  return (
    <div className="space-y-3 border-b border-border/70 py-4 last:border-b-0">
      <div className="flex items-start gap-3">
        <Icon className={cn("mt-0.5 size-4 shrink-0", meta.className)} />
        <div className="min-w-0 flex-1 space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <p className="font-medium">{check.label}</p>
            <span className="rounded-full border border-border px-2 py-0.5 text-xs uppercase tracking-wide text-muted-foreground">
              {t(`category_${check.category}`)}
            </span>
          </div>
          {check.detail ? (
            <p className="text-sm text-muted-foreground">{check.detail}</p>
          ) : null}
          <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
            {check.current ? (
              <span>
                {t("current")}: <span className="font-mono">{check.current}</span>
              </span>
            ) : null}
            {check.required ? (
              <span>
                {t("required")}: <span className="font-mono">{check.required}</span>
              </span>
            ) : null}
          </div>
        </div>
        <span
          className={cn(
            "shrink-0 rounded-full border px-2 py-0.5 text-xs font-medium capitalize",
            check.status === "ok" &&
              "border-emerald-500/30 bg-emerald-500/10 text-emerald-800 dark:text-emerald-300",
            check.status === "warning" &&
              "border-amber-500/30 bg-amber-500/10 text-amber-800 dark:text-amber-200",
            check.status === "critical" && STATUS_BADGE_DESTRUCTIVE,
            check.status === "unknown" && "border-border bg-muted text-muted-foreground",
          )}
        >
          {t(`status_${check.status}`)}
        </span>
      </div>

      {check.actions.length > 0 ? (
        <div className="ml-7 flex flex-wrap gap-2">
          {check.actions.map((action) => (
            <ActionButton
              key={action.id}
              action={action}
              userRoles={userRoles}
              onResult={onActionResult}
            />
          ))}
        </div>
      ) : null}
    </div>
  );
}

function ActionButton({
  action,
  userRoles,
  onResult,
}: {
  action: DataHealthAction;
  userRoles: string[];
  onResult: (message: string) => void;
}) {
  const t = useTranslations("data_health");
  const [running, setRunning] = useState(false);

  const minRole = (action.min_role ?? "authenticated") as "admin" | "operator" | "authenticated";
  const allowed = action.kind === "link" || userHasMinRole(userRoles, minRole);

  const copyCommand = async () => {
    if (!action.command) {
      return;
    }
    await navigator.clipboard.writeText(action.command);
    onResult(t("command_copied", { command: action.command }));
  };

  const runApi = async () => {
    if (!action.api_path || !action.api_method) {
      return;
    }
    setRunning(true);
    try {
      const body = DATA_HEALTH_ACTION_BODIES[action.id] ?? "{}";
      const response = await fetch(`/api/backend${action.api_path}`, {
        method: action.api_method,
        headers: { "Content-Type": "application/json" },
        body: action.api_method === "POST" ? body : undefined,
        cache: "no-store",
      });
      const raw = await response.text();
      if (!response.ok) {
        throw new Error(raw || `Request failed (${response.status})`);
      }
      try {
        const parsed = JSON.parse(raw) as unknown;
        const { resolveQueuedResult } = await import("@/lib/job-tracker");
        await resolveQueuedResult(parsed);
      } catch {
        // non-JSON or sync response is fine
      }
      onResult(t("action_started", { label: action.label }));
    } catch (error) {
      onResult(
        error instanceof Error ? error.message : t("action_failed", { label: action.label }),
      );
    } finally {
      setRunning(false);
    }
  };

  if (action.kind === "link" && action.href) {
    return (
      <Button
        render={<Link href={action.href} />}
        nativeButton={false}
        size="sm"
        variant="outline"
      >
        <ExternalLink className="size-3.5" />
        {action.label}
      </Button>
    );
  }

  if (action.kind === "cli" && action.command) {
    return (
      <Button
        type="button"
        size="sm"
        variant="outline"
        disabled={!allowed}
        onClick={() => void copyCommand()}
        title={action.description}
      >
        <ClipboardCopy className="size-3.5" />
        {action.label}
      </Button>
    );
  }

  if (action.kind === "api" && action.api_path) {
    return (
      <Button
        type="button"
        size="sm"
        variant={allowed ? "default" : "outline"}
        disabled={!allowed || running}
        onClick={() => void runApi()}
        title={
          allowed
            ? action.description
            : t("requires_role", { role: roleLabel(minRole) })
        }
      >
        {running ? (
          <LoaderCircle className="size-3.5 animate-spin" />
        ) : (
          <Play className="size-3.5" />
        )}
        {action.label}
      </Button>
    );
  }

  return null;
}

function PilotCoverageTable({
  report,
}: {
  report: DataHealthReport;
}) {
  const t = useTranslations("data_health");

  return (
    <div className="overflow-x-auto rounded-lg border border-border/70">
      <table className="w-full min-w-[32rem] text-sm">
        <thead className="bg-muted/40 text-left text-xs uppercase tracking-wide text-muted-foreground">
          <tr>
            <th className="px-3 py-2 font-medium">{t("pilot")}</th>
            <th className="px-3 py-2 font-medium">{t("historized_aq")}</th>
            <th className="px-3 py-2 font-medium">{t("live_rows")}</th>
            <th className="px-3 py-2 font-medium">{t("dataset_rows")}</th>
            <th className="px-3 py-2 font-medium">{t("lstm_ready")}</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border/60">
          {report.pilots.map((pilot) => (
            <tr key={pilot.pilot_case}>
              <td className="px-3 py-2 font-medium capitalize">{pilot.pilot_case}</td>
              <td className="px-3 py-2 tabular-nums">
                {pilot.historized_aq_observations.toLocaleString()}
              </td>
              <td className="px-3 py-2 tabular-nums">
                {report.live_inference_checked
                  ? pilot.live_inference_rows.toLocaleString()
                  : "—"}
              </td>
              <td className="px-3 py-2 tabular-nums">
                {pilot.dataset_rows.toLocaleString()}
              </td>
              <td className="px-3 py-2">
                {pilot.lstm_lookback_ready ? (
                  <CheckCircle2 className="size-4 text-emerald-600 dark:text-emerald-400" />
                ) : (
                  <XCircle className="size-4 text-destructive" />
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="border-t border-border/60 px-3 py-2 text-xs text-muted-foreground">
        {report.live_inference_checked
          ? t("lookback_note", { steps: report.lookback_steps })
          : t("lookback_note_quick", { steps: report.lookback_steps })}
      </p>
    </div>
  );
}

export function DataHealthPanel({
  userRoles,
  initialReport = null,
  compact = false,
  className,
}: DataHealthPanelProps) {
  const t = useTranslations("data_health");
  const [report, setReport] = useState<DataHealthReport | null>(initialReport);
  const [loading, setLoading] = useState(!initialReport);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [actionMessage, setActionMessage] = useState<string | null>(null);

  const load = useCallback(async (isRefresh = false) => {
    if (isRefresh) {
      setRefreshing(true);
    } else {
      setLoading(true);
    }
    setError(null);
    try {
      const payload = await fetchDataHealth();
      setReport(payload);
    } catch (loadError) {
      setError(
        loadError instanceof Error ? loadError.message : t("load_failed"),
      );
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [t]);

  useEffect(() => {
    if (!initialReport) {
      // Intentional data fetch on mount; load() manages its own loading state.
      // eslint-disable-next-line react-hooks/set-state-in-effect
      void load();
    }
  }, [initialReport, load]);

  if (loading && !report) {
    return (
      <Card className={cn("border-border/70", className)}>
        <CardContent className="flex items-center gap-2 py-8 text-sm text-muted-foreground">
          <LoaderCircle className="size-4 animate-spin" />
          {t("loading")}
        </CardContent>
      </Card>
    );
  }

  if (error && !report) {
    return (
      <Alert variant="destructive" className={className}>
        <AlertTitle>{t("load_failed")}</AlertTitle>
        <AlertDescription>{error}</AlertDescription>
      </Alert>
    );
  }

  if (!report) {
    return null;
  }

  const overall = overallMeta[report.overall];
  const issueChecks = report.checks.filter((check) => check.status !== "ok");
  const visibleChecks = compact && issueChecks.length > 0 ? issueChecks : report.checks;

  return (
    <Card className={cn("border-border/70", className)}>
      <CardHeader className="pb-3">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="space-y-1">
            <CardTitle className="text-base">{t("title")}</CardTitle>
            <CardDescription>{t("description")}</CardDescription>
          </div>
          <div className="flex items-center gap-2">
            <span
              className={cn(
                "rounded-full border px-2.5 py-0.5 text-xs font-medium",
                overall.className,
              )}
            >
              {t(overall.labelKey)}
            </span>
            <Button
              type="button"
              size="sm"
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
          </div>
        </div>
        <p className="text-sm text-muted-foreground">{report.summary}</p>
        <p className="text-xs text-muted-foreground">
          {t("last_checked", { time: formatCheckedAt(report.checked_at) })}
        </p>
      </CardHeader>

      <CardContent className="space-y-4 pt-0">
        {error ? (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        ) : null}

        {actionMessage ? (
          <Alert>
            <AlertDescription>{actionMessage}</AlertDescription>
          </Alert>
        ) : null}

        {compact && issueChecks.length === 0 ? (
          <Alert>
            <CheckCircle2 className="size-4 text-emerald-600" />
            <AlertTitle>{t("all_checks_pass")}</AlertTitle>
            <AlertDescription>{report.summary}</AlertDescription>
          </Alert>
        ) : (
          <div>
            {visibleChecks.map((check) => (
              <CheckRow
                key={check.id}
                check={check}
                userRoles={userRoles}
                onActionResult={setActionMessage}
              />
            ))}
          </div>
        )}

        {!compact ? <PilotCoverageTable report={report} /> : null}
      </CardContent>
    </Card>
  );
}
