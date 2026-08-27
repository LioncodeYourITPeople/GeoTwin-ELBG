"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import {
  BrainCircuit,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  CircleAlert,
  CircleDashed,
  LoaderCircle,
  Play,
  RefreshCw,
} from "lucide-react";

import { AiNoticeBanner } from "@/components/compliance/ai-notice-banner";
import { MlActionForm } from "@/components/ml/ml-action-form";
import { MlResultView } from "@/components/ml/ml-result-view";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { buttonVariants } from "@/components/ui/button-variants";
import { PageHeader } from "@/components/page-header";
import { roleLabel, userHasMinRole } from "@/lib/api-test-roles";
import {
  getDefaultFormValues,
  serializeFormBody,
  type MlFormValues,
} from "@/lib/ml-forms";
import { ML_JOB_SECTIONS, ML_STATUS_ENDPOINTS } from "@/lib/ml-jobs";
import {
  artifactIdForAction,
  findMlAction,
  initialWizardStep,
  isWizardStepComplete,
  isWizardStepUnlocked,
  ML_WIZARD_STEPS,
  nextWizardStep,
  prevWizardStep,
  type MlWizardStepId,
} from "@/lib/ml-pipeline";
import type {
  ArtifactStatusResponse,
  MlArtifactStatus,
  MlJobAction,
  MlJobInfo,
  MlJobResult,
} from "@/lib/ml-types";
import { cn } from "@/lib/utils";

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

  const contentType = response.headers.get("content-type");
  const raw = await response.text();
  let bodyOut = raw;

  if (response.ok && action.method === "POST" && raw) {
    const parsed = JSON.parse(raw) as unknown;
    const { resolveQueuedResult } = await import("@/lib/job-tracker");
    const resolved = await resolveQueuedResult(parsed);
    if (resolved.enqueued) {
      bodyOut = JSON.stringify(resolved.result ?? {}, null, 2);
    }
  }

  const durationMs = Math.round(performance.now() - started);
  return {
    status: response.status,
    statusText: response.statusText,
    durationMs,
    body: bodyOut,
    contentType,
  };
}

function ArtifactStrip({
  statuses,
  isRefreshing,
  highlightedId,
}: {
  statuses: MlArtifactStatus[];
  isRefreshing: boolean;
  highlightedId: MlArtifactStatus["id"] | null;
}) {
  const t = useTranslations("ml");

  return (
    <div className="flex flex-wrap items-center gap-2 border border-border/70 bg-muted/20 px-3 py-2 text-xs">
      {isRefreshing ? (
        <LoaderCircle className="size-3.5 animate-spin text-muted-foreground" />
      ) : null}
      {statuses.map((artifact) => {
        const failed = artifact.fetchFailed === true;
        const ready = artifact.status.exists;
        const Icon = failed ? CircleAlert : ready ? CheckCircle2 : CircleDashed;
        return (
          <span
            key={artifact.id}
            className={cn(
              "inline-flex items-center gap-1.5 border px-2 py-1 font-medium",
              highlightedId === artifact.id && "ring-2 ring-primary/50",
              failed
                ? "border-amber-500/40 bg-amber-500/10 text-amber-900 dark:text-amber-300"
                : ready
                  ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-900 dark:text-emerald-300"
                  : "border-border bg-background text-muted-foreground",
            )}
          >
            <Icon className="size-3.5 shrink-0" aria-hidden />
            <span>{artifact.label}</span>
            <span className="font-normal text-muted-foreground">
              {failed
                ? t("status_unavailable")
                : ready
                  ? t("ready")
                  : t("not_found_status")}
            </span>
          </span>
        );
      })}
    </div>
  );
}

function JobBlock({
  action,
  userRoles,
  runningId,
  runElapsedSeconds,
  values,
  onFormChange,
  onRun,
}: {
  action: MlJobAction;
  userRoles: string[];
  runningId: string | null;
  runElapsedSeconds: number;
  values: MlFormValues;
  onFormChange: (values: MlFormValues) => void;
  onRun: (action: MlJobAction) => void;
}) {
  const t = useTranslations("ml");
  const allowed = userHasMinRole(userRoles, action.minRole);
  const isRunning = runningId === action.id;

  return (
    <div className="space-y-3 border border-border/70 p-3">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 space-y-0.5">
          <p className="text-sm font-medium">{action.label}</p>
          <p className="text-xs text-muted-foreground">
            {action.description ?? action.path}
          </p>
          <p className="font-mono text-[11px] text-muted-foreground">
            {action.method} {action.path}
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
          {isRunning ? t("running", { seconds: runElapsedSeconds }) : t("run_action")}
        </Button>
      </div>
      <MlActionForm
        actionId={action.id}
        values={values}
        disabled={!allowed || runningId !== null}
        onChange={onFormChange}
      />
    </div>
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
  const [activeStep, setActiveStep] = useState<MlWizardStepId>(() =>
    initialWizardStep(initialStatuses),
  );
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [showCatalog, setShowCatalog] = useState(false);
  const [formValues, setFormValues] = useState<Record<string, MlFormValues>>(() => {
    const initial: Record<string, MlFormValues> = {};
    for (const section of ML_JOB_SECTIONS) {
      for (const action of section.actions) {
        initial[action.id] = getDefaultFormValues(action.id);
      }
    }
    return initial;
  });

  const isAdmin = userHasMinRole(userRoles, "admin");
  const activeDef = ML_WIZARD_STEPS.find((step) => step.id === activeStep)!;
  const prev = prevWizardStep(activeStep);
  const next = nextWizardStep(activeStep);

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
        if (
          typeof window !== "undefined" &&
          window.matchMedia("(max-width: 1279px)").matches
        ) {
          resultsRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
        }
      }
    },
    [formValues, highlightArtifact, refreshStatuses, t],
  );

  const primaryActions = useMemo(
    () =>
      activeDef.primaryActionIds
        .map((id) => findMlAction(id))
        .filter((action): action is MlJobAction => Boolean(action)),
    [activeDef],
  );

  const advancedActions = useMemo(
    () =>
      activeDef.advancedActionIds
        .map((id) => findMlAction(id))
        .filter((action): action is MlJobAction => Boolean(action)),
    [activeDef],
  );

  const goToStep = (stepId: MlWizardStepId) => {
    if (!isWizardStepUnlocked(stepId, statuses) && stepId !== "dataset") {
      return;
    }
    setActiveStep(stepId);
    setShowAdvanced(false);
  };

  const stepTitle = (stepId: MlWizardStepId) => {
    switch (stepId) {
      case "dataset":
        return t("wizard_step_dataset");
      case "train":
        return t("wizard_step_train");
      case "evaluate":
        return t("wizard_step_evaluate");
      case "score":
        return t("wizard_step_score");
    }
  };

  const stepDescription = (stepId: MlWizardStepId) => {
    switch (stepId) {
      case "dataset":
        return t("wizard_step_dataset_desc");
      case "train":
        return t("wizard_step_train_desc");
      case "evaluate":
        return t("wizard_step_evaluate_desc");
      case "score":
        return t("wizard_step_score_desc");
    }
  };

  return (
    <div className="space-y-4">
      <PageHeader
        icon={BrainCircuit}
        title={t("page_title")}
        description={t("wizard_page_desc")}
        meta={
          <>
            {t("your_roles", {
              roles: userRoles.length > 0 ? userRoles.join(", ") : "none detected",
            })}
            {!isAdmin ? t("training_admin") : null}
          </>
        }
        actions={
          <div className="flex flex-wrap gap-2">
            <Link
              href="/mlops"
              className={cn(buttonVariants({ variant: "outline", size: "sm" }))}
            >
              {t("link_mlops")}
            </Link>
            <Button
              type="button"
              variant="outline"
              size="sm"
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
          </div>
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

      <ArtifactStrip
        statuses={statuses}
        isRefreshing={isRefreshingStatus}
        highlightedId={highlightedArtifactId}
      />

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1.1fr)_minmax(0,0.9fr)]">
        <div className="space-y-2">
          {ML_WIZARD_STEPS.map((step, index) => {
            const unlocked = isWizardStepUnlocked(step.id, statuses);
            const complete = isWizardStepComplete(step.id, statuses);
            const isActive = activeStep === step.id;
            const locked = !unlocked && step.id !== "dataset";

            return (
              <section
                key={step.id}
                className={cn(
                  "border border-border/70",
                  isActive ? "bg-background" : "bg-muted/10",
                  locked && "opacity-60",
                )}
              >
                <button
                  type="button"
                  className="flex w-full items-center gap-3 px-3 py-2.5 text-left"
                  onClick={() => goToStep(step.id)}
                  disabled={locked}
                  aria-expanded={isActive}
                >
                  <span
                    className={cn(
                      "flex size-7 shrink-0 items-center justify-center border text-xs font-semibold tabular-nums",
                      complete
                        ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-800 dark:text-emerald-300"
                        : isActive
                          ? "border-primary bg-primary text-primary-foreground"
                          : "border-border text-muted-foreground",
                    )}
                  >
                    {complete ? <CheckCircle2 className="size-4" /> : index + 1}
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block text-sm font-medium">{stepTitle(step.id)}</span>
                    {!isActive ? (
                      <span className="block truncate text-xs text-muted-foreground">
                        {stepDescription(step.id)}
                      </span>
                    ) : null}
                  </span>
                  {isActive ? (
                    <ChevronDown className="size-4 text-muted-foreground" />
                  ) : (
                    <ChevronRight className="size-4 text-muted-foreground" />
                  )}
                </button>

                {isActive ? (
                  <div className="space-y-3 border-t border-border/70 px-3 py-3">
                    <p className="text-xs text-muted-foreground">{stepDescription(step.id)}</p>

                    <div className="space-y-3">
                      {primaryActions.map((action) => (
                        <JobBlock
                          key={action.id}
                          action={action}
                          userRoles={userRoles}
                          runningId={runningId}
                          runElapsedSeconds={runElapsedSeconds}
                          values={
                            formValues[action.id] ?? getDefaultFormValues(action.id)
                          }
                          onFormChange={(nextValues) =>
                            setFormValues((current) => ({
                              ...current,
                              [action.id]: nextValues,
                            }))
                          }
                          onRun={(next) => void handleRun(next)}
                        />
                      ))}
                    </div>

                    {advancedActions.length > 0 ? (
                      <div className="space-y-2">
                        <Button
                          type="button"
                          variant="ghost"
                          size="sm"
                          className="h-8 px-2 text-xs"
                          onClick={() => setShowAdvanced((value) => !value)}
                        >
                          {showAdvanced ? t("hide_advanced") : t("show_advanced")}
                        </Button>
                        {showAdvanced
                          ? advancedActions.map((action) => (
                              <JobBlock
                                key={action.id}
                                action={action}
                                userRoles={userRoles}
                                runningId={runningId}
                                runElapsedSeconds={runElapsedSeconds}
                                values={
                                  formValues[action.id] ??
                                  getDefaultFormValues(action.id)
                                }
                                onFormChange={(nextValues) =>
                                  setFormValues((current) => ({
                                    ...current,
                                    [action.id]: nextValues,
                                  }))
                                }
                                onRun={(next) => void handleRun(next)}
                              />
                            ))
                          : null}
                      </div>
                    ) : null}

                    <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border/60 pt-3">
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        disabled={!prev}
                        onClick={() => prev && goToStep(prev)}
                      >
                        {t("wizard_back")}
                      </Button>
                      {next ? (
                        <Button
                          type="button"
                          size="sm"
                          disabled={!isWizardStepUnlocked(next, statuses)}
                          onClick={() => goToStep(next)}
                        >
                          {t("wizard_next")}
                        </Button>
                      ) : (
                        <Link
                          href="/mlops"
                          className={cn(buttonVariants({ size: "sm" }))}
                        >
                          {t("wizard_done_mlops")}
                        </Link>
                      )}
                    </div>
                  </div>
                ) : null}
              </section>
            );
          })}

          <div className="border border-border/70">
            <button
              type="button"
              className="flex w-full items-center justify-between px-3 py-2 text-left text-xs text-muted-foreground"
              onClick={() => setShowCatalog((value) => !value)}
              aria-expanded={showCatalog}
            >
              <span>{t("job_catalog")}</span>
              {showCatalog ? (
                <ChevronDown className="size-3.5" />
              ) : (
                <ChevronRight className="size-3.5" />
              )}
            </button>
            {showCatalog ? (
              <div className="space-y-2 border-t border-border/70 px-3 py-3">
                <p className="text-xs text-muted-foreground">{t("registered_jobs_desc")}</p>
                {jobs.map((job) => (
                  <div
                    key={job.id}
                    className="flex flex-col gap-0.5 border-b border-border/50 py-2 last:border-0 sm:flex-row sm:justify-between"
                  >
                    <div>
                      <p className="text-sm font-medium">{job.name}</p>
                      <p className="text-xs text-muted-foreground">{job.description}</p>
                    </div>
                    <span className="font-mono text-[11px] uppercase text-muted-foreground">
                      {job.method}
                    </span>
                  </div>
                ))}
                <Link
                  href="/tests/ml"
                  className="inline-block text-xs underline-offset-4 hover:underline"
                >
                  {t("link_api_tests")}
                </Link>
              </div>
            ) : null}
          </div>
        </div>

        <div
          ref={resultsRef}
          className="border border-border/70 xl:sticky xl:top-6 xl:self-start"
        >
          <div className="border-b border-border/70 px-3 py-2">
            <p className="text-sm font-medium">{t("results")}</p>
            <p className="font-mono text-[11px] text-muted-foreground">
              {lastAction ? lastAction.path : t("run_to_see")}
            </p>
          </div>
          <div className="px-3 py-3">
            <MlResultView
              actionId={lastAction?.id ?? null}
              actionLabel={lastAction?.label ?? null}
              result={result}
            />
          </div>
        </div>
      </div>
    </div>
  );
}
