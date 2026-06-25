"use client";

import Link from "next/link";
import { useCallback, useMemo, useState } from "react";
import {
  ArrowUpCircle,
  CircleAlert,
  GitBranch,
  Layers,
  LoaderCircle,
  RefreshCw,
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
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { roleLabel, userHasMinRole } from "@/lib/api-test-roles";
import { MLOPS_EXPERIMENTS, MLOPS_MODELS, MLOPS_STAGES } from "@/lib/ml-ops";
import { LINK_HIGHLIGHT } from "@/lib/theme-highlights";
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
      return "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300";
    case "staging":
      return "bg-amber-500/15 text-amber-800 dark:text-amber-200";
    case "archived":
      return "bg-muted text-muted-foreground";
    default:
      return "bg-slate-500/10 text-slate-700 dark:text-slate-300";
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
  return (
    <span
      className={cn(
        "inline-flex rounded-full px-2 py-0.5 text-xs font-medium capitalize",
        stageBadgeClass(stage),
      )}
    >
      {stage}
    </span>
  );
}

export function MlOpsPanel({
  initialRuns,
  initialRegistry,
  userRoles,
}: MlOpsPanelProps) {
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
      setError(exc instanceof Error ? exc.message : "Refresh failed");
    } finally {
      setIsRefreshing(false);
    }
  }, [experimentFilter]);

  const handlePromote = useCallback(
    async (modelName: string, version: number, stage: string) => {
      const key = `${modelName}:${version}:${stage}`;
      setPromotingKey(key);
      setError(null);
      try {
        await promoteVersion(modelName, version, stage);
        const updated = await fetchVersions(modelName);
        setRegistry((current) => ({ ...current, [modelName]: updated }));
      } catch (exc) {
        setError(exc instanceof Error ? exc.message : "Promotion failed");
      } finally {
        setPromotingKey(null);
      }
    },
    [],
  );

  return (
    <div className="space-y-6">
      <section className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div className="space-y-2">
          <div className="flex items-center gap-2">
            <GitBranch className="size-5 text-primary" />
            <h1 className="page-title-accent text-3xl font-semibold tracking-tight">MLOps</h1>
          </div>
          <p className="max-w-2xl text-muted-foreground">
            Experiment tracking, model registry versions, and controlled promotion
            to staging or production. Registry data lives under{" "}
            <code className="rounded bg-muted px-1 py-0.5 text-xs">.geotwin/ml/</code>.
          </p>
          <p className="text-sm text-muted-foreground">
            View access: {roleLabel("authenticated")}
            {isAdmin ? " · promotion requires admin" : " · promotion requires admin"}
          </p>
        </div>
        <Button
          type="button"
          variant="outline"
          onClick={() => void refreshAll()}
          disabled={isRefreshing || promotingKey !== null}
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
          <AlertTitle>Operation failed</AlertTitle>
          <AlertDescription className="whitespace-pre-wrap">{error}</AlertDescription>
        </Alert>
      ) : null}

      <Card className="border-border/70">
        <CardContent className="flex flex-wrap items-center gap-x-4 gap-y-2 py-4 text-sm text-muted-foreground">
          <span>
            Train models from{" "}
            <Link
              href="/ml"
              className={LINK_HIGHLIGHT}
            >
              ML jobs
            </Link>
            ; runs and versions appear here automatically.
          </span>
        </CardContent>
      </Card>

      <Tabs defaultValue="runs" className="space-y-4">
        <TabsList>
          <TabsTrigger value="runs">Experiment runs</TabsTrigger>
          <TabsTrigger value="registry">Model registry</TabsTrigger>
        </TabsList>

        <TabsContent value="runs" className="space-y-4">
          <Card className="border-border/70">
            <CardHeader className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <CardTitle>Runs</CardTitle>
                <CardDescription>
                  Params, metrics, and lineage captured during training
                </CardDescription>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button
                  type="button"
                  size="sm"
                  variant={experimentFilter === "all" ? "default" : "outline"}
                  onClick={() => {
                    setExperimentFilter("all");
                    void fetchRuns().then(setRuns).catch((exc) => {
                      setError(exc instanceof Error ? exc.message : "Failed to load runs");
                    });
                  }}
                >
                  All
                </Button>
                {MLOPS_EXPERIMENTS.map((experiment) => (
                  <Button
                    key={experiment.id}
                    type="button"
                    size="sm"
                    variant={
                      experimentFilter === experiment.id ? "default" : "outline"
                    }
                    onClick={() => {
                      setExperimentFilter(experiment.id);
                      void fetchRuns(experiment.id)
                        .then(setRuns)
                        .catch((exc) => {
                          setError(
                            exc instanceof Error ? exc.message : "Failed to load runs",
                          );
                        });
                    }}
                  >
                    {experiment.label}
                  </Button>
                ))}
              </div>
            </CardHeader>
            <CardContent>
              {runs.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  No runs recorded yet. Train an LSTM or Random Forest model to create
                  the first run.
                </p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[720px] text-left text-sm">
                    <thead>
                      <tr className="border-b text-muted-foreground">
                        <th className="py-2 pr-3 font-medium">Run</th>
                        <th className="py-2 pr-3 font-medium">Experiment</th>
                        <th className="py-2 pr-3 font-medium">Status</th>
                        <th className="py-2 pr-3 font-medium">Created</th>
                        <th className="py-2 pr-3 font-medium">Git</th>
                        <th className="py-2 font-medium">Run ID</th>
                      </tr>
                    </thead>
                    <tbody>
                      {runs.map((run) => (
                        <tr key={run.id} className="border-b border-border/60 last:border-0">
                          <td className="py-3 pr-3 align-top">
                            <p className="font-medium">{run.run_name ?? "—"}</p>
                            {run.parent_run_id ? (
                              <p className="text-xs text-muted-foreground">
                                parent {run.parent_run_id.slice(0, 8)}…
                              </p>
                            ) : null}
                          </td>
                          <td className="py-3 pr-3 align-top">{run.experiment_name}</td>
                          <td className="py-3 pr-3 align-top capitalize">{run.status}</td>
                          <td className="py-3 pr-3 align-top whitespace-nowrap">
                            {formatTimestamp(run.created_at)}
                          </td>
                          <td className="py-3 pr-3 align-top font-mono text-xs">
                            {run.tags.git_commit?.slice(0, 8) ?? "—"}
                          </td>
                          <td className="py-3 align-top font-mono text-xs">{run.id}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="registry" className="space-y-4">
          <div className="flex flex-wrap gap-2">
            {MLOPS_MODELS.map((model) => (
              <Button
                key={model.id}
                type="button"
                size="sm"
                variant={selectedModel === model.id ? "default" : "outline"}
                onClick={() => setSelectedModel(model.id)}
              >
                {model.label}
              </Button>
            ))}
          </div>

          <Card className="border-border/70">
            <CardHeader>
              <div className="flex items-center gap-2">
                <Layers className="size-4 text-primary" />
                <CardTitle>{modelInfo?.label ?? selectedModel}</CardTitle>
              </div>
              <CardDescription>{modelInfo?.description}</CardDescription>
            </CardHeader>
            <CardContent>
              {versions.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  No registered versions for this model yet.
                </p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[800px] text-left text-sm">
                    <thead>
                      <tr className="border-b text-muted-foreground">
                        <th className="py-2 pr-3 font-medium">Version</th>
                        <th className="py-2 pr-3 font-medium">Stage</th>
                        <th className="py-2 pr-3 font-medium">
                          {modelInfo?.metricLabel ?? "Metric"}
                        </th>
                        <th className="py-2 pr-3 font-medium">Run</th>
                        <th className="py-2 pr-3 font-medium">Created</th>
                        <th className="py-2 pr-3 font-medium">Promoted</th>
                        <th className="py-2 font-medium">Actions</th>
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
                            className="border-b border-border/60 last:border-0"
                          >
                            <td className="py-3 pr-3 align-top font-medium">
                              v{record.version}
                            </td>
                            <td className="py-3 pr-3 align-top">
                              <StageBadge stage={record.stage} />
                            </td>
                            <td className="py-3 pr-3 align-top font-mono text-xs">
                              {formatMetric(record.metrics_summary[metricKey])}
                            </td>
                            <td className="py-3 pr-3 align-top font-mono text-xs">
                              {record.run_id.slice(0, 12)}…
                            </td>
                            <td className="py-3 pr-3 align-top whitespace-nowrap">
                              {formatTimestamp(record.created_at)}
                            </td>
                            <td className="py-3 pr-3 align-top">
                              <p className="whitespace-nowrap">
                                {formatTimestamp(record.promoted_at)}
                              </p>
                              {record.promoted_by ? (
                                <p className="text-xs text-muted-foreground">
                                  by {record.promoted_by}
                                </p>
                              ) : null}
                            </td>
                            <td className="py-3 align-top">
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
                                      {stage}
                                    </Button>
                                  ))}
                                </div>
                              ) : (
                                <span className="text-xs text-muted-foreground">—</span>
                              )}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
