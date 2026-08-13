"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import {
  BrainCircuit,
  CircleAlert,
  CheckCircle2,
  LoaderCircle,
  Play,
  RefreshCw,
} from "lucide-react";

import { AiNoticeBanner } from "@/components/compliance/ai-notice-banner";
import { MlActionForm } from "@/components/ml/ml-action-form";
import { MlPipelineGuide } from "@/components/ml/ml-pipeline-guide";
import { MlResultView } from "@/components/ml/ml-result-view";
import { MlStatusCard } from "@/components/ml/ml-status-card";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { PageHeader } from "@/components/page-header";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { roleLabel, userHasMinRole } from "@/lib/api-test-roles";
import {
  getDefaultFormValues,
  serializeFormBody,
  type MlFormValues,
} from "@/lib/ml-forms";
import { ML_JOB_SECTIONS, ML_STATUS_ENDPOINTS } from "@/lib/ml-jobs";
import {
  artifactIdForAction,
  getMlPipelineState,
  initialMlTab,
  type MlPipelineTab,
} from "@/lib/ml-pipeline";
import type {
  ArtifactStatusResponse,
  MlArtifactStatus,
  MlJobAction,
  MlJobInfo,
  MlJobResult,
  MlJobSection,
} from "@/lib/ml-types";

type MlPanelProps = {
  initialJobs: MlJobInfo[];
  initialStatuses: MlArtifactStatus[];
  userRoles: string[];
};

const HIGHLIGHT_MS = 4000;

async function fetchArtifactStatus(path: string): Promise<ArtifactStatusResponse> {
  const response = await fetch(`/api/backend${path}`, { cache: "no-store" });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Status request failed (${response.status})`);
  }
  return (await response.json()) as ArtifactStatusResponse;
}

async function runMlAction(action: MlJobAction, body: string): Promise<MlJobResult> {
  const started = performance.now();
  const headers = new Headers();
  if (action.method === "POST") {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(`/api/backend${action.path}`, {
    method: action.method,
    headers,
    body: action.method === "POST" ? body : undefined,
    cache: "no-store",
  });

  const durationMs = Math.round(performance.now() - started);
  const contentType = response.headers.get("content-type");
  const raw = await response.text();

  return {
    status: response.status,
    statusText: response.statusText,
    durationMs,
    body: raw,
    contentType,
  };
}

function JobSectionCard({
  section,
  userRoles,
  runningId,
  runElapsedSeconds,
  formValues,
  onFormChange,
  onRun,
}: {
  section: MlJobSection;
  userRoles: string[];
  runningId: string | null;
  runElapsedSeconds: number;
  formValues: Record<string, MlFormValues>;
  onFormChange: (actionId: string, values: MlFormValues) => void;
  onRun: (action: MlJobAction) => void;
}) {
  const t = useTranslations("ml");

  return (
    <Card className="border-border/70">
      <CardHeader>
        <CardTitle>{section.title}</CardTitle>
        {section.description ? (
          <CardDescription>{section.description}</CardDescription>
        ) : null}
      </CardHeader>
      <CardContent className="space-y-4">
        {section.actions.map((action) => {
          const allowed = userHasMinRole(userRoles, action.minRole);
          const isRunning = runningId === action.id;
          const values = formValues[action.id] ?? getDefaultFormValues(action.id);

          return (
            <div
              key={action.id}
              className="space-y-4 rounded-lg border border-border/70 p-4"
            >
              <div className="space-y-1">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="space-y-1">
                    <p className="font-medium">{action.label}</p>
                    <p className="text-sm text-muted-foreground">
                      {action.description ?? action.path}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {!allowed ? t("requires_role", { role: roleLabel(action.minRole) }) : null}
                      {action.slow ? t("may_take_minutes") : null}
                    </p>
                  </div>
                  <Button
                    type="button"
                    size="sm"
                    disabled={!allowed || runningId !== null}
                    onClick={() => onRun(action)}
                  >
                    {isRunning ? (
                      <LoaderCircle className="size-4 animate-spin" />
                    ) : (
                      <Play className="size-4" />
                    )}
                    {isRunning
                      ? t("running", { seconds: runElapsedSeconds })
                      : t("run_action")}
                  </Button>
                </div>
              </div>
              <MlActionForm
                actionId={action.id}
                values={values}
                disabled={!allowed || runningId !== null}
                onChange={(next) => onFormChange(action.id, next)}
              />
            </div>
          );
        })}
      </CardContent>
    </Card>
  );
}

export function MlPanel({
  initialJobs,
  initialStatuses,
  userRoles,
}: MlPanelProps) {
  const t = useTranslations("ml");
  const [jobs] = useState(initialJobs);
  const [statuses, setStatuses] = useState(initialStatuses);
  const [isRefreshingStatus, setIsRefreshingStatus] = useState(false);
  const [runningId, setRunningId] = useState<string | null>(null);
  const [runElapsedSeconds, setRunElapsedSeconds] = useState(0);
  const runStartedAtRef = useRef<number | null>(null);
  const resultsRef = useRef<HTMLDivElement | null>(null);
  const highlightTimerRef = useRef<number | null>(null);
  const [result, setResult] = useState<MlJobResult | null>(null);
  const [lastAction, setLastAction] = useState<MlJobAction | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [highlightedArtifactId, setHighlightedArtifactId] = useState<
    MlArtifactStatus["id"] | null
  >(null);
  const [activeTab, setActiveTab] = useState(() => initialMlTab(initialStatuses));
  const [formValues, setFormValues] = useState<Record<string, MlFormValues>>(() => {
    const initial: Record<string, MlFormValues> = {};
    for (const section of ML_JOB_SECTIONS) {
      for (const action of section.actions) {
        initial[action.id] = getDefaultFormValues(action.id);
      }
    }
    return initial;
  });

  const pipeline = useMemo(() => getMlPipelineState(statuses), [statuses]);

  useEffect(() => {
    if (runningId === null) {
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
  }, [runningId]);

  useEffect(() => {
    return () => {
      if (highlightTimerRef.current !== null) {
        window.clearTimeout(highlightTimerRef.current);
      }
    };
  }, []);

  const highlightArtifact = useCallback((artifactId: MlArtifactStatus["id"]) => {
    if (highlightTimerRef.current !== null) {
      window.clearTimeout(highlightTimerRef.current);
    }
    setHighlightedArtifactId(artifactId);
    highlightTimerRef.current = window.setTimeout(() => {
      setHighlightedArtifactId(null);
      highlightTimerRef.current = null;
    }, HIGHLIGHT_MS);
  }, []);

  const refreshStatuses = useCallback(async () => {
    setIsRefreshingStatus(true);
    setError(null);
    try {
      const refreshed = await Promise.all(
        ML_STATUS_ENDPOINTS.map(async (endpoint) => {
          try {
            const status = await fetchArtifactStatus(endpoint.path);
            return {
              id: endpoint.id,
              label: endpoint.label,
              description: endpoint.description,
              status,
            } satisfies MlArtifactStatus;
          } catch {
            return {
              id: endpoint.id,
              label: endpoint.label,
              description: endpoint.description,
              fetchFailed: true,
              status: {
                path: endpoint.path,
                exists: false,
                data: null,
              },
            } satisfies MlArtifactStatus;
          }
        }),
      );
      setStatuses(refreshed);
    } catch (refreshError) {
      setError(
        refreshError instanceof Error
          ? refreshError.message
          : "Could not refresh artifact status",
      );
    } finally {
      setIsRefreshingStatus(false);
    }
  }, []);

  const handleRun = useCallback(
    async (action: MlJobAction) => {
      setRunningId(action.id);
      setRunElapsedSeconds(0);
      setError(null);
      setSuccess(null);
      setLastAction(action);

      try {
        const values = formValues[action.id] ?? getDefaultFormValues(action.id);
        const body = serializeFormBody(action.id, values);
        const payload = await runMlAction(action, body);
        setResult(payload);
        if (payload.status >= 200 && payload.status < 300) {
          await refreshStatuses();
          const seconds = Math.max(1, Math.round(payload.durationMs / 1000));
          setSuccess(
            t("job_succeeded", {
              action: action.label,
              seconds,
            }),
          );
          const artifactId = artifactIdForAction(action.id);
          if (artifactId) {
            highlightArtifact(artifactId);
          }
        }
      } catch (runError) {
        setResult(null);
        setError(runError instanceof Error ? runError.message : "Request failed");
      } finally {
        setRunningId(null);
        if (typeof window !== "undefined" && window.matchMedia("(max-width: 1279px)").matches) {
          resultsRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
        }
      }
    },
    [formValues, highlightArtifact, refreshStatuses, t],
  );

  const isAdmin = userHasMinRole(userRoles, "admin");
  const lastActionLabel = useMemo(
    () => lastAction?.label ?? null,
    [lastAction],
  );

  return (
    <div className="space-y-6">
      <PageHeader
        icon={BrainCircuit}
        title={t("page_title")}
        description={t("page_desc")}
        meta={
          <>
            {t("your_roles", { roles: userRoles.length > 0 ? userRoles.join(", ") : "none detected" })}
            {!isAdmin ? t("training_admin") : null}
          </>
        }
        actions={
          <Button
            type="button"
            variant="outline"
            onClick={() => void refreshStatuses()}
            disabled={isRefreshingStatus || runningId !== null}
          >
            {isRefreshingStatus ? (
              <LoaderCircle className="size-4 animate-spin" />
            ) : (
              <RefreshCw className="size-4" />
            )}
            {t("refresh_artifacts")}
          </Button>
        }
      />

      <AiNoticeBanner feature="ml" />

      {error ? (
        <Alert variant="destructive">
          <CircleAlert className="size-4" />
          <AlertTitle>{t("operation_failed")}</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}

      {success ? (
        <Alert>
          <CheckCircle2 className="size-4" />
          <AlertTitle>{t("operation_succeeded")}</AlertTitle>
          <AlertDescription>{success}</AlertDescription>
        </Alert>
      ) : null}

      <Card className="border-border/70">
        <CardContent className="flex flex-wrap items-center gap-x-4 gap-y-2 py-4 text-sm text-muted-foreground">
          <Link href="/tests/ml" className="underline-offset-4 hover:text-foreground hover:underline">
            {t("link_api_tests")}
          </Link>
          <Link href="/mlops" className="underline-offset-4 hover:text-foreground hover:underline">
            {t("link_mlops")}
          </Link>
          <Link href="/scenarios" className="underline-offset-4 hover:text-foreground hover:underline">
            {t("link_scenarios")}
          </Link>
        </CardContent>
      </Card>

      <MlPipelineGuide
        pipeline={pipeline}
        onGoToTab={(tab: MlPipelineTab) => setActiveTab(tab)}
        onRetryStatus={() => void refreshStatuses()}
        isRefreshingStatus={isRefreshingStatus}
      />

      <section className="grid gap-4 md:grid-cols-3">
        {statuses.map((artifact) => (
          <MlStatusCard
            key={artifact.id}
            artifact={artifact}
            isRefreshing={isRefreshingStatus}
            highlighted={highlightedArtifactId === artifact.id}
          />
        ))}
      </section>

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <Tabs value={activeTab} onValueChange={setActiveTab} className="space-y-4">
          <TabsList>
            <TabsTrigger value="dataset">{t("tab_dataset")}</TabsTrigger>
            <TabsTrigger value="lstm">{t("tab_lstm")}</TabsTrigger>
            <TabsTrigger value="random-forest">{t("tab_rf")}</TabsTrigger>
            <TabsTrigger value="jobs">{t("job_catalog")}</TabsTrigger>
          </TabsList>

          {ML_JOB_SECTIONS.map((section) => (
            <TabsContent key={section.id} value={section.id} className="space-y-4">
              <JobSectionCard
                section={section}
                userRoles={userRoles}
                runningId={runningId}
                runElapsedSeconds={runElapsedSeconds}
                formValues={formValues}
                onFormChange={(actionId, values) =>
                  setFormValues((current) => ({ ...current, [actionId]: values }))
                }
                onRun={(action) => void handleRun(action)}
              />
            </TabsContent>
          ))}

          <TabsContent value="jobs" className="space-y-4">
            <Card className="border-border/70">
              <CardHeader>
                <CardTitle>{t("registered_jobs")}</CardTitle>
                <CardDescription>{t("registered_jobs_desc")}</CardDescription>
              </CardHeader>
              <CardContent className="space-y-3">
                {jobs.map((job) => (
                  <div
                    key={job.id}
                    className="flex flex-col gap-1 border-b border-border/70 py-3 last:border-b-0 sm:flex-row sm:items-start sm:justify-between"
                  >
                    <div className="min-w-0 space-y-1">
                      <p className="font-medium">{job.name}</p>
                      <p className="text-sm text-muted-foreground">{job.description}</p>
                    </div>
                    <div className="shrink-0 text-right">
                      <span className="rounded-full border border-border px-2 py-0.5 font-mono text-xs uppercase text-muted-foreground">
                        {job.method}
                      </span>
                    </div>
                  </div>
                ))}
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>

        <Card
          ref={resultsRef}
          className="border-border/70 xl:sticky xl:top-6 xl:self-start"
        >
          <CardHeader>
            <CardTitle>{t("results")}</CardTitle>
            <CardDescription>
              {lastAction ? lastAction.path : t("run_to_see")}
            </CardDescription>
          </CardHeader>
          <CardContent>
            <MlResultView
              actionId={lastAction?.id ?? null}
              actionLabel={lastActionLabel}
              result={result}
            />
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
