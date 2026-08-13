"use client";

import { useEffect, useState } from "react";
import { ClipboardList, LoaderCircle } from "lucide-react";
import { useTranslations } from "next-intl";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import type { KpiEvidence } from "@/lib/analytics-types";
import { highlightIconClass } from "@/lib/theme-highlights";
import { cn } from "@/lib/utils";

function formatKpiValue(value: number | string): string {
  if (typeof value === "number") {
    return value.toLocaleString();
  }
  return value;
}

function periodLabel(
  period: string | null | undefined,
  t: (key: string) => string,
): string {
  switch (period) {
    case "last_30_days":
      return t("kpi_period_last_30_days");
    case "last_90_days":
      return t("kpi_period_last_90_days");
    case "all_time":
      return t("kpi_period_all_time");
    default:
      return period ? period.replaceAll("_", " ") : "";
  }
}

export function KpiEvidencePanel() {
  const t = useTranslations("analytics");
  const [evidence, setEvidence] = useState<KpiEvidence | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let mounted = true;

    async function loadEvidence() {
      setLoading(true);
      setError(null);
      try {
        const response = await fetch("/api/backend/api/platform/kpi-evidence", {
          cache: "no-store",
        });
        if (!response.ok) {
          throw new Error(t("kpi_evidence_load_error"));
        }
        const payload = (await response.json()) as KpiEvidence;
        if (!mounted) {
          return;
        }
        setEvidence(payload);
      } catch (err) {
        if (!mounted) {
          return;
        }
        setError(
          err instanceof Error ? err.message : t("kpi_evidence_load_error"),
        );
      } finally {
        if (mounted) {
          setLoading(false);
        }
      }
    }

    void loadEvidence();

    return () => {
      mounted = false;
    };
  }, [t]);

  return (
    <section className="space-y-4">
      <div className="space-y-1">
        <h2 className="text-xl font-semibold tracking-tight">
          {t("kpi_evidence_title")}
        </h2>
        <p className="text-sm text-muted-foreground">
          {t("kpi_evidence_desc")}
        </p>
      </div>

      {loading ? (
        <Alert>
          <LoaderCircle className="size-4 animate-spin" />
          <AlertTitle>{t("kpi_evidence_loading")}</AlertTitle>
          <AlertDescription>{t("kpi_evidence_loading_desc")}</AlertDescription>
        </Alert>
      ) : null}

      {error ? (
        <Alert variant="destructive">
          <AlertTitle>{t("kpi_evidence_unavailable")}</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}

      {evidence ? (
        <>
          <p className="text-xs text-muted-foreground">
            {t("kpi_evidence_generated", {
              time: new Date(evidence.generated_at).toLocaleString(),
            })}
          </p>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {evidence.kpis.map((item, index) => (
              <Card key={item.id} className="border-border/70">
                <CardHeader className="flex flex-row items-start justify-between space-y-0 pb-2">
                  <div className="space-y-1">
                    <CardDescription>{item.label}</CardDescription>
                    <CardTitle className="text-2xl tabular-nums">
                      {formatKpiValue(item.value)}
                    </CardTitle>
                  </div>
                  <div
                    className={cn(
                      "flex size-9 shrink-0 items-center justify-center rounded-lg",
                      highlightIconClass(index),
                    )}
                  >
                    <ClipboardList className="size-4" />
                  </div>
                </CardHeader>
                <CardContent className="space-y-1">
                  {item.period ? (
                    <p className="text-xs font-medium text-muted-foreground">
                      {periodLabel(item.period, t)}
                    </p>
                  ) : null}
                  {item.target ? (
                    <p className="text-xs text-muted-foreground">{item.target}</p>
                  ) : null}
                  {item.detail ? (
                    <p className="text-xs text-muted-foreground/80">{item.detail}</p>
                  ) : null}
                </CardContent>
              </Card>
            ))}
          </div>

          <Card className="border-border/70">
            <CardHeader className="pb-2">
              <CardTitle className="text-base">
                {t("kpi_assets_title")}
              </CardTitle>
              <CardDescription>{t("kpi_assets_desc")}</CardDescription>
            </CardHeader>
            <CardContent>
              <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <div>
                  <dt className="text-xs text-muted-foreground">
                    {t("kpi_assets_datasets")}
                  </dt>
                  <dd className="text-lg font-semibold tabular-nums">
                    {evidence.repository_assets.open_datasets}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-muted-foreground">
                    {t("kpi_assets_graphs")}
                  </dt>
                  <dd className="text-lg font-semibold tabular-nums">
                    {evidence.repository_assets.pipeline_graphs}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-muted-foreground">
                    {t("kpi_assets_jobs")}
                  </dt>
                  <dd className="text-lg font-semibold tabular-nums">
                    {evidence.repository_assets.ingestion_jobs}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-muted-foreground">
                    {t("kpi_assets_ml")}
                  </dt>
                  <dd className="text-lg font-semibold tabular-nums">
                    {evidence.repository_assets.ml_artifacts_ready}/
                    {evidence.repository_assets.ml_artifacts_total}
                  </dd>
                </div>
              </dl>
            </CardContent>
          </Card>
        </>
      ) : null}
    </section>
  );
}
