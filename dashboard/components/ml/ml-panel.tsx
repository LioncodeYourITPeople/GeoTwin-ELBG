"use client";

import Link from "next/link";
import { useCallback, useMemo, useState } from "react";
import {
  BrainCircuit,
  CheckCircle2,
  CircleAlert,
  CircleDashed,
  CircleX,
  LoaderCircle,
  Play,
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
import { ML_JOB_SECTIONS, ML_STATUS_ENDPOINTS } from "@/lib/ml-jobs";
import type {
  ArtifactStatusResponse,
  MlArtifactStatus,
  MlJobAction,
  MlJobInfo,
  MlJobResult,
  MlJobSection,
} from "@/lib/ml-types";
import { cn } from "@/lib/utils";

type MlPanelProps = {
  initialJobs: MlJobInfo[];
  initialStatuses: MlArtifactStatus[];
  userRoles: string[];
};

function formatBody(body: string, contentType: string | null): string {
  if (!body.trim()) {
    return body;
  }
  if (contentType?.includes("application/json")) {
    try {
      return JSON.stringify(JSON.parse(body), null, 2);
    } catch {
      return body;
    }
  }
  return body;
}

async function fetchArtifactStatus(path: string): Promise<ArtifactStatusResponse> {
  const response = await fetch(`/api/backend${path}`, { cache: "no-store" });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Status request failed (${response.status})`);
  }
  return (await response.json()) as ArtifactStatusResponse;
}

async function runMlAction(action: MlJobAction, bodyOverride?: string): Promise<MlJobResult> {
  const started = performance.now();
  const headers = new Headers();
  const body = bodyOverride ?? action.body;
  if (action.method === "POST") {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(`/api/backend${action.path}`, {
    method: action.method,
    headers,
    body: action.method === "POST" ? (body ?? "{}") : undefined,
    cache: "no-store",
  });

  const durationMs = Math.round(performance.now() - started);
  const contentType = response.headers.get("content-type");
  const raw = await response.text();

  return {
    status: response.status,
    statusText: response.statusText,
    durationMs,
    body: formatBody(raw, contentType),
    contentType,
  };
}

function StatusCard({
  artifact,
  isRefreshing,
}: {
  artifact: MlArtifactStatus;
  isRefreshing: boolean;
}) {
  const { status } = artifact;
  const Icon = status.exists ? CheckCircle2 : CircleDashed;
  const iconClass = status.exists
    ? "text-emerald-600 dark:text-emerald-400"
    : "text-muted-foreground";

  return (
    <Card className="border-border/70">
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
      <CardContent className="space-y-2 text-sm">
        <div className="flex items-center gap-2">
          <span
            className={cn(
              "inline-flex rounded-full border px-2 py-0.5 text-xs font-medium",
              status.exists
                ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300"
                : "border-border bg-muted text-muted-foreground",
            )}
          >
            {status.exists ? "Ready" : "Not found"}
          </span>
        </div>
        <p className="truncate font-mono text-xs text-muted-foreground">{status.path}</p>
        {status.exists && status.data ? (
          <pre className="max-h-32 overflow-auto rounded-lg bg-muted/40 p-2 font-mono text-[11px] leading-relaxed">
            {JSON.stringify(status.data, null, 2)}
          </pre>
        ) : null}
      </CardContent>
    </Card>
  );
}

function ActionButton({
  action,
  allowed,
  running,
  active,
  onRun,
}: {
  action: MlJobAction;
  allowed: boolean;
  running: boolean;
  active: boolean;
  onRun: (action: MlJobAction) => void;
}) {
  return (
    <Button
      type="button"
      variant={active ? "default" : "outline"}
      size="sm"
      disabled={!allowed || running}
      onClick={() => onRun(action)}
      className="h-auto min-h-9 justify-start py-2"
    >
      {running && active ? (
        <LoaderCircle className="size-4 shrink-0 animate-spin" />
      ) : (
        <Play className="size-4 shrink-0" />
      )}
      <span className="text-left">{action.label}</span>
      <span className="ml-auto font-mono text-[10px] uppercase text-muted-foreground">
        {action.method}
      </span>
    </Button>
  );
}

function JobSectionCard({
  section,
  userRoles,
  runningId,
  bodyOverrides,
  onBodyChange,
  onRun,
}: {
  section: MlJobSection;
  userRoles: string[];
  runningId: string | null;
  bodyOverrides: Record<string, string>;
  onBodyChange: (actionId: string, value: string) => void;
  onRun: (action: MlJobAction) => void;
}) {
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
          const bodyValue = bodyOverrides[action.id] ?? action.body ?? "{}";

          return (
            <div
              key={action.id}
              className="space-y-3 rounded-lg border border-border/70 p-3"
            >
              <div className="space-y-1">
                <ActionButton
                  action={action}
                  allowed={allowed}
                  running={runningId !== null}
                  active={runningId === action.id}
                  onRun={onRun}
                />
                <p className="px-1 text-xs text-muted-foreground">
                  {action.description ?? action.path}
                  {!allowed ? ` · requires ${roleLabel(action.minRole)}` : null}
                  {action.slow ? " · may take several minutes" : null}
                </p>
              </div>
              {action.method === "POST" ? (
                <div className="space-y-1.5">
                  <label
                    htmlFor={`body-${action.id}`}
                    className="text-xs font-medium text-muted-foreground"
                  >
                    Request body (JSON)
                  </label>
                  <textarea
                    id={`body-${action.id}`}
                    value={bodyValue}
                    onChange={(event) => onBodyChange(action.id, event.target.value)}
                    rows={5}
                    disabled={!allowed}
                    className="w-full rounded-lg border border-input bg-transparent px-2.5 py-2 font-mono text-xs outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 disabled:opacity-50"
                  />
                </div>
              ) : null}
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
  const [jobs] = useState(initialJobs);
  const [statuses, setStatuses] = useState(initialStatuses);
  const [isRefreshingStatus, setIsRefreshingStatus] = useState(false);
  const [runningId, setRunningId] = useState<string | null>(null);
  const [result, setResult] = useState<MlJobResult | null>(null);
  const [lastPath, setLastPath] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [bodyOverrides, setBodyOverrides] = useState<Record<string, string>>({});

  const refreshStatuses = useCallback(async () => {
    setIsRefreshingStatus(true);
    setError(null);
    try {
      const refreshed = await Promise.all(
        ML_STATUS_ENDPOINTS.map(async (endpoint) => ({
          id: endpoint.id,
          label: endpoint.label,
          description: endpoint.description,
          status: await fetchArtifactStatus(endpoint.path),
        })),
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
      setError(null);
      setLastPath(action.path);

      try {
        const bodyOverride = bodyOverrides[action.id];
        const payload = await runMlAction(action, bodyOverride);
        setResult(payload);
        if (payload.status >= 200 && payload.status < 300) {
          await refreshStatuses();
        }
      } catch (runError) {
        setResult(null);
        setError(runError instanceof Error ? runError.message : "Request failed");
      } finally {
        setRunningId(null);
      }
    },
    [bodyOverrides, refreshStatuses],
  );

  const statusClass = useMemo(() => {
    if (!result) {
      return "";
    }
    if (result.status >= 200 && result.status < 300) {
      return "text-emerald-600 dark:text-emerald-400";
    }
    if (result.status >= 400) {
      return "text-destructive";
    }
    return "text-muted-foreground";
  }, [result]);

  const isAdmin = userHasMinRole(userRoles, "admin");

  return (
    <div className="space-y-6">
      <section className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div className="space-y-2">
          <div className="flex items-center gap-2">
            <BrainCircuit className="size-5 text-primary" />
            <h1 className="text-3xl font-semibold tracking-tight">Machine learning</h1>
          </div>
          <p className="max-w-2xl text-muted-foreground">
            Build training datasets, train LSTM pollution forecasts, and run Random
            Forest health risk classification with red-zone export.
          </p>
          <p className="text-sm text-muted-foreground">
            Your roles: {userRoles.length > 0 ? userRoles.join(", ") : "none detected"}
            {!isAdmin ? " · training jobs require admin" : null}
          </p>
        </div>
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
          Refresh artifacts
        </Button>
      </section>

      {error ? (
        <Alert variant="destructive">
          <CircleAlert className="size-4" />
          <AlertTitle>Operation failed</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}

      <Card className="border-border/70">
        <CardContent className="flex flex-wrap items-center gap-x-4 gap-y-2 py-4 text-sm text-muted-foreground">
          <span>
            Individual endpoint presets are also available under{" "}
            <Link
              href="/tests/ml"
              className="font-medium text-primary underline-offset-4 hover:underline"
            >
              API tests → Machine learning
            </Link>
            .
          </span>
          <span>
            View experiment runs and promote models from{" "}
            <Link
              href="/mlops"
              className="font-medium text-primary underline-offset-4 hover:underline"
            >
              MLOps
            </Link>
            .
          </span>
        </CardContent>
      </Card>

      <section className="grid gap-4 md:grid-cols-3">
        {statuses.map((artifact) => (
          <StatusCard
            key={artifact.id}
            artifact={artifact}
            isRefreshing={isRefreshingStatus}
          />
        ))}
      </section>

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <Tabs defaultValue="jobs" className="space-y-4">
          <TabsList>
            <TabsTrigger value="jobs">Job catalog</TabsTrigger>
            <TabsTrigger value="dataset">Dataset</TabsTrigger>
            <TabsTrigger value="lstm">LSTM</TabsTrigger>
            <TabsTrigger value="random-forest">Risk classifier</TabsTrigger>
          </TabsList>

          <TabsContent value="jobs" className="space-y-4">
            <Card className="border-border/70">
              <CardHeader>
                <CardTitle>Registered ML jobs</CardTitle>
                <CardDescription>
                  Batch endpoints exposed by the REST API (`GET /api/ml/jobs`)
                </CardDescription>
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
                      <span className="font-mono text-xs text-muted-foreground">
                        {job.method} {job.path}
                      </span>
                    </div>
                  </div>
                ))}
              </CardContent>
            </Card>
          </TabsContent>

          {ML_JOB_SECTIONS.map((section) => (
            <TabsContent key={section.id} value={section.id} className="space-y-4">
              <JobSectionCard
                section={section}
                userRoles={userRoles}
                runningId={runningId}
                bodyOverrides={bodyOverrides}
                onBodyChange={(actionId, value) =>
                  setBodyOverrides((current) => ({ ...current, [actionId]: value }))
                }
                onRun={(action) => void handleRun(action)}
              />
            </TabsContent>
          ))}
        </Tabs>

        <Card className="border-border/70 xl:sticky xl:top-6 xl:self-start">
          <CardHeader>
            <CardTitle>Response</CardTitle>
            <CardDescription>
              {lastPath ? lastPath : "Run a job to see results"}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {result ? (
              <>
                <div className="flex flex-wrap items-center gap-3 text-sm">
                  <span className={cn("font-medium", statusClass)}>
                    {result.status} {result.statusText}
                  </span>
                  <span className="text-muted-foreground">{result.durationMs} ms</span>
                  {result.contentType ? (
                    <span className="truncate font-mono text-xs text-muted-foreground">
                      {result.contentType}
                    </span>
                  ) : null}
                </div>
                {result.body ? (
                  <pre className="max-h-[70vh] overflow-auto rounded-lg bg-muted/40 p-3 font-mono text-xs leading-relaxed">
                    {result.body}
                  </pre>
                ) : (
                  <p className="text-sm text-muted-foreground">Empty body</p>
                )}
              </>
            ) : (
              <p className="text-sm text-muted-foreground">
                Job responses appear here with status, timing, and formatted JSON when
                applicable.
              </p>
            )}
            {result && result.status >= 400 ? (
              <div className="flex items-start gap-2 text-sm text-destructive">
                <CircleX className="mt-0.5 size-4 shrink-0" />
                <span>Check request body, artifact paths, and server logs.</span>
              </div>
            ) : null}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
