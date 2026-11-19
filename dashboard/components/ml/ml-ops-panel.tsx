"use client";

import { useCallback, useMemo, useState } from "react";
import Link from "next/link";
import {
  ArrowUpCircle,
  CircleAlert,
  FlaskConical,
  GitBranch,
  Layers,
  LoaderCircle,
  RefreshCw,
  Search,
} from "lucide-react";
import { useTranslations } from "next-intl";

import { MlOpsRunDetail } from "@/components/ml/ml-ops-run-detail";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { buttonVariants } from "@/components/ui/button-variants";
import { Input } from "@/components/ui/input";
import { PageHeader } from "@/components/page-header";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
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

const RUN_METRIC_COLUMNS = ["best_val_rmse", "val_accuracy", "val_f1"] as const;

type RunsSortKey =
  | "created_at"
  | "run_name"
  | "status"
  | (typeof RUN_METRIC_COLUMNS)[number];

function compareRuns(
  a: MlRun,
  b: MlRun,
  key: RunsSortKey,
  direction: "asc" | "desc",
): number {
  const sign = direction === "asc" ? 1 : -1;
  if (key === "created_at") {
    const left = new Date(a.created_at).getTime();
    const right = new Date(b.created_at).getTime();
    return sign * (left - right);
  }
  if (key === "run_name") {
    const left = (a.run_name ?? a.id).toLowerCase();
    const right = (b.run_name ?? b.id).toLowerCase();
    return sign * left.localeCompare(right);
  }
  if (key === "status") {
    return sign * a.status.localeCompare(b.status);
  }
  const left = a.metrics?.[key];
  const right = b.metrics?.[key];
  if (left == null && right == null) {
    return 0;
  }
  if (left == null) {
    return sign;
  }
  if (right == null) {
    return -sign;
  }
  return sign * (Number(left) - Number(right));
}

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

function runStatusClass(status: string): string {
  switch (status) {
    case "finished":
      return "text-emerald-700 dark:text-emerald-400";
    case "failed":
      return "text-red-700 dark:text-red-400";
    case "running":
      return "text-amber-700 dark:text-amber-300";
    default:
      return "text-muted-foreground";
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

async function fetchRunDetail(runId: string): Promise<MlRun> {
  const response = await fetch(
    `/api/backend/api/ml/ops/runs/${encodeURIComponent(runId)}`,
    { cache: "no-store" },
  );
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Failed to load run (${response.status})`);
  }
  return (await response.json()) as MlRun;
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
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null);
  const [compareRunId, setCompareRunId] = useState<string | null>(null);
  const [selectedRunDetail, setSelectedRunDetail] = useState<MlRun | null>(null);
  const [compareRunDetail, setCompareRunDetail] = useState<MlRun | null>(null);
  const [selectedModel, setSelectedModel] = useState(MLOPS_MODELS[0]?.id ?? "");
  const [error, setError] = useState<string | null>(null);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [promotingKey, setPromotingKey] = useState<string | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [sortKey, setSortKey] = useState<RunsSortKey>("created_at");
  const [sortDirection, setSortDirection] = useState<"asc" | "desc">("desc");

  const modelInfo = useMemo(
    () => MLOPS_MODELS.find((model) => model.id === selectedModel),
    [selectedModel],
  );

  const versions = useMemo(
    () => registry[selectedModel] ?? [],
    [registry, selectedModel],
  );

  const productionVersion = useMemo(
    () => versions.find((version) => version.stage === "production"),
    [versions],
  );

  const experimentRunCounts = useMemo(() => {
    const counts: Record<string, number> = { all: runs.length };
    for (const experiment of MLOPS_EXPERIMENTS) {
      counts[experiment.id] = runs.filter(
        (run) => run.experiment_name === experiment.id,
      ).length;
    }
    return counts;
  }, [runs]);

  const filteredRuns = useMemo(() => {
    let list = runs;
    if (experimentFilter !== "all") {
      list = list.filter((run) => run.experiment_name === experimentFilter);
    }
    const query = searchQuery.trim().toLowerCase();
    if (query) {
      list = list.filter((run) => {
        const haystack = [
          run.run_name,
          run.id,
          run.experiment_name,
          run.status,
          ...Object.keys(run.metrics ?? {}),
        ]
          .filter(Boolean)
          .join(" ")
          .toLowerCase();
        return haystack.includes(query);
      });
    }
    return [...list].sort((a, b) => compareRuns(a, b, sortKey, sortDirection));
  }, [experimentFilter, runs, searchQuery, sortDirection, sortKey]);

  const toggleSort = useCallback((key: RunsSortKey) => {
    setSortKey((current) => {
      if (current === key) {
        setSortDirection((dir) => (dir === "asc" ? "desc" : "asc"));
        return current;
      }
      setSortDirection(key === "created_at" ? "desc" : "asc");
      return key;
    });
  }, []);

  const loadRunSelection = useCallback(async (runId: string | null, compareId: string | null) => {
    if (!runId) {
      setSelectedRunDetail(null);
      setCompareRunDetail(null);
      return;
    }
    setLoadingDetail(true);
    try {
      const [primary, baseline] = await Promise.all([
        fetchRunDetail(runId),
        compareId ? fetchRunDetail(compareId) : Promise.resolve(null),
      ]);
      setSelectedRunDetail(primary);
      setCompareRunDetail(baseline);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : t("load_run_failed"));
    } finally {
      setLoadingDetail(false);
    }
  }, [t]);

  const refreshAll = useCallback(async () => {
    setIsRefreshing(true);
    setError(null);
    try {
      const [nextRuns, ...registryLists] = await Promise.all([
        fetchRuns(),
        ...MLOPS_MODELS.map((model) => fetchVersions(model.id)),
      ]);
      setRuns(nextRuns);
      const nextRegistry: RegistryState = {};
      MLOPS_MODELS.forEach((model, index) => {
        nextRegistry[model.id] = registryLists[index] ?? [];
      });
      setRegistry(nextRegistry);
      if (selectedRunId) {
        await loadRunSelection(selectedRunId, compareRunId);
      }
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : t("refresh_failed"));
    } finally {
      setIsRefreshing(false);
    }
  }, [compareRunId, loadRunSelection, selectedRunId, t]);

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
    setSelectedRunId(null);
    setCompareRunId(null);
    setSelectedRunDetail(null);
    setCompareRunDetail(null);
  };

  const toggleRunSelect = (run: MlRun) => {
    if (selectedRunId === run.id) {
      setSelectedRunId(null);
      setCompareRunId(null);
      void loadRunSelection(null, null);
      return;
    }
    if (compareRunId === run.id) {
      setCompareRunId(null);
      void loadRunSelection(selectedRunId, null);
      return;
    }
    if (!selectedRunId) {
      setSelectedRunId(run.id);
      void loadRunSelection(run.id, null);
      return;
    }
    setCompareRunId(run.id);
    void loadRunSelection(selectedRunId, run.id);
  };

  const sortIndicator = (key: RunsSortKey) => {
    if (sortKey !== key) {
      return null;
    }
    return sortDirection === "asc" ? " ↑" : " ↓";
  };

  const activeExperimentTitle = useMemo(() => {
    if (experimentFilter === "all") {
      return t("filter_all");
    }
    const match = MLOPS_EXPERIMENTS.find((exp) => exp.id === experimentFilter);
    return match ? t(match.tKey) : experimentFilter;
  }, [experimentFilter, t]);

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-4">
      <PageHeader
        icon={GitBranch}
        title={t("page_title")}
        description={`${t("ops_page_desc")} · UI v2`}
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

      <Tabs defaultValue="experiments" className="flex min-h-0 flex-1 flex-col gap-3">
        <TabsList className="w-fit">
          <TabsTrigger value="experiments" className="gap-1.5">
            <FlaskConical className="size-3.5" />
            {t("tab_experiments")}
          </TabsTrigger>
          <TabsTrigger value="models" className="gap-1.5">
            <Layers className="size-3.5" />
            {t("tab_models")}
          </TabsTrigger>
        </TabsList>

        <TabsContent
          value="experiments"
          className="mt-0 min-h-0 flex-1 data-[state=inactive]:hidden"
        >
          <div className="grid min-h-[calc(100dvh-12rem)] gap-3 lg:grid-cols-[200px_minmax(0,1fr)] xl:grid-cols-[212px_minmax(0,1fr)_minmax(300px,380px)]">
            <aside className="border border-border bg-card shadow-sm">
              <div className="border-b border-border/70 px-3 py-2">
                <p className="text-xs font-medium text-muted-foreground">
                  {t("experiments_sidebar")}
                </p>
              </div>
              <nav className="flex flex-col p-1">
                <button
                  type="button"
                  onClick={() => applyExperimentFilter("all")}
                  className={cn(
                    "flex items-center justify-between rounded-md px-2 py-1.5 text-left text-xs",
                    experimentFilter === "all"
                      ? "bg-primary/10 font-medium text-primary"
                      : "hover:bg-muted/60",
                  )}
                >
                  <span>{t("filter_all")}</span>
                  <span className="text-muted-foreground">
                    {experimentRunCounts.all}
                  </span>
                </button>
                {MLOPS_EXPERIMENTS.map((experiment) => (
                  <button
                    key={experiment.id}
                    type="button"
                    onClick={() => applyExperimentFilter(experiment.id)}
                    className={cn(
                      "flex items-center justify-between rounded-md px-2 py-1.5 text-left text-xs",
                      experimentFilter === experiment.id
                        ? "bg-primary/10 font-medium text-primary"
                        : "hover:bg-muted/60",
                    )}
                  >
                    <span>{t(experiment.tKey)}</span>
                    <span className="text-muted-foreground">
                      {experimentRunCounts[experiment.id] ?? 0}
                    </span>
                  </button>
                ))}
              </nav>
            </aside>

            <section className="flex min-h-0 min-w-0 flex-col border border-border bg-card shadow-sm">
              <div className="border-b border-primary/20 bg-primary/5 px-3 py-2.5">
                <p className="text-[10px] font-medium uppercase tracking-wide text-primary/80">
                  {t("experiment")}
                </p>
                <h2 className="text-base font-semibold tracking-tight">
                  {activeExperimentTitle}
                </h2>
                <p className="text-[11px] text-muted-foreground">
                  {filteredRuns.length} {t("runs_title").toLowerCase()}
                </p>
              </div>
              {compareRunId ? (
                <div className="border-b border-amber-500/30 bg-amber-500/10 px-3 py-1.5 text-[11px] text-amber-950 dark:text-amber-100">
                  {t("runs_table_hint")}
                </div>
              ) : null}
                <div className="flex flex-col gap-2 border-b border-border/70 px-3 py-2 sm:flex-row sm:items-center sm:justify-between">
                  <div className="sr-only">
                    <h3>{t("runs_title")}</h3>
                  </div>
                  <div className="relative w-full sm:max-w-xs">
                    <Search className="pointer-events-none absolute left-2 top-2 size-3.5 text-muted-foreground" />
                    <Input
                      className="h-8 pl-7 text-xs"
                      placeholder={t("search_runs")}
                      value={searchQuery}
                      onChange={(event) => setSearchQuery(event.target.value)}
                    />
                  </div>
                </div>
                <div className="min-h-0 flex-1 overflow-auto">
                  {filteredRuns.length === 0 ? (
                    <p className="px-3 py-6 text-sm text-muted-foreground">
                      {t("no_runs")}{" "}
                      <Link href="/ml" className="underline-offset-4 hover:underline">
                        {t("train_hint_link")}
                      </Link>
                    </p>
                  ) : (
                    <table className="w-full min-w-[880px] text-left text-xs">
                      <thead>
                        <tr className="border-b bg-muted/30 text-muted-foreground">
                          <th className="w-8 px-2 py-1.5" />
                          <th className="px-2 py-1.5 font-medium">
                            <button
                              type="button"
                              className="hover:text-foreground"
                              onClick={() => toggleSort("run_name")}
                            >
                              {t("run")}
                              {sortIndicator("run_name")}
                            </button>
                          </th>
                          <th className="px-2 py-1.5 font-medium">
                            <button
                              type="button"
                              className="hover:text-foreground"
                              onClick={() => toggleSort("status")}
                            >
                              {t("status")}
                              {sortIndicator("status")}
                            </button>
                          </th>
                          <th className="px-2 py-1.5 font-medium">
                            <button
                              type="button"
                              className="hover:text-foreground"
                              onClick={() => toggleSort("created_at")}
                            >
                              {t("created")}
                              {sortIndicator("created_at")}
                            </button>
                          </th>
                          {RUN_METRIC_COLUMNS.map((key) => (
                            <th key={key} className="px-2 py-1.5 font-medium font-mono">
                              <button
                                type="button"
                                className="hover:text-foreground"
                                onClick={() => toggleSort(key)}
                              >
                                {key}
                                {sortIndicator(key)}
                              </button>
                            </th>
                          ))}
                          <th className="px-2 py-1.5 font-medium">{t("git")}</th>
                        </tr>
                      </thead>
                      <tbody>
                        {filteredRuns.map((run) => {
                          const isPrimary = selectedRunId === run.id;
                          const isCompare = compareRunId === run.id;
                          return (
                            <tr
                              key={run.id}
                              onClick={() => toggleRunSelect(run)}
                              className={cn(
                                "cursor-pointer border-b border-border/50 last:border-0 hover:bg-muted/40",
                                isPrimary && "bg-primary/5",
                                isCompare && "bg-amber-500/5",
                              )}
                            >
                              <td className="px-2 py-2 align-top">
                                <span
                                  className={cn(
                                    "inline-block size-2 rounded-full",
                                    isPrimary
                                      ? "bg-primary"
                                      : isCompare
                                        ? "bg-amber-500"
                                        : "bg-transparent",
                                  )}
                                />
                              </td>
                              <td className="px-2 py-2 align-top">
                                <p className="font-medium">{run.run_name ?? run.id.slice(0, 8)}</p>
                                <p className="font-mono text-[10px] text-muted-foreground">
                                  {run.id.slice(0, 12)}…
                                </p>
                              </td>
                              <td className={cn("px-2 py-2 align-top capitalize", runStatusClass(run.status))}>
                                {run.status}
                              </td>
                              <td className="px-2 py-2 align-top whitespace-nowrap">
                                {formatTimestamp(run.created_at)}
                              </td>
                              {RUN_METRIC_COLUMNS.map((key) => (
                                <td key={key} className="px-2 py-2 align-top font-mono">
                                  {formatMetric(run.metrics?.[key])}
                                </td>
                              ))}
                              <td className="px-2 py-2 align-top font-mono">
                                {run.tags.git_commit?.slice(0, 8) ?? "—"}
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  )}
                </div>
            </section>

            <aside className="relative hidden min-h-0 flex-col xl:flex">
              <p className="mb-1 text-[10px] font-medium uppercase tracking-wide text-muted-foreground">
                {t("run_inspector")}
              </p>
              {loadingDetail ? (
                <div className="absolute inset-0 z-10 flex items-center justify-center bg-background/60">
                  <LoaderCircle className="size-6 animate-spin text-muted-foreground" />
                </div>
              ) : null}
              <MlOpsRunDetail
                className="min-h-0 flex-1"
                run={selectedRunDetail}
                compareRun={compareRunDetail}
              />
            </aside>
          </div>

          <div className="relative mt-3 xl:hidden">
            {loadingDetail ? (
              <div className="absolute inset-0 z-10 flex items-center justify-center bg-background/60">
                <LoaderCircle className="size-6 animate-spin text-muted-foreground" />
              </div>
            ) : null}
            <MlOpsRunDetail run={selectedRunDetail} compareRun={compareRunDetail} />
          </div>
        </TabsContent>

        <TabsContent value="models" className="space-y-4">
          <section className="border border-border/70 bg-card">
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
        </TabsContent>
      </Tabs>
    </div>
  );
}