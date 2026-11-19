"use client";

import { AlertCircle, CheckCircle2, CircleX } from "lucide-react";
import { useTranslations } from "next-intl";

import {
  BarList,
  KeyValueTable,
  MetricGrid,
  MetricTile,
  PathRow,
  SectionHeading,
  WarningsList,
  asNumber,
  asRecord,
  asString,
  formatPercent,
  formatRmse,
} from "@/components/ml/ml-shared";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { stringifyForDisplay } from "@/lib/format-data-path";
import type { MlJobResult } from "@/lib/ml-types";
import { cn } from "@/lib/utils";

function parseJsonBody(body: string): Record<string, unknown> | null {
  try {
    const parsed = JSON.parse(body) as unknown;
    return asRecord(parsed);
  } catch {
    return null;
  }
}

function BuildDatasetResult({ data }: { data: Record<string, unknown> }) {
  const t = useTranslations("ml");
  const warnings = Array.isArray(data.warnings)
    ? data.warnings.filter((item): item is string => typeof item === "string")
    : [];

  return (
    <div className="space-y-4">
      <MetricGrid>
        <MetricTile label={t("train_rows")} value={asNumber(data.train_rows) ?? "—"} />
        <MetricTile label={t("val_rows")} value={asNumber(data.val_rows) ?? "—"} />
        <MetricTile label={t("test_rows")} value={asNumber(data.test_rows) ?? "—"} />
      </MetricGrid>
      {asString(data.output_dir) ? <PathRow label={t("output_dir")} path={asString(data.output_dir)!} /> : null}
      {asString(data.manifest_path) ? (
        <PathRow label={t("manifest_path")} path={asString(data.manifest_path)!} />
      ) : null}
      <WarningsList warnings={warnings} />
    </div>
  );
}

function TrainLstmResult({ data }: { data: Record<string, unknown> }) {
  const t = useTranslations("ml");
  const warnings = Array.isArray(data.warnings)
    ? data.warnings.filter((item): item is string => typeof item === "string")
    : [];

  return (
    <div className="space-y-4">
      <MetricGrid>
        <MetricTile label={t("epochs_run")} value={asNumber(data.epochs_run) ?? "—"} />
        <MetricTile
          label={t("best_val_rmse")}
          value={
            asNumber(data.best_val_rmse) !== null
              ? formatRmse(asNumber(data.best_val_rmse)!)
              : "—"
          }
        />
        <MetricTile label={t("model_version")} value={asString(data.model_version) ?? "—"} />
      </MetricGrid>
      {asString(data.best_checkpoint) ? (
        <PathRow label={t("best_checkpoint")} path={asString(data.best_checkpoint)!} />
      ) : null}
      {asString(data.run_id) ? <PathRow label={t("run_id")} path={asString(data.run_id)!} /> : null}
      <WarningsList warnings={warnings} />
    </div>
  );
}

function TuneLstmResult({ data }: { data: Record<string, unknown> }) {
  const t = useTranslations("ml");
  const tuningResults = asRecord(data.tuning_results);
  const rows = tuningResults
    ? Object.entries(tuningResults).map(([key, value]) => {
        const record = asRecord(value);
        const rmse = asNumber(record?.best_val_rmse ?? record?.val_rmse);
        return {
          key,
          value: rmse !== null ? formatRmse(rmse) : stringifyForDisplay(value),
        };
      })
    : [];

  return (
    <div className="space-y-4">
      <MetricGrid>
        <MetricTile
          label={t("best_val_rmse")}
          value={
            asNumber(data.best_val_rmse) !== null
              ? formatRmse(asNumber(data.best_val_rmse)!)
              : "—"
          }
        />
        <MetricTile label={t("model_version")} value={asString(data.model_version) ?? "—"} />
      </MetricGrid>
      {rows.length > 0 ? (
        <div className="space-y-2">
          <SectionHeading title={t("tuning_results")} />
          <KeyValueTable rows={rows} />
        </div>
      ) : null}
    </div>
  );
}

function SplitMetricsTable({ report }: { report: Record<string, unknown> }) {
  const t = useTranslations("ml");
  const splits = asRecord(report.splits);
  if (!splits) {
    return null;
  }

  const rows = Object.entries(splits).map(([split, value]) => {
    const metrics = asRecord(value);
    const metricPairs = metrics
      ? Object.entries(metrics)
          .filter(([key]) => key !== "n_samples")
          .map(([key, metricValue]) => `${key}: ${String(metricValue)}`)
          .join(", ")
      : "—";
    return {
      key: split,
      value: `${asNumber(metrics?.n_samples) ?? "—"} samples · ${metricPairs || "—"}`,
    };
  });

  return (
    <div className="space-y-2">
      <SectionHeading title={t("split_metrics")} />
      <KeyValueTable rows={rows} />
    </div>
  );
}

function EvaluateLstmResult({ data }: { data: Record<string, unknown> }) {
  const t = useTranslations("ml");
  const report = asRecord(data.report);

  return (
    <div className="space-y-4">
      {asString(data.report_path) ? (
        <PathRow label={t("report_path")} path={asString(data.report_path)!} />
      ) : null}
      {report ? <SplitMetricsTable report={report} /> : null}
      {report && Array.isArray(report.warnings) ? (
        <WarningsList warnings={report.warnings.filter((item): item is string => typeof item === "string")} />
      ) : null}
    </div>
  );
}

function BacktestLstmResult({ data }: { data: Record<string, unknown> }) {
  const t = useTranslations("ml");
  const report = asRecord(data.report);
  const originsByPilot = asRecord(report?.origins_by_pilot);
  const pilotRows = originsByPilot
    ? Object.entries(originsByPilot).map(([key, value]) => ({ key, value: String(value) }))
    : [];

  return (
    <div className="space-y-4">
      <MetricGrid>
        <MetricTile label={t("backtest_origins")} value={asNumber(report?.n_origins) ?? "—"} />
      </MetricGrid>
      {pilotRows.length > 0 ? <KeyValueTable rows={pilotRows} /> : null}
      {report ? <SplitMetricsTable report={report} /> : null}
    </div>
  );
}

function TrainRandomForestResult({ data }: { data: Record<string, unknown> }) {
  const t = useTranslations("ml");
  const featureImportance = asRecord(data.feature_importance);
  const topFeatures = featureImportance
    ? Object.entries(featureImportance)
        .sort(([, a], [, b]) => (b as number) - (a as number))
        .slice(0, 8)
        .map(([label, value]) => ({ label, value: value as number }))
    : [];

  return (
    <div className="space-y-4">
      <MetricGrid>
        <MetricTile
          label={t("train_accuracy")}
          value={
            asNumber(data.train_accuracy) !== null
              ? formatPercent(asNumber(data.train_accuracy)!)
              : "—"
          }
        />
        <MetricTile
          label={t("val_accuracy")}
          value={
            asNumber(data.val_accuracy) !== null
              ? formatPercent(asNumber(data.val_accuracy)!)
              : "—"
          }
        />
        <MetricTile label={t("model_version")} value={asString(data.model_version) ?? "—"} />
      </MetricGrid>
      {topFeatures.length > 0 ? (
        <div className="space-y-2">
          <SectionHeading title={t("feature_importance")} />
          <BarList items={topFeatures} valueFormatter={(value) => value.toFixed(3)} />
        </div>
      ) : null}
    </div>
  );
}

function ClassificationReport({ report }: { report: Record<string, unknown> }) {
  const t = useTranslations("ml");
  const splits = asRecord(report.splits);

  if (!splits) {
    return null;
  }

  const rows = Object.entries(splits).map(([split, value]) => {
    const metrics = asRecord(value);
    const accuracy = asNumber(metrics?.accuracy);
    return {
      key: split,
      value: accuracy !== null ? formatPercent(accuracy) : "—",
    };
  });

  return (
    <div className="space-y-2">
      <SectionHeading title={t("split_accuracy")} />
      <KeyValueTable rows={rows} />
    </div>
  );
}

function EvaluateRandomForestResult({ data }: { data: Record<string, unknown> }) {
  const t = useTranslations("ml");
  const report = asRecord(data.report);

  return (
    <div className="space-y-4">
      {asString(data.report_path) ? (
        <PathRow label={t("report_path")} path={asString(data.report_path)!} />
      ) : null}
      {report ? <ClassificationReport report={report} /> : null}
    </div>
  );
}

function ScoreRandomForestResult({ data }: { data: Record<string, unknown> }) {
  const t = useTranslations("ml");
  const byPilot = asRecord(data.high_risk_by_pilot);
  const pilotRows = byPilot
    ? Object.entries(byPilot).map(([key, value]) => ({ key, value: String(value) }))
    : [];
  const total = asNumber(data.total_rows) ?? 0;
  const highRisk = asNumber(data.high_risk_rows) ?? 0;

  return (
    <div className="space-y-4">
      <MetricGrid>
        <MetricTile label={t("total_rows")} value={total} />
        <MetricTile label={t("high_risk_rows")} value={highRisk} />
        <MetricTile
          label={t("high_risk_share")}
          value={total > 0 ? formatPercent(highRisk / total) : "—"}
        />
      </MetricGrid>
      {pilotRows.length > 0 ? (
        <div className="space-y-2">
          <SectionHeading title={t("high_risk_by_pilot")} />
          <KeyValueTable rows={pilotRows} />
        </div>
      ) : null}
      {asString(data.red_zones_path) ? (
        <PathRow label={t("red_zones_path")} path={asString(data.red_zones_path)!} />
      ) : null}
    </div>
  );
}

function GenericResult({ data }: { data: Record<string, unknown> }) {
  const rows = Object.entries(data).map(([key, value]) => ({
    key,
    value:
      typeof value === "object" && value !== null
        ? stringifyForDisplay(value)
        : String(value),
  }));
  return <KeyValueTable rows={rows} />;
}

function ResultBody({ actionId, data }: { actionId: string | null; data: Record<string, unknown> }) {
  switch (actionId) {
    case "build-dataset":
      return <BuildDatasetResult data={data} />;
    case "train-lstm":
      return <TrainLstmResult data={data} />;
    case "tune-lstm":
      return <TuneLstmResult data={data} />;
    case "evaluate-lstm":
      return <EvaluateLstmResult data={data} />;
    case "backtest-lstm":
      return <BacktestLstmResult data={data} />;
    case "train-random-forest":
      return <TrainRandomForestResult data={data} />;
    case "evaluate-random-forest":
      return <EvaluateRandomForestResult data={data} />;
    case "score-random-forest":
      return <ScoreRandomForestResult data={data} />;
    default:
      return <GenericResult data={data} />;
  }
}

type MlResultViewProps = {
  actionId: string | null;
  actionLabel: string | null;
  result: MlJobResult | null;
};

export function MlResultView({ actionId, actionLabel, result }: MlResultViewProps) {
  const t = useTranslations("ml");

  if (!result) {
    return <p className="text-sm text-muted-foreground">{t("run_to_see")}</p>;
  }

  const success = result.status >= 200 && result.status < 300;
  const parsed = success ? parseJsonBody(result.body) : null;
  const statusClass = success
    ? "text-emerald-600 dark:text-emerald-400"
    : result.status >= 400
      ? "text-destructive"
      : "text-muted-foreground";

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3 text-sm">
        <span className={cn("inline-flex items-center gap-1.5 font-medium", statusClass)}>
          {success ? <CheckCircle2 className="size-4" /> : <CircleX className="size-4" />}
          {result.status} {result.statusText}
        </span>
        <span className="text-muted-foreground">{result.durationMs} ms</span>
        {actionLabel ? <span className="text-muted-foreground">{actionLabel}</span> : null}
      </div>

      {!success ? (
        <Alert variant="destructive">
          <AlertCircle className="size-4" />
          <AlertTitle>{t("request_failed")}</AlertTitle>
          <AlertDescription>
            {result.status === 502 && result.body.includes("fetch failed")
              ? t("proxy_timeout_hint")
              : parsed && asString(parsed.detail)
                ? asString(parsed.detail)
                : parsed && asString(parsed.error)
                  ? asString(parsed.error)
                  : result.body || t("error_hint")}
          </AlertDescription>
        </Alert>
      ) : parsed ? (
        <ResultBody actionId={actionId} data={parsed} />
      ) : result.body ? (
        <p className="whitespace-pre-wrap text-sm text-muted-foreground">{result.body}</p>
      ) : (
        <p className="text-sm text-muted-foreground">{t("empty_body")}</p>
      )}
    </div>
  );
}
