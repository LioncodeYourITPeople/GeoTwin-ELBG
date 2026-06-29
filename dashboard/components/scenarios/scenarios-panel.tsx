"use client";

import { useCallback, useMemo, useState } from "react";
import {
  GitCompare,
  LoaderCircle,
  Map as MapIcon,
  Play,
  Plus,
  RefreshCw,
  Trash2,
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
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { SensitivityPanel } from "@/components/scenarios/sensitivity-panel";
import { roleLabel } from "@/lib/api-test-roles";
import {
  DEFAULT_INTERVENTION,
  DEFAULT_SCENARIO_DESCRIPTION,
  DEFAULT_SCENARIO_NAME,
  FORECAST_HORIZONS,
  PILOT_CASES,
  defaultParamValues,
  parseInterventionParams,
} from "@/lib/scenarios";
import type {
  ImpactSummary,
  InterventionType,
  ScenarioCompareResponse,
  ScenarioRun,
  ScenarioRunDetail,
  ScenarioRunListResponse,
  ScenarioRunRequest,
} from "@/lib/scenario-types";
import { cn } from "@/lib/utils";

type InterventionDraft = {
  key: string;
  type: string;
  allPilots: boolean;
  pilot_cases: string[];
  params: Record<string, string>;
};

type ScenariosPanelProps = {
  initialInterventions: InterventionType[];
  initialRuns: ScenarioRun[];
};

function formatTimestamp(value: string | null | undefined): string {
  if (!value) {
    return "—";
  }
  return new Date(value).toLocaleString();
}

function formatDelta(value: number | null | undefined, suffix = ""): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return "—";
  }
  const sign = value > 0 ? "+" : "";
  return `${sign}${value.toFixed(2)}${suffix}`;
}

function trendClass(trend: string): string {
  switch (trend) {
    case "improved":
      return "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300";
    case "worsened":
      return "bg-red-500/15 text-red-700 dark:text-red-300";
    default:
      return "bg-muted text-muted-foreground";
  }
}

function statusClass(status: string): string {
  switch (status) {
    case "success":
      return "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300";
    case "partial":
      return "bg-amber-500/15 text-amber-800 dark:text-amber-200";
    case "failed":
      return "bg-red-500/15 text-red-700 dark:text-red-300";
    default:
      return "bg-muted text-muted-foreground";
  }
}

function createDraft(
  interventionTypes: InterventionType[],
  type: string,
): InterventionDraft {
  const meta = interventionTypes.find((item) => item.type === type);
  return {
    key: crypto.randomUUID(),
    type,
    allPilots: true,
    pilot_cases: [...PILOT_CASES],
    params: meta ? defaultParamValues(meta.params) : {},
  };
}

async function fetchRuns(): Promise<ScenarioRun[]> {
  const response = await fetch("/api/backend/api/ml/scenarios/runs", {
    cache: "no-store",
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Failed to load runs (${response.status})`);
  }
  const payload = (await response.json()) as ScenarioRunListResponse;
  return payload.runs;
}

async function fetchRunDetail(runId: string): Promise<ScenarioRunDetail> {
  const response = await fetch(
    `/api/backend/api/ml/scenarios/runs/${encodeURIComponent(runId)}`,
    { cache: "no-store" },
  );
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Failed to load run (${response.status})`);
  }
  return (await response.json()) as ScenarioRunDetail;
}

async function runScenario(request: ScenarioRunRequest): Promise<ScenarioRun> {
  const response = await fetch("/api/backend/api/ml/scenarios/run", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
    cache: "no-store",
  });
  const raw = await response.text();
  if (!response.ok) {
    let message = raw;
    try {
      const parsed = JSON.parse(raw) as { detail?: string };
      message = parsed.detail ?? raw;
    } catch {
      // keep raw
    }
    throw new Error(message || `Scenario run failed (${response.status})`);
  }
  return JSON.parse(raw) as ScenarioRun;
}

async function compareRuns(
  baselineRunId: string,
  scenarioRunIds: string[],
): Promise<ScenarioCompareResponse> {
  const response = await fetch("/api/backend/api/ml/scenarios/compare", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      baseline_run_id: baselineRunId,
      scenario_run_ids: scenarioRunIds,
    }),
    cache: "no-store",
  });
  const raw = await response.text();
  if (!response.ok) {
    let message = raw;
    try {
      const parsed = JSON.parse(raw) as { detail?: string };
      message = parsed.detail ?? raw;
    } catch {
      // keep raw
    }
    throw new Error(message || `Compare failed (${response.status})`);
  }
  return JSON.parse(raw) as ScenarioCompareResponse;
}

function ImpactsTable({ impacts }: { impacts: ImpactSummary[] }) {
  if (impacts.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">No impact rows returned.</p>
    );
  }

  return (
    <div className="overflow-x-auto rounded-lg border border-border/70">
      <table className="w-full min-w-[720px] text-left text-sm">
        <thead className="bg-muted/40 text-xs uppercase tracking-wide text-muted-foreground">
          <tr>
            <th className="px-3 py-2">Pilot</th>
            <th className="px-3 py-2">Horizon</th>
            <th className="px-3 py-2">Δ PM2.5</th>
            <th className="px-3 py-2">Δ NO2</th>
            <th className="px-3 py-2">Risk</th>
            <th className="px-3 py-2">Trend</th>
          </tr>
        </thead>
        <tbody>
          {impacts.map((impact) => (
            <tr key={`${impact.pilot_case}-${impact.horizon_hours}`} className="border-t border-border/50">
              <td className="px-3 py-2 font-medium">{impact.pilot_case}</td>
              <td className="px-3 py-2">{impact.horizon_hours}h</td>
              <td className="px-3 py-2 font-mono text-xs">
                {formatDelta(impact.delta_pm25)}
                {impact.delta_pm25_pct !== null ? (
                  <span className="ml-1 text-muted-foreground">
                    ({formatDelta(impact.delta_pm25_pct, "%")})
                  </span>
                ) : null}
              </td>
              <td className="px-3 py-2 font-mono text-xs">
                {formatDelta(impact.delta_no2)}
              </td>
              <td className="px-3 py-2 text-xs">
                {impact.baseline_risk_level ?? "—"} → {impact.scenario_risk_level ?? "—"}
              </td>
              <td className="px-3 py-2">
                <span
                  className={cn(
                    "inline-flex rounded-full px-2 py-0.5 text-xs font-medium capitalize",
                    trendClass(impact.trend),
                  )}
                >
                  {impact.trend}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function ScenariosPanel({
  initialInterventions,
  initialRuns,
}: ScenariosPanelProps) {
  const interventionTypes = initialInterventions;
  const defaultType = interventionTypes[0]?.type ?? DEFAULT_INTERVENTION.type;

  const [runs, setRuns] = useState(initialRuns);
  const [scenarioName, setScenarioName] = useState(DEFAULT_SCENARIO_NAME);
  const [scenarioDescription, setScenarioDescription] = useState(
    DEFAULT_SCENARIO_DESCRIPTION,
  );
  const [selectedPilots, setSelectedPilots] = useState<string[]>([...PILOT_CASES]);
  const [drafts, setDrafts] = useState<InterventionDraft[]>(() => [
    createDraft(interventionTypes, defaultType),
  ]);
  const [lastResult, setLastResult] = useState<ScenarioRun | null>(null);
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null);
  const [selectedRunDetail, setSelectedRunDetail] = useState<ScenarioRunDetail | null>(null);
  const [baselineRunId, setBaselineRunId] = useState("");
  const [compareRunIds, setCompareRunIds] = useState<string[]>([]);
  const [comparison, setComparison] = useState<ScenarioCompareResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isRunning, setIsRunning] = useState(false);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [isComparing, setIsComparing] = useState(false);

  const interventionByType = useMemo(() => {
    const map = new Map<string, InterventionType>();
    for (const item of interventionTypes) {
      map.set(item.type, item);
    }
    return map;
  }, [interventionTypes]);

  const refreshRuns = useCallback(async () => {
    setIsRefreshing(true);
    setError(null);
    try {
      const nextRuns = await fetchRuns();
      setRuns(nextRuns);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Refresh failed");
    } finally {
      setIsRefreshing(false);
    }
  }, []);

  const loadRunDetail = useCallback(async (runId: string) => {
    setError(null);
    setSelectedRunId(runId);
    try {
      const detail = await fetchRunDetail(runId);
      setSelectedRunDetail(detail);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Failed to load run detail");
      setSelectedRunDetail(null);
    }
  }, []);

  const buildRequest = useCallback((): ScenarioRunRequest => {
    const interventions = drafts.map((draft) => {
      const meta = interventionByType.get(draft.type);
      const params = meta
        ? parseInterventionParams(meta.params, draft.params)
        : {};
      return {
        type: draft.type,
        pilot_cases: draft.allPilots ? null : draft.pilot_cases,
        params,
      };
    });

    return {
      scenario: {
        name: scenarioName.trim(),
        description: scenarioDescription.trim(),
        interventions,
      },
      pilot_cases: selectedPilots,
      forecast_horizons_hours: [...FORECAST_HORIZONS],
    };
  }, [
    drafts,
    interventionByType,
    scenarioDescription,
    scenarioName,
    selectedPilots,
  ]);

  const handleRun = useCallback(async () => {
    if (!scenarioName.trim()) {
      setError("Scenario name is required.");
      return;
    }
    if (drafts.length === 0) {
      setError("Add at least one intervention.");
      return;
    }
    if (selectedPilots.length === 0) {
      setError("Select at least one pilot case.");
      return;
    }

    setIsRunning(true);
    setError(null);
    try {
      const result = await runScenario(buildRequest());
      setLastResult(result);
      setRuns((current) => {
        const filtered = current.filter((run) => run.run_id !== result.run_id);
        return [result, ...filtered];
      });
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Scenario run failed");
    } finally {
      setIsRunning(false);
    }
  }, [buildRequest, drafts.length, scenarioName, selectedPilots.length]);

  const handleCompare = useCallback(async () => {
    if (!baselineRunId) {
      setError("Select a baseline run.");
      return;
    }
    if (compareRunIds.length === 0) {
      setError("Select at least one scenario run to compare.");
      return;
    }
    setIsComparing(true);
    setError(null);
    try {
      const result = await compareRuns(baselineRunId, compareRunIds);
      setComparison(result);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Compare failed");
    } finally {
      setIsComparing(false);
    }
  }, [baselineRunId, compareRunIds]);

  const toggleCompareRun = (runId: string) => {
    setCompareRunIds((current) =>
      current.includes(runId)
        ? current.filter((id) => id !== runId)
        : [...current, runId],
    );
  };

  return (
    <div className="space-y-6">
      <section className="space-y-2">
        <div className="flex items-center gap-3">
          <div className="flex size-10 items-center justify-center rounded-lg bg-sky-500/15 text-sky-700 dark:text-sky-300">
            <MapIcon className="size-5" />
          </div>
          <div>
            <h1 className="page-title-accent text-3xl font-semibold tracking-tight">
              Policy scenario explorer
            </h1>
            <p className="text-muted-foreground">
              Run what-if simulations and compare projected air-quality impacts.
              Access: {roleLabel("authenticated")}.
            </p>
          </div>
        </div>
        <p className="text-sm text-muted-foreground">
          Results are statistical estimates from Service 1 models (LSTM + risk
          scoring), not physics-based simulations.
        </p>
      </section>

      {error ? (
        <Alert variant="destructive">
          <AlertTitle>Request failed</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}

      <Tabs defaultValue="run" className="space-y-4">
        <TabsList>
          <TabsTrigger value="run">Run scenario</TabsTrigger>
          <TabsTrigger value="history">Run history</TabsTrigger>
          <TabsTrigger value="compare">Compare</TabsTrigger>
          <TabsTrigger value="sensitivity">Sensitivity</TabsTrigger>
        </TabsList>

        <TabsContent value="run" className="space-y-4">
          <div className="grid gap-4 lg:grid-cols-2">
            <Card className="border-border/70">
              <CardHeader>
                <CardTitle>Scenario definition</CardTitle>
                <CardDescription>
                  Configure policy interventions mapped to model covariates (OSM,
                  NDVI, satellite NO2).
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="space-y-2">
                  <Label htmlFor="scenario-name">Name</Label>
                  <Input
                    id="scenario-name"
                    value={scenarioName}
                    onChange={(event) => setScenarioName(event.target.value)}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="scenario-description">Description</Label>
                  <textarea
                    id="scenario-description"
                    className="min-h-20 w-full rounded-md border border-input bg-transparent px-3 py-2 text-sm shadow-xs outline-none focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50"
                    value={scenarioDescription}
                    onChange={(event) => setScenarioDescription(event.target.value)}
                  />
                </div>

                <div className="space-y-2">
                  <Label>Pilot cases</Label>
                  <div className="flex flex-wrap gap-3">
                    {PILOT_CASES.map((pilot) => (
                      <label key={pilot} className="flex items-center gap-2 text-sm">
                        <input
                          type="checkbox"
                          checked={selectedPilots.includes(pilot)}
                          onChange={(event) => {
                            setSelectedPilots((current) =>
                              event.target.checked
                                ? [...current, pilot]
                                : current.filter((item) => item !== pilot),
                            );
                          }}
                        />
                        {pilot}
                      </label>
                    ))}
                  </div>
                </div>

                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <Label>Interventions</Label>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() =>
                        setDrafts((current) => [
                          ...current,
                          createDraft(interventionTypes, defaultType),
                        ])
                      }
                    >
                      <Plus className="size-4" />
                      Add
                    </Button>
                  </div>

                  {drafts.map((draft, index) => {
                    const meta = interventionByType.get(draft.type);
                    return (
                      <div
                        key={draft.key}
                        className="space-y-3 rounded-lg border border-border/70 bg-muted/20 p-3"
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div className="flex-1 space-y-2">
                            <Label>Type</Label>
                            <select
                              className="h-9 w-full rounded-md border border-input bg-transparent px-3 text-sm"
                              value={draft.type}
                              onChange={(event) => {
                                const nextType = event.target.value;
                                const nextMeta = interventionByType.get(nextType);
                                setDrafts((current) =>
                                  current.map((item, itemIndex) =>
                                    itemIndex === index
                                      ? {
                                          ...item,
                                          type: nextType,
                                          params: nextMeta
                                            ? defaultParamValues(nextMeta.params)
                                            : {},
                                        }
                                      : item,
                                  ),
                                );
                              }}
                            >
                              {interventionTypes.map((item) => (
                                <option key={item.type} value={item.type}>
                                  {item.label}
                                </option>
                              ))}
                            </select>
                            {meta ? (
                              <p className="text-xs text-muted-foreground">
                                {meta.description}
                              </p>
                            ) : null}
                          </div>
                          <Button
                            type="button"
                            variant="ghost"
                            size="icon-sm"
                            disabled={drafts.length === 1}
                            onClick={() =>
                              setDrafts((current) =>
                                current.filter((item) => item.key !== draft.key),
                              )
                            }
                          >
                            <Trash2 className="size-4" />
                          </Button>
                        </div>

                        <label className="flex items-center gap-2 text-sm">
                          <input
                            type="checkbox"
                            checked={draft.allPilots}
                            onChange={(event) =>
                              setDrafts((current) =>
                                current.map((item, itemIndex) =>
                                  itemIndex === index
                                    ? { ...item, allPilots: event.target.checked }
                                    : item,
                                ),
                              )
                            }
                          />
                          Apply to all pilot cases
                        </label>

                        {!draft.allPilots ? (
                          <div className="flex flex-wrap gap-3">
                            {PILOT_CASES.map((pilot) => (
                              <label key={pilot} className="flex items-center gap-2 text-sm">
                                <input
                                  type="checkbox"
                                  checked={draft.pilot_cases.includes(pilot)}
                                  onChange={(event) =>
                                    setDrafts((current) =>
                                      current.map((item, itemIndex) => {
                                        if (itemIndex !== index) {
                                          return item;
                                        }
                                        const pilots = event.target.checked
                                          ? [...item.pilot_cases, pilot]
                                          : item.pilot_cases.filter(
                                              (value) => value !== pilot,
                                            );
                                        return { ...item, pilot_cases: pilots };
                                      }),
                                    )
                                  }
                                />
                                {pilot}
                              </label>
                            ))}
                          </div>
                        ) : null}

                        {meta
                          ? Object.entries(meta.params).map(([paramKey, schema]) => (
                              <div key={paramKey} className="space-y-1">
                                <Label htmlFor={`${draft.key}-${paramKey}`}>
                                  {paramKey}
                                  {schema.required ? " *" : ""}
                                </Label>
                                <Input
                                  id={`${draft.key}-${paramKey}`}
                                  value={draft.params[paramKey] ?? ""}
                                  placeholder={schema.description}
                                  onChange={(event) =>
                                    setDrafts((current) =>
                                      current.map((item, itemIndex) =>
                                        itemIndex === index
                                          ? {
                                              ...item,
                                              params: {
                                                ...item.params,
                                                [paramKey]: event.target.value,
                                              },
                                            }
                                          : item,
                                      ),
                                    )
                                  }
                                />
                                {schema.description ? (
                                  <p className="text-xs text-muted-foreground">
                                    {schema.description}
                                  </p>
                                ) : null}
                              </div>
                            ))
                          : null}
                      </div>
                    );
                  })}
                </div>

                <Button
                  type="button"
                  onClick={() => void handleRun()}
                  disabled={isRunning}
                >
                  {isRunning ? (
                    <LoaderCircle className="size-4 animate-spin" />
                  ) : (
                    <Play className="size-4" />
                  )}
                  Run simulation
                </Button>
              </CardContent>
            </Card>

            <Card className="border-border/70">
              <CardHeader>
                <CardTitle>Latest result</CardTitle>
                <CardDescription>
                  Impacts vs baseline after the most recent run.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                {lastResult ? (
                  <>
                    <div className="flex flex-wrap items-center gap-2 text-sm">
                      <span className="font-medium">{lastResult.scenario_name}</span>
                      <span
                        className={cn(
                          "inline-flex rounded-full px-2 py-0.5 text-xs font-medium capitalize",
                          statusClass(lastResult.status),
                        )}
                      >
                        {lastResult.status}
                      </span>
                      <span className="font-mono text-xs text-muted-foreground">
                        {lastResult.run_id}
                      </span>
                    </div>
                    {lastResult.warnings.length > 0 ? (
                      <Alert>
                        <AlertTitle>Warnings</AlertTitle>
                        <AlertDescription>
                          {lastResult.warnings.join(" ")}
                        </AlertDescription>
                      </Alert>
                    ) : null}
                    {lastResult.errors.length > 0 ? (
                      <Alert variant="destructive">
                        <AlertTitle>Errors</AlertTitle>
                        <AlertDescription>
                          {lastResult.errors.join(" ")}
                        </AlertDescription>
                      </Alert>
                    ) : null}
                    <ImpactsTable impacts={lastResult.impacts} />
                  </>
                ) : (
                  <p className="text-sm text-muted-foreground">
                    Run a scenario to see projected PM2.5, NO2, and risk impacts.
                  </p>
                )}
              </CardContent>
            </Card>
          </div>
        </TabsContent>

        <TabsContent value="history" className="space-y-4">
          <Card className="border-border/70">
            <CardHeader className="flex flex-row items-start justify-between gap-4">
              <div>
                <CardTitle>Scenario runs</CardTitle>
                <CardDescription>
                  Stored runs for audit and KPI tracking (≥10 what-if per pilot).
                </CardDescription>
              </div>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => void refreshRuns()}
                disabled={isRefreshing}
              >
                {isRefreshing ? (
                  <LoaderCircle className="size-4 animate-spin" />
                ) : (
                  <RefreshCw className="size-4" />
                )}
                Refresh
              </Button>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="overflow-x-auto rounded-lg border border-border/70">
                <table className="w-full min-w-[640px] text-left text-sm">
                  <thead className="bg-muted/40 text-xs uppercase tracking-wide text-muted-foreground">
                    <tr>
                      <th className="px-3 py-2">Scenario</th>
                      <th className="px-3 py-2">Status</th>
                      <th className="px-3 py-2">Started</th>
                      <th className="px-3 py-2">Impacts</th>
                      <th className="px-3 py-2" />
                    </tr>
                  </thead>
                  <tbody>
                    {runs.length === 0 ? (
                      <tr>
                        <td colSpan={5} className="px-3 py-6 text-center text-muted-foreground">
                          No scenario runs yet.
                        </td>
                      </tr>
                    ) : (
                      runs.map((run) => (
                        <tr
                          key={run.run_id}
                          className={cn(
                            "border-t border-border/50",
                            selectedRunId === run.run_id && "bg-muted/30",
                          )}
                        >
                          <td className="px-3 py-2 font-medium">{run.scenario_name}</td>
                          <td className="px-3 py-2">
                            <span
                              className={cn(
                                "inline-flex rounded-full px-2 py-0.5 text-xs font-medium capitalize",
                                statusClass(run.status),
                              )}
                            >
                              {run.status}
                            </span>
                          </td>
                          <td className="px-3 py-2 text-xs text-muted-foreground">
                            {formatTimestamp(run.started_at)}
                          </td>
                          <td className="px-3 py-2">{run.impacts.length}</td>
                          <td className="px-3 py-2 text-right">
                            <Button
                              type="button"
                              variant="ghost"
                              size="sm"
                              onClick={() => void loadRunDetail(run.run_id)}
                            >
                              Details
                            </Button>
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>

              {selectedRunDetail ? (
                <div className="space-y-3 rounded-lg border border-border/70 p-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="font-medium">{selectedRunDetail.scenario_name}</h3>
                    <span className="font-mono text-xs text-muted-foreground">
                      {selectedRunDetail.run_id}
                    </span>
                  </div>
                  <ImpactsTable impacts={selectedRunDetail.impacts} />
                  <pre className="max-h-48 overflow-auto rounded-lg bg-muted/40 p-3 font-mono text-[11px] leading-relaxed">
                    {JSON.stringify(selectedRunDetail.scenario_definition, null, 2)}
                  </pre>
                </div>
              ) : null}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="compare" className="space-y-4">
          <Card className="border-border/70">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <GitCompare className="size-5" />
                Compare scenarios
              </CardTitle>
              <CardDescription>
                Rank scenario runs against a baseline by average PM2.5 change.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid gap-4 md:grid-cols-2">
                <div className="space-y-2">
                  <Label htmlFor="baseline-run">Baseline run</Label>
                  <select
                    id="baseline-run"
                    className="h-9 w-full rounded-md border border-input bg-transparent px-3 text-sm"
                    value={baselineRunId}
                    onChange={(event) => setBaselineRunId(event.target.value)}
                  >
                    <option value="">Select baseline…</option>
                    {runs.map((run) => (
                      <option key={run.run_id} value={run.run_id}>
                        {run.scenario_name} ({run.run_id.slice(0, 8)})
                      </option>
                    ))}
                  </select>
                </div>
                <div className="space-y-2">
                  <Label>Scenario runs to compare</Label>
                  <div className="max-h-40 space-y-2 overflow-y-auto rounded-md border border-border/70 p-3">
                    {runs.length === 0 ? (
                      <p className="text-sm text-muted-foreground">No runs available.</p>
                    ) : (
                      runs.map((run) => (
                        <label key={run.run_id} className="flex items-center gap-2 text-sm">
                          <input
                            type="checkbox"
                            checked={compareRunIds.includes(run.run_id)}
                            onChange={() => toggleCompareRun(run.run_id)}
                          />
                          {run.scenario_name}
                          <span className="font-mono text-xs text-muted-foreground">
                            {run.run_id.slice(0, 8)}
                          </span>
                        </label>
                      ))
                    )}
                  </div>
                </div>
              </div>

              <Button
                type="button"
                onClick={() => void handleCompare()}
                disabled={isComparing}
              >
                {isComparing ? (
                  <LoaderCircle className="size-4 animate-spin" />
                ) : (
                  <GitCompare className="size-4" />
                )}
                Compare selected
              </Button>

              {comparison ? (
                <div className="space-y-4">
                  <p className="text-sm text-muted-foreground">
                    Baseline: <strong>{comparison.baseline_scenario_name}</strong>
                  </p>
                  <div className="overflow-x-auto rounded-lg border border-border/70">
                    <table className="w-full min-w-[560px] text-left text-sm">
                      <thead className="bg-muted/40 text-xs uppercase tracking-wide text-muted-foreground">
                        <tr>
                          <th className="px-3 py-2">Rank</th>
                          <th className="px-3 py-2">Scenario</th>
                          <th className="px-3 py-2">Avg Δ PM2.5</th>
                          <th className="px-3 py-2">Avg Δ NO2</th>
                          <th className="px-3 py-2">Improved</th>
                          <th className="px-3 py-2">Worsened</th>
                        </tr>
                      </thead>
                      <tbody>
                        {comparison.ranked_by_pm25_improvement.map((runId, index) => {
                          const entry = comparison.entries.find(
                            (item) => item.run_id === runId,
                          );
                          if (!entry) {
                            return null;
                          }
                          return (
                            <tr key={runId} className="border-t border-border/50">
                              <td className="px-3 py-2">{index + 1}</td>
                              <td className="px-3 py-2 font-medium">
                                {entry.scenario_name}
                              </td>
                              <td className="px-3 py-2 font-mono text-xs">
                                {formatDelta(entry.avg_delta_pm25)}
                              </td>
                              <td className="px-3 py-2 font-mono text-xs">
                                {formatDelta(entry.avg_delta_no2)}
                              </td>
                              <td className="px-3 py-2">{entry.improved_count}</td>
                              <td className="px-3 py-2">{entry.worsened_count}</td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                </div>
              ) : null}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="sensitivity" className="space-y-4">
          <SensitivityPanel interventionTypes={initialInterventions} />
        </TabsContent>
      </Tabs>
    </div>
  );
}
