"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import {
  Download,
  ExternalLink,
  FileText,
  LoaderCircle,
  Map as MapIcon,
  RefreshCw,
} from "lucide-react";

import { AiNoticeBanner } from "@/components/compliance/ai-notice-banner";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { DataHealthPanel } from "@/components/data-health/data-health-panel";
import { Button } from "@/components/ui/button";
import { buttonVariants } from "@/components/ui/button-variants";
import { PageHeader } from "@/components/page-header";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ScenarioCompareView } from "@/components/scenarios/scenario-compare-view";
import { ScenarioDefinitionForm } from "@/components/scenarios/scenario-definition-form";
import { ScenarioImpactCharts } from "@/components/scenarios/scenario-impact-charts";
import { ScenarioResultsMap } from "@/components/scenarios/scenario-results-map";
import { SensitivityPanel } from "@/components/scenarios/sensitivity-panel";
import { roleLabel } from "@/lib/api-test-roles";
import { clientAllowedPilots } from "@/lib/client-pilot-scope";
import type { AuthUser } from "@/lib/session";
import type { ImpactSummary, InterventionType, ScenarioRun, ScenarioRunDetail } from "@/lib/scenario-types";
import { stringifyForDisplay } from "@/lib/format-data-path";
import {
  buildScenarioRunRequest,
  exportRunUrl,
  fetchRunDetail,
  fetchRuns,
  fetchScenarioReadiness,
  runBriefUrl,
  runScenario,
  waitForScenarioRun,
  TERMINAL_SCENARIO_STATUSES,
  type ScenarioReadiness,
  isScenarioProxyTimeoutError,
} from "@/lib/scenarios";
import {
  formatDelta,
  formatTimestamp,
  statusBadgeClass,
  trendBadgeClass,
} from "@/lib/scenario-utils";
import { cn } from "@/lib/utils";

type ScenariosPanelProps = {
  initialInterventions: InterventionType[];
  initialRuns: ScenarioRun[];
  user: AuthUser | null;
};

function ImpactsTable({ impacts }: { impacts: ImpactSummary[] }) {
  const t = useTranslations("scenarios");
  if (impacts.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">{t('no_impact')}</p>
    );
  }

  return (
    <div className="overflow-x-auto rounded-lg border border-border/70">
      <table className="w-full min-w-[720px] text-left text-sm">
        <thead className="bg-muted/40 text-xs uppercase tracking-wide text-muted-foreground">
          <tr>
            <th className="px-3 py-2">{t('pilot')}</th>
            <th className="px-3 py-2">{t('horizon')}</th>
            <th className="px-3 py-2">{t('delta_pm25')}</th>
            <th className="px-3 py-2">{t('delta_no2')}</th>
            <th className="px-3 py-2">{t('delta_pm10')}</th>
            <th className="px-3 py-2">{t('delta_o3')}</th>
            <th className="px-3 py-2">{t('risk')}</th>
            <th className="px-3 py-2">{t('trend')}</th>
          </tr>
        </thead>
        <tbody>
          {impacts.map((impact) => (
            <tr
              key={`${impact.pilot_case}-${impact.horizon_hours}`}
              className="border-t border-border/50"
            >
              <td className="px-3 py-2 font-medium">{impact.pilot_case}</td>
              <td className="px-3 py-2">
                {impact.horizon_hours === 0 ? t("current_risk") : `${impact.horizon_hours}h`}
              </td>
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
              <td className="px-3 py-2 font-mono text-xs">
                {formatDelta(impact.delta_pm10 ?? 0)}
              </td>
              <td className="px-3 py-2 font-mono text-xs">
                {formatDelta(impact.delta_o3 ?? 0)}
              </td>
              <td className="px-3 py-2 text-xs">
                {impact.baseline_risk_level ?? "—"} → {impact.scenario_risk_level ?? "—"}
              </td>
              <td className="px-3 py-2">
                <span className={trendBadgeClass(impact.trend)}>{impact.trend}</span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function RunResultCard({ run }: { run: ScenarioRun }) {
  const t = useTranslations("scenarios");
  return (
  <div className="space-y-4">
    <div className="flex flex-wrap items-center gap-2 text-sm">
      <span className="font-medium">{run.scenario_name}</span>
      <span className={statusBadgeClass(run.status)}>{run.status}</span>
      <span className="font-mono text-xs text-muted-foreground">{run.run_id}</span>
    </div>

    {Object.keys(run.model_versions).length > 0 ? (
      <div className="rounded-lg border border-border/70 bg-muted/20 p-3 text-xs">
        <div className="font-medium">{t('model_versions')}</div>
        <pre className="mt-1 overflow-auto font-mono text-xs">
          {stringifyForDisplay(run.model_versions)}
        </pre>
      </div>
    ) : null}

    {(Object.keys(run.baseline_metrics).length > 0 ||
      Object.keys(run.scenario_metrics).length > 0) ? (
      <div className="grid gap-3 md:grid-cols-2">
        <div className="rounded-lg border border-border/70 p-3 text-xs">
          <div className="font-medium">{t('baseline_metrics')}</div>
          <pre className="mt-1 overflow-auto font-mono text-xs">
            {stringifyForDisplay(run.baseline_metrics)}
          </pre>
        </div>
        <div className="rounded-lg border border-border/70 p-3 text-xs">
          <div className="font-medium">{t('scenario_metrics')}</div>
          <pre className="mt-1 overflow-auto font-mono text-xs">
            {stringifyForDisplay(run.scenario_metrics)}
          </pre>
        </div>
      </div>
    ) : null}

    {run.warnings.length > 0 ? (
      <Alert>
        <AlertTitle>{t('warnings')}</AlertTitle>
        <AlertDescription>{run.warnings.join(" ")}</AlertDescription>
      </Alert>
    ) : null}

    {run.errors.length > 0 ? (
      <Alert variant="destructive">
        <AlertTitle>{t('errors')}</AlertTitle>
        <AlertDescription>{run.errors.join(" ")}</AlertDescription>
      </Alert>
    ) : null}

    <ScenarioImpactCharts impacts={run.impacts} />
    <ScenarioResultsMap impacts={run.impacts} scenarioName={run.scenario_name} />
    <ImpactsTable impacts={run.impacts} />

    <div className="flex flex-wrap gap-2">
      <a
        href={exportRunUrl(run.run_id, "csv")}
        className={cn(buttonVariants({ variant: "outline", size: "sm" }))}
      >
        <Download className="size-4" />
        {t("csv")}
      </a>
      <a
        href={exportRunUrl(run.run_id, "json")}
        className={cn(buttonVariants({ variant: "outline", size: "sm" }))}
      >
        <Download className="size-4" />
        {t("json")}
      </a>
      <Link
        href={runBriefUrl(run.run_id)}
        className={cn(buttonVariants({ variant: "outline", size: "sm" }))}
      >
        <FileText className="size-4" />
        {t("decision_brief")}
      </Link>
      <a
        href={`/proposals?source_type=scenario_run&source_id=${encodeURIComponent(run.run_id)}`}
        className={cn(buttonVariants({ variant: "ghost", size: "sm" }))}
      >
        <ExternalLink className="size-4" />
        {t("governance_proposal")}
      </a>
    </div>
  </div>
  );
}

export function ScenariosPanel({
  initialInterventions,
  initialRuns,
  user,
}: ScenariosPanelProps) {
  const isAdmin = user?.roles.includes("admin") ?? false;
  const t = useTranslations("scenarios");

  const [runs, setRuns] = useState(initialRuns);
  const [readiness, setReadiness] = useState<ScenarioReadiness | null>(null);
  const [lastResult, setLastResult] = useState<ScenarioRun | null>(null);
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null);
  const [selectedRunDetail, setSelectedRunDetail] = useState<ScenarioRunDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [validationError, setValidationError] = useState<string | null>(null);
  const [isRunning, setIsRunning] = useState(false);
  const [runElapsedSeconds, setRunElapsedSeconds] = useState(0);
  const runStartedAtRef = useRef<number | null>(null);
  const [isRefreshing, setIsRefreshing] = useState(false);

  useEffect(() => {
    void fetchScenarioReadiness()
      .then(setReadiness)
      .catch(() => {
        // readiness banner is optional when API unavailable
      });
  }, []);

  useEffect(() => {
    if (!isRunning) {
      return;
    }

    runStartedAtRef.current = Date.now();
    const updateElapsed = () => {
      if (runStartedAtRef.current !== null) {
        setRunElapsedSeconds(
          Math.floor((Date.now() - runStartedAtRef.current) / 1000),
        );
      }
    };

    updateElapsed();
    const timer = window.setInterval(updateElapsed, 1000);
    return () => {
      window.clearInterval(timer);
      runStartedAtRef.current = null;
    };
  }, [isRunning]);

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

  const handleRun = useCallback(
    async (request: ReturnType<typeof buildScenarioRunRequest>) => {
      setIsRunning(true);
      setRunElapsedSeconds(0);
      setValidationError(null);
      setError(null);
      try {
        const started = await runScenario(request);
        setLastResult(started);
        setRuns((current) => {
          const filtered = current.filter((run) => run.run_id !== started.run_id);
          return [started, ...filtered];
        });
        if (TERMINAL_SCENARIO_STATUSES.has(started.status)) {
          void fetchScenarioReadiness().then(setReadiness).catch(() => undefined);
          return;
        }
        const result = await waitForScenarioRun(started.run_id);
        setLastResult(result);
        setRuns((current) => {
          const filtered = current.filter((run) => run.run_id !== result.run_id);
          return [result, ...filtered];
        });
        void fetchScenarioReadiness().then(setReadiness).catch(() => undefined);
      } catch (exc) {
        setError(exc instanceof Error ? exc.message : "Scenario run failed");
      } finally {
        setIsRunning(false);
        setRunElapsedSeconds(0);
      }
    },
    [],
  );

  return (
    <div className="space-y-6">
      <PageHeader
        icon={MapIcon}
        title={t('page_title')}
        description={t('page_desc')}
        meta={t('access', { role: roleLabel("authenticated") })}
      />

      <AiNoticeBanner feature="scenarios" />

      <DataHealthPanel userRoles={user?.roles ?? []} compact className="mb-2" />

      {error ? (
        <Alert variant="destructive">
          <AlertTitle>{t('request_failed')}</AlertTitle>
          <AlertDescription>
            {isScenarioProxyTimeoutError(error) ? t('proxy_timeout_hint') : error}
          </AlertDescription>
        </Alert>
      ) : null}

      <Tabs defaultValue="run" className="space-y-4">
        <TabsList>
          <TabsTrigger value="run">{t('tab_run')}</TabsTrigger>
          <TabsTrigger value="history">{t('tab_history')}</TabsTrigger>
          <TabsTrigger value="compare">{t('tab_compare')}</TabsTrigger>
          <TabsTrigger value="sensitivity">{t('tab_sensitivity')}</TabsTrigger>
        </TabsList>

        <TabsContent value="run" className="space-y-4">
          <div className="grid gap-4 lg:grid-cols-2">
            <Card className="border-border/70">
              <CardHeader>
                <CardTitle>{t('definition_title')}</CardTitle>
                <CardDescription>
                  {t('definition_desc')}
                </CardDescription>
              </CardHeader>
              <CardContent>
                <ScenarioDefinitionForm
                  interventionTypes={initialInterventions}
                  isAdmin={isAdmin}
                  runs={runs}
                  readiness={readiness}
                  isRunning={isRunning}
                  runElapsedSeconds={runElapsedSeconds}
                  onRun={(request) => void handleRun(request)}
                  validationError={validationError}
                  onClearValidationError={() => setValidationError(null)}
                  allowedPilots={clientAllowedPilots(user)}
                />
              </CardContent>
            </Card>

            <Card className="border-border/70">
              <CardHeader>
                <CardTitle>{t('latest_result')}</CardTitle>
                <CardDescription>
                  {t('latest_result_desc')}
                </CardDescription>
              </CardHeader>
              <CardContent>
                {lastResult ? (
                  <RunResultCard run={lastResult} />
                ) : (
                  <p className="text-sm text-muted-foreground">
                    {t('no_result')}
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
                <CardTitle>{t('scenario_runs')}</CardTitle>
                <CardDescription>
                  {t('scenario_runs_desc')}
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
                {t('refresh')}
              </Button>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="overflow-x-auto rounded-lg border border-border/70">
                <table className="w-full min-w-[640px] text-left text-sm">
                  <thead className="bg-muted/40 text-xs uppercase tracking-wide text-muted-foreground">
                    <tr>
                      <th className="px-3 py-2">{t('scenario')}</th>
                      <th className="px-3 py-2">{t('status')}</th>
                      <th className="px-3 py-2">{t('started')}</th>
                      <th className="px-3 py-2">{t('impacts_header')}</th>
                      <th className="px-3 py-2" />
                    </tr>
                  </thead>
                  <tbody>
                    {runs.length === 0 ? (
                      <tr>
                        <td colSpan={5} className="px-3 py-6 text-center text-muted-foreground">
                          {t('no_runs')}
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
                            <span className={statusBadgeClass(run.status)}>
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
                              {t('details')}
                            </Button>
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>

              {selectedRunDetail ? (
                <div className="space-y-4 rounded-lg border border-border/70 p-4">
                  <RunResultCard run={selectedRunDetail} />
                  <pre className="max-h-48 overflow-auto rounded-lg bg-muted/40 p-3 font-mono text-xs leading-relaxed">
                    {stringifyForDisplay(selectedRunDetail.scenario_definition)}
                  </pre>
                </div>
              ) : null}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="compare" className="space-y-4">
          <Card className="border-border/70">
            <CardHeader>
              <CardTitle>{t('compare_title')}</CardTitle>
              <CardDescription>
                {t('compare_desc')}
              </CardDescription>
            </CardHeader>
            <CardContent>
              <ScenarioCompareView runs={runs} onError={setError} />
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="sensitivity" className="space-y-4">
          <SensitivityPanel
            interventionTypes={initialInterventions}
            allowedPilots={clientAllowedPilots(user)}
          />
        </TabsContent>
      </Tabs>
    </div>
  );
}
