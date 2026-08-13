"use client";

import { CheckCircle2, CircleAlert, CircleDashed, LoaderCircle } from "lucide-react";
import { useTranslations } from "next-intl";

import {
  BarList,
  MetricGrid,
  MetricTile,
  asNumber,
  asRecord,
  asString,
  formatPercent,
  formatRmse,
} from "@/components/ml/ml-shared";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import type { MlArtifactStatus } from "@/lib/ml-types";
import { cn } from "@/lib/utils";

function DatasetStatusDetails({ data }: { data: Record<string, unknown> }) {
  const t = useTranslations("ml");
  const rowCounts = asRecord(data.row_counts);
  const config = asRecord(data.config);
  const warnings = Array.isArray(data.warnings)
    ? data.warnings.filter((item): item is string => typeof item === "string")
    : [];

  return (
    <div className="space-y-3">
      <MetricGrid>
        <MetricTile label={t("train_rows")} value={asNumber(rowCounts?.train) ?? "—"} />
        <MetricTile label={t("val_rows")} value={asNumber(rowCounts?.val) ?? "—"} />
        <MetricTile label={t("test_rows")} value={asNumber(rowCounts?.test) ?? "—"} />
      </MetricGrid>
      {config ? (
        <div className="flex flex-wrap gap-2 text-xs text-muted-foreground">
          {Array.isArray(config.pilot_cases) ? (
            <span>
              {t("pilots")}: {(config.pilot_cases as string[]).join(", ")}
            </span>
          ) : null}
          {asString(config.freq) ? <span>{t("frequency")}: {asString(config.freq)}</span> : null}
        </div>
      ) : null}
      {warnings.length > 0 ? (
        <p className="text-xs text-amber-700 dark:text-amber-300">
          {t("warning_count", { count: warnings.length })}
        </p>
      ) : null}
    </div>
  );
}

function LstmStatusDetails({ data }: { data: Record<string, unknown> }) {
  const t = useTranslations("ml");
  const training = asRecord(data.training);
  const bestRmse =
    asNumber(training?.best_val_rmse) ??
    asNumber(asRecord(data.evaluation)?.best_val_rmse);

  return (
    <div className="space-y-3">
      <MetricGrid>
        <MetricTile
          label={t("best_val_rmse")}
          value={bestRmse !== null ? formatRmse(bestRmse) : "—"}
        />
        <MetricTile
          label={t("model_version")}
          value={asString(data.model_version) ?? "—"}
        />
        <MetricTile
          label={t("features")}
          value={
            Array.isArray(data.feature_columns)
              ? String(data.feature_columns.length)
              : "—"
          }
        />
      </MetricGrid>
      {asString(data.trained_at) ? (
        <p className="text-xs text-muted-foreground">
          {t("trained_at")}: {asString(data.trained_at)}
        </p>
      ) : null}
    </div>
  );
}

function RandomForestStatusDetails({ data }: { data: Record<string, unknown> }) {
  const t = useTranslations("ml");
  const valAccuracy = asNumber(data.val_accuracy);
  const featureImportance = asRecord(data.feature_importance);
  const topFeatures = featureImportance
    ? Object.entries(featureImportance)
        .sort(([, a], [, b]) => (b as number) - (a as number))
        .slice(0, 5)
        .map(([label, value]) => ({ label, value: value as number }))
    : [];

  return (
    <div className="space-y-3">
      <MetricGrid>
        <MetricTile
          label={t("val_accuracy")}
          value={valAccuracy !== null ? formatPercent(valAccuracy) : "—"}
        />
        <MetricTile label={t("train_rows")} value={asNumber(data.train_rows) ?? "—"} />
        <MetricTile
          label={t("model_version")}
          value={asString(asRecord(data.model)?.version) ?? "—"}
        />
      </MetricGrid>
      {topFeatures.length > 0 ? (
        <div className="space-y-1.5">
          <p className="text-xs font-medium text-muted-foreground">{t("top_features")}</p>
          <BarList items={topFeatures} valueFormatter={(value) => value.toFixed(2)} />
        </div>
      ) : null}
    </div>
  );
}

export function MlStatusCard({
  artifact,
  isRefreshing,
  highlighted = false,
}: {
  artifact: MlArtifactStatus;
  isRefreshing: boolean;
  highlighted?: boolean;
}) {
  const t = useTranslations("ml");
  const { status } = artifact;
  const fetchFailed = artifact.fetchFailed === true;
  const Icon = fetchFailed
    ? CircleAlert
    : status.exists
      ? CheckCircle2
      : CircleDashed;
  const iconClass = fetchFailed
    ? "text-amber-600 dark:text-amber-400"
    : status.exists
      ? "text-emerald-600 dark:text-emerald-400"
      : "text-muted-foreground";

  return (
    <Card
      className={cn(
        "border-border/70 transition-shadow",
        highlighted && "ring-2 ring-primary/60 shadow-md",
      )}
    >
      <CardHeader className="pb-2">
        <div className="flex items-start justify-between gap-2">
          <div className="space-y-1">
            <CardTitle className="text-base">{artifact.label}</CardTitle>
            <CardDescription>{artifact.description}</CardDescription>
          </div>
          {isRefreshing ? (
            <LoaderCircle className="size-4 shrink-0 animate-spin text-muted-foreground" />
          ) : (
            <Icon className={cn("size-4 shrink-0", iconClass)} />
          )}
        </div>
      </CardHeader>
      <CardContent className="space-y-3 text-sm">
        <span
          className={cn(
            "inline-flex rounded-full border px-2 py-0.5 text-xs font-medium",
            fetchFailed
              ? "border-amber-500/30 bg-amber-500/10 text-amber-900 dark:text-amber-300"
              : status.exists
                ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-800 dark:text-emerald-300"
                : "border-border bg-muted text-muted-foreground",
          )}
        >
          {fetchFailed
            ? t("status_unavailable")
            : status.exists
              ? t("ready")
              : t("not_found_status")}
        </span>
        <p className="truncate font-mono text-xs text-muted-foreground">{status.path}</p>
        {fetchFailed ? (
          <p className="text-xs text-muted-foreground">{t("status_unavailable_hint")}</p>
        ) : null}
        {!fetchFailed && status.exists && status.data ? (
          artifact.id === "dataset" ? (
            <DatasetStatusDetails data={status.data} />
          ) : artifact.id === "lstm" ? (
            <LstmStatusDetails data={status.data} />
          ) : (
            <RandomForestStatusDetails data={status.data} />
          )
        ) : null}
      </CardContent>
    </Card>
  );
}
