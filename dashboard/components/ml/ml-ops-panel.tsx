"use client";

import { useCallback, useMemo, useState } from "react";
import Link from "next/link";
import {
  ArrowUpCircle,
  CircleAlert,
  GitBranch,
  LoaderCircle,
  RefreshCw,
} from "lucide-react";
import { useTranslations } from "next-intl";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { buttonVariants } from "@/components/ui/button-variants";
import { PageHeader } from "@/components/page-header";
import { roleLabel, userHasMinRole } from "@/lib/api-test-roles";
import { MLOPS_EXPERIMENTS, MLOPS_MODELS, MLOPS_STAGES } from "@/lib/ml-ops";
import type {
  MlRun,
  MlRunListResponse,
  ModelVersion,
  ModelVersionListResponse,
  PromoteModelResponse,
} from "@/lib/ml-ops-types";
import { cn } from "@/lib/utils";

type RegistryState = Record<string, ModelVersion[]>;

type MlOpsPanelProps = {
  initialRuns: MlRun[];
  initialRegistry: RegistryState;
  userRoles: string[];
};

function formatTimestamp(value: string | null | undefined): string {
  if (!value) {
    return "—";
  }
  return new Date(value).toLocaleString();
}

function formatMetric(value: unknown): string {
  if (value === null || value === undefined) {
    return "—";
  }
  if (typeof value === "number") {
    return Number.isInteger(value) ? String(value) : value.toFixed(4);
  }
  return String(value);
}

function stageBadgeClass(stage: string): string {
  switch (stage) {
    case "production":
      return "border-emerald-500/40 bg-emerald-500/10 text-emerald-800 dark:text-emerald-300";
    case "staging":
      return "border-amber-500/40 bg-amber-500/10 text-amber-900 dark:text-amber-200";
    case "archived":
      return "border-border bg-muted text-muted-foreground";
    default:
      return "border-border bg-background text-muted-foreground";
  }
}

async function fetchRuns(experiment?: string): Promise<MlRun[]> {
  const params = new URLSearchParams();
  if (experiment) {
    params.set("experiment", experiment);
  }
  const query = params.toString();
  const response = await fetch(
    `/api/backend/api/ml/ops/runs${query ? `?${query}` : ""}`,
    { cache: "no-store" },
  );
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Failed to load runs (${response.status})`);
  }
  const payload = (await response.json()) as MlRunListResponse;
  return payload.runs;
}

async function fetchVersions(modelName: string): Promise<ModelVersion[]> {
  const response = await fetch(
    `/api/backend/api/ml/ops/models/${encodeURIComponent(modelName)}/versions`,
    { cache: "no-store" },
  );
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Failed to load versions (${response.status})`);
  }
  const payload = (await response.json()) as ModelVersionListResponse;
  return payload.versions;
}

async function promoteVersion(
  modelName: string,
  version: number,
  stage: string,
): Promise<PromoteModelResponse> {
  const response = await fetch(
    `/api/backend/api/ml/ops/models/${encodeURIComponent(modelName)}/versions/${version}/promote`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ stage, skip_gates: false }),
      cache: "no-store",
    },
  );
  const raw = await response.text();
  if (!response.ok) {
    let message = raw;
    try {
      const parsed = JSON.parse(raw) as { detail?: string };
      message = parsed.detail ?? raw;
    } catch {
      // keep raw text
    }
    throw new Error(message || `Promotion failed (${response.status})`);
  }
  return JSON.parse(raw) as PromoteModelResponse;
}

function StageBadge({ stage }: { stage: string }) {
  const t = useTranslations("mlops");
  return (
    <span
      className={cn(
        "inline-flex border px-1.5 py-0.5 text-[11px] font-medium capitalize",
        stageBadgeClass(stage),
      )}
    >
      {t(stage)}
    </span>
  );
}

export function MlOpsPanel({
  initialRuns,
  initialRegistry,
  userRoles,
}: MlOpsPanelProps) {
  const t = useTranslations("mlops");
  const isAdmin = userHasMinRole(userRoles, "admin");
  const [runs, setRuns] = useState(initialRuns);
  const [registry, setRegistry] = useState<RegistryState>(initialRegistry);
  const [experimentFilter, setExperimentFilter] = useState<string>("all");
  const [selectedModel, setSelectedModel] = useState(MLOPS_MODELS[0]?.id ?? "");
  const [error, setError] = useState<string | null>(null);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [promotingKey, setPromotingKey] = useState<string | null>(null);

  const modelInfo = useMemo(
    () => MLOPS_MODELS.find((model) => model.id === selectedModel),
    [selectedModel],
  );

  const versions = registry[selectedModel] ?? [];

  const productionVersion = useMemo(
    () => versions.find((version) => version.stage === "production"),
    [versions],
  );

  const refreshAll = useCallback(async () => {
    setIsRefreshing(true);
    setError(null);
    try {
      const experiment =
        experimentFilter === "all" ? undefined : experimentFilter;
      const [nextRuns, ...registryLists] = await Promise.all([
        fetchRuns(experiment),
        ...MLOPS_MODELS.map((model) => fetchVersions(model.id)),
      ]);
      setRuns(nextRuns);
      const nextRegistry: RegistryState = {};
      MLOPS_MODELS.forEach((model, index) => {
        nextRegistry[model.id] = registryLists[index] ?? [];
      });
      setRegistry(nextRegistry);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : t("refresh_failed"));
    } finally {
      setIsRefreshing(false);
    }
  }, [experimentFilter, t]);

  const handlePromote = useCallback(
    async (modelName: string, version: number, stage: string) => {
      if (stage === "production") {
        const confirmed = window.confirm(t("promote_production_confirm", { version }));
        if (!confirmed) {
          return;
        }
      }
      const key = `${modelName}:${version}:${stage}`;
      setPromotingKey(key);
      setError(null);
      try {
        await promoteVersion(modelName, version, stage);
        const updated = await fetchVersions(modelName);
        setRegistry((current) => ({ ...current, [modelName]: updated }));
      } catch (exc) {
        setError(exc instanceof Error ? exc.message : t("promotion_failed"));
      } finally {
        setPromotingKey(null);
      }
    },
    [t],
  );

  const applyExperimentFilter = (experiment: string) => {
    setExperimentFilter(experiment);
    void fetchRuns(experiment === "all" ? undefined : experiment)
      .then(setRuns)
      .catch((exc) => {
        setError(exc instanceof Error ? exc.message : t("load_runs_failed"));
      });
  };

  return (
    <div className="space-y-4">
      <PageHeader
        icon={GitBranch}
        title={t("page_title")}
        description={t("ops_page_desc")}
        meta={
          <>
            {t("view_access", { role: roleLabel("authenticated") })}
            {t("promotion_admin")}
          </>
        }
        actions={
          <div className="flex flex-wrap gap-2">
            <Link
              href="/ml"
              className={cn(buttonVariants({ variant: "outline", size: "sm" }))}
            >
              {t("train_hint_link")}
            </Link>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => void refreshAll()}
              disabled={isRefreshing || promotingKey !== null}
            >
              {isRefreshing ? (
                <LoaderCircle className="size-4 animate-spin" />
              ) : (
                <RefreshCw className="size-4" />
              )}
              {t("refresh")}
            </Button>
          </div>
        }
      />

      {error ? (
        <Alert variant="destructive">
          <CircleAlert className="size-4" />
          <AlertTitle>{t("operation_failed")}</AlertTitle>
          <AlertDescription className="whitespace-pre-wrap">{error}</AlertDescription>
        </Alert>
      ) : null}

      <div className="grid gap-4 xl:grid-cols-2">
        <section className="border border-border/70">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border/70 px-3 py-2">
            <div>
              <h2 className="text-sm font-medium">{t("runs_title")}</h2>
              <p className="text-xs text-muted-foreground">{t("runs_desc")}</p>
            </div>
            <div className="flex flex-wrap gap-1">
              <Button
                type="button"
                size="sm"
                variant={experimentFilter === "all" ? "default" : "outline"}
                className="h-7 px-2 text-xs"
                onClick={() => applyExperimentFilter("all")}
              >
                {t("filter_all")}
              </Button>
              {MLOPS_EXPERIMENTS.map((experiment) => (
                <Button
                  key={experiment.id}
                  type="button"
                  size="sm"
                  variant={
                    experimentFilter === experiment.id ? "default" : "outline"
                  }
                  className="h-7 px-2 text-xs"
                  onClick={() => applyExperimentFilter(experiment.id)}
                >
                  {t(experiment.tKey)}
                </Button>
              ))}
            </div>
          </div>
          <div className="px-1 py-1">
            {runs.length === 0 ? (
              <p className="px-2 py-4 text-sm text-muted-foreground">
                {t("no_runs")}{" "}
                <Link href="/ml" className="underline-offset-4 hover:underline">
                  {t("train_hint_link")}
                </Link>
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[640px] text-left text-xs">
                  <thead>
                    <tr className="border-b text-muted-foreground">
                      <th className="px-2 py-1.5 font-medium">{t("run")}</th>
                      <th className="px-2 py-1.5 font-medium">{t("experiment")}</th>
                      <th className="px-2 py-1.5 font-medium">{t("status")}</th>
                      <th className="px-2 py-1.5 font-medium">{t("created")}</th>
                      <th className="px-2 py-1.5 font-medium">{t("git")}</th>
                      <th className="px-2 py-1.5 font-medium">{t("run_id")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {runs.map((run) => (
                      <tr
                        key={run.id}
                        className="border-b border-border/50 last:border-0"
                      >
                        <td className="px-2 py-2 align-top">
                          <p className="font-medium">{run.run_name ?? "—"}</p>
                          {run.parent_run_id ? (
                            <p className="font-mono text-[10px] text-muted-foreground">
                              parent {run.parent_run_id.slice(0, 8)}…
                            </p>
                          ) : null}
                        </td>
                        <td className="px-2 py-2 align-top">{run.experiment_name}</td>
                        <td className="px-2 py-2 align-top capitalize">{run.status}</td>
                        <td className="px-2 py-2 align-top whitespace-nowrap">
                          {formatTimestamp(run.created_at)}
                        </td>
                        <td className="px-2 py-2 align-top font-mono">
                          {run.tags.git_commit?.slice(0, 8) ?? "—"}
                        </td>
                        <td className="px-2 py-2 align-top font-mono">{run.id}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </section>

        <section className="border border-border/70">
          <div className="space-y-2 border-b border-border/70 px-3 py-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-sm font-medium">{t("tab_registry")}</h2>
                <p className="text-xs text-muted-foreground">
                  {modelInfo
                    ? t(modelInfo.tDescKey ?? modelInfo.description)
                    : null}
                </p>
              </div>
              {productionVersion ? (
                <span className="border border-emerald-500/40 bg-emerald-500/10 px-2 py-1 text-[11px] font-medium text-emerald-900 dark:text-emerald-300">
                  {t("current_production", { version: productionVersion.version })}
                </span>
              ) : (
                <span className="border border-border px-2 py-1 text-[11px] text-muted-foreground">
                  {t("no_production")}
                </span>
              )}
            </div>
            <div className="flex flex-wrap gap-1">
              {MLOPS_MODELS.map((model) => (
                <Button
                  key={model.id}
                  type="button"
                  size="sm"
                  variant={selectedModel === model.id ? "default" : "outline"}
                  className="h-7 px-2 text-xs"
                  onClick={() => setSelectedModel(model.id)}
                >
                  {t(model.tKey ?? model.label)}
                </Button>
              ))}
            </div>
          </div>

          <div className="px-1 py-1">
            {versions.length === 0 ? (
              <p className="px-2 py-4 text-sm text-muted-foreground">
                {t("no_versions")}
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[720px] text-left text-xs">
                  <thead>
                    <tr className="border-b text-muted-foreground">
                      <th className="px-2 py-1.5 font-medium">{t("version")}</th>
                      <th className="px-2 py-1.5 font-medium">{t("stage")}</th>
                      <th className="px-2 py-1.5 font-medium">
                        {modelInfo
                          ? t(modelInfo.tMetricKey ?? modelInfo.metricLabel)
                          : t("metric")}
                      </th>
                      <th className="px-2 py-1.5 font-medium">{t("run")}</th>
                      <th className="px-2 py-1.5 font-medium">{t("created")}</th>
                      <th className="px-2 py-1.5 font-medium">{t("promoted")}</th>
                      <th className="px-2 py-1.5 font-medium">{t("actions")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {versions.map((record) => {
                      const metricKey = modelInfo?.metricKey ?? "";
                      const promoteStagingKey = `${record.model_name}:${record.version}:staging`;
                      const promoteProductionKey = `${record.model_name}:${record.version}:production`;
                      return (
                        <tr
                          key={`${record.model_name}-${record.version}`}
                          className="border-b border-border/50 last:border-0"
                        >
                          <td className="px-2 py-2 align-top font-medium">
                            v{record.version}
                          </td>
                          <td className="px-2 py-2 align-top">
                            <StageBadge stage={record.stage} />
                          </td>
                          <td className="px-2 py-2 align-top font-mono">
                            {formatMetric(record.metrics_summary[metricKey])}
                          </td>
                          <td className="px-2 py-2 align-top font-mono">
                            {record.run_id.slice(0, 12)}…
                          </td>
                          <td className="px-2 py-2 align-top whitespace-nowrap">
                            {formatTimestamp(record.created_at)}
                          </td>
                          <td className="px-2 py-2 align-top">
                            <p className="whitespace-nowrap">
                              {formatTimestamp(record.promoted_at)}
                            </p>
                            {record.promoted_by ? (
                              <p className="text-[10px] text-muted-foreground">
                                {t("promoted_by", { name: record.promoted_by })}
                              </p>
                            ) : null}
                          </td>
                          <td className="px-2 py-2 align-top">
                            {isAdmin ? (
                              <div className="flex flex-wrap gap-1">
                                {MLOPS_STAGES.filter(
                                  (stage) =>
                                    stage === "staging" || stage === "production",
                                ).map((stage) => (
                                  <Button
                                    key={stage}
                                    type="button"
                                    size="sm"
                                    variant="outline"
                                    className="h-7 px-2 text-xs"
                                    disabled={
                                      record.stage === stage ||
                                      promotingKey !== null
                                    }
                                    onClick={() =>
                                      void handlePromote(
                                        record.model_name,
                                        record.version,
                                        stage,
                                      )
                                    }
                                  >
                                    {promotingKey ===
                                    (stage === "staging"
                                      ? promoteStagingKey
                                      : promoteProductionKey) ? (
                                      <LoaderCircle className="size-3 animate-spin" />
                                    ) : (
                                      <ArrowUpCircle className="size-3" />
                                    )}
                                    {t(stage)}
                                  </Button>
                                ))}
                              </div>
                            ) : (
                              <span className="text-muted-foreground">—</span>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </section>
      </div>
    </div>
  );
}
