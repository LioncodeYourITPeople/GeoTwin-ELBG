"use client";

import { useCallback, useEffect, useState } from "react";
import { LoaderCircle, RefreshCw, ShieldCheck } from "lucide-react";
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
import { fetchPreflight, type PreflightCheck, type PreflightReport } from "@/lib/preflight";
import { cn } from "@/lib/utils";

function statusClass(status: PreflightCheck["status"]): string {
  switch (status) {
    case "ok":
      return "border-emerald-500/40 bg-emerald-500/10 text-emerald-900 dark:text-emerald-200";
    case "not_configured":
      return "border-amber-500/40 bg-amber-500/10 text-amber-900 dark:text-amber-200";
    default:
      return "border-red-500/40 bg-red-500/10 text-red-900 dark:text-red-200";
  }
}

function statusLabel(
  status: PreflightCheck["status"],
  t: (key: string) => string,
): string {
  if (status === "ok") {
    return t("preflight_status_ok");
  }
  if (status === "not_configured") {
    return t("preflight_status_not_configured");
  }
  return t("preflight_status_failed");
}

export function PreflightTool() {
  const t = useTranslations("tools");
  const tc = useTranslations("common");
  const [report, setReport] = useState<PreflightReport | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setReport(await fetchPreflight());
    } catch (err) {
      setReport(null);
      setError(err instanceof Error ? err.message : t("preflight_error"));
    } finally {
      setLoading(false);
    }
  }, [t]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void refresh();
  }, [refresh]);

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-lg">
          <ShieldCheck className="size-5 text-primary" aria-hidden />
          {t("preflight_title")}
        </CardTitle>
        <CardDescription>{t("preflight_description")}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <Button type="button" onClick={() => void refresh()} disabled={loading}>
          {loading ? (
            <LoaderCircle className="size-4 animate-spin" aria-hidden />
          ) : (
            <RefreshCw className="size-4" aria-hidden />
          )}
          {t("preflight_run")}
        </Button>

        {error ? (
          <Alert variant="destructive">
            <AlertTitle>{tc("error")}</AlertTitle>
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        ) : null}

        {report ? (
          <div className="space-y-3">
            <p className="text-xs text-muted-foreground">
              {t("preflight_checked_at", {
                time: new Date(report.checked_at).toLocaleString(),
              })}
            </p>
            <ul className="grid gap-2 sm:grid-cols-2">
              {report.checks.map((check) => (
                <li
                  key={check.id}
                  className={cn(
                    "rounded-md border px-3 py-2",
                    statusClass(check.status),
                  )}
                >
                  <p className="text-sm font-medium">{check.label}</p>
                  <p className="text-xs opacity-90">{statusLabel(check.status, t)}</p>
                  {check.detail ? (
                    <p className="mt-1 text-xs opacity-80">{check.detail}</p>
                  ) : null}
                </li>
              ))}
            </ul>
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}