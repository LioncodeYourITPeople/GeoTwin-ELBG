"use client";

import { useCallback, useState } from "react";
import { Download, FileSpreadsheet, LoaderCircle, RefreshCw } from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import type { MunicipalReportEntry, MunicipalReportList } from "@/lib/analytics-types";
import { canExportAnalytics } from "@/lib/roles";
import type { AuthUser } from "@/lib/session";
import { cn } from "@/lib/utils";

type ReportsPanelProps = {
  initialReports: MunicipalReportList;
  user: AuthUser;
  primaryPilotCase: string | null;
};

function formatBytes(size: number): string {
  if (size < 1024) {
    return `${size} B`;
  }
  return `${(size / 1024).toFixed(1)} KB`;
}

function formatGeneratedAt(iso: string): string {
  return new Date(iso).toLocaleString();
}

function reportDownloadUrl(storageKey: string): string {
  return `/api/backend/api/files/${storageKey}`;
}

export function ReportsPanel({
  initialReports,
  user,
  primaryPilotCase,
}: ReportsPanelProps) {
  const [reports, setReports] = useState(initialReports.items);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refreshReports = useCallback(async () => {
    setBusy(true);
    setError(null);
    try {
      const response = await fetch("/api/backend/api/platform/reports", {
        cache: "no-store",
      });
      if (!response.ok) {
        throw new Error("Could not load reports");
      }
      const payload = (await response.json()) as MunicipalReportList;
      setReports(payload.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load reports");
    } finally {
      setBusy(false);
    }
  }, []);

  const generateReport = useCallback(async () => {
    if (!canExportAnalytics(user.roles)) {
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const query = primaryPilotCase ? `?pilot_case=${encodeURIComponent(primaryPilotCase)}` : "";
      const response = await fetch(
        `/api/backend/api/platform/reports/generate${query}`,
        { method: "POST" },
      );
      if (!response.ok) {
        throw new Error("Report generation failed");
      }
      await refreshReports();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate report");
    } finally {
      setBusy(false);
    }
  }, [primaryPilotCase, refreshReports, user.roles]);

  return (
    <section className="space-y-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-1">
          <h2 className="text-xl font-semibold tracking-tight">Scheduled reports</h2>
          <p className="text-sm text-muted-foreground">
            Weekly CSV summaries generated automatically (Mondays 08:00 UTC) and on demand.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" size="sm" onClick={refreshReports} disabled={busy}>
            {busy ? (
              <LoaderCircle className="size-4 animate-spin" />
            ) : (
              <RefreshCw className="size-4" />
            )}
            Refresh
          </Button>
          {canExportAnalytics(user.roles) ? (
            <Button size="sm" onClick={generateReport} disabled={busy}>
              <FileSpreadsheet className="size-4" />
              Generate now
            </Button>
          ) : null}
        </div>
      </div>

      {error ? (
        <p className="text-sm text-destructive">{error}</p>
      ) : null}

      {reports.length === 0 ? (
        <Card className="border-border/70">
          <CardContent className="py-8 text-center text-sm text-muted-foreground">
            No reports yet. Weekly reports are created by the ingestion scheduler, or use
            &quot;Generate now&quot; to create one immediately.
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-3">
          {reports.map((report: MunicipalReportEntry) => (
            <Card key={report.report_id} className="border-border/70">
              <CardHeader className="flex flex-row items-start justify-between space-y-0 pb-2">
                <div className="space-y-1">
                  <CardTitle className="text-base">{report.municipality}</CardTitle>
                  <CardDescription>
                    {report.report_type} · {formatGeneratedAt(report.generated_at)} ·{" "}
                    {formatBytes(report.size_bytes)}
                  </CardDescription>
                </div>
                <a
                  href={reportDownloadUrl(report.storage_key)}
                  download
                  className={cn(
                    "inline-flex h-8 items-center gap-1.5 rounded-lg border border-border px-3 text-sm font-medium",
                    "hover:bg-muted/50",
                  )}
                >
                  <Download className="size-4" />
                  CSV
                </a>
              </CardHeader>
            </Card>
          ))}
        </div>
      )}
    </section>
  );
}
