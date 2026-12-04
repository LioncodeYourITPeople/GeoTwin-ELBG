"use client";

import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import {
  ListTodo,
  LoaderCircle,
  RefreshCw,
  RotateCcw,
  XCircle,
} from "lucide-react";
import { useTranslations } from "next-intl";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { buttonVariants } from "@/components/ui/button-variants";
import { PageHeader } from "@/components/page-header";
import {
  cancelJob,
  fetchJob,
  fetchJobLogs,
  fetchJobResult,
  fetchJobs,
  fetchWorkerLogs,
  fetchWorkerStatus,
  retryJob,
} from "@/lib/jobs";
import {
  formatDuration,
  jobDurationKind,
  jobDurationSeconds,
} from "@/lib/job-duration";
import { formatDataPath, stringifyForDisplay } from "@/lib/format-data-path";
import { TERMINAL_JOB_STATUSES, type JobItem, type WorkerStatus } from "@/lib/job-types";
import { cn } from "@/lib/utils";

const STATUS_OPTIONS = ["", "todo", "doing", "succeeded", "failed", "cancelled", "aborted"] as const;
type LogScope = "job" | "worker";

function statusBadgeClass(status: string): string {
  switch (status) {
    case "succeeded":
      return "border-emerald-500/40 bg-emerald-500/10 text-emerald-800 dark:text-emerald-300";
    case "doing":
    case "todo":
      return "border-sky-500/40 bg-sky-500/10 text-sky-900 dark:text-sky-200";
    case "failed":
    case "aborted":
      return "border-red-500/40 bg-red-500/10 text-red-800 dark:text-red-300";
    case "cancelled":
      return "border-amber-500/40 bg-amber-500/10 text-amber-900 dark:text-amber-200";
    default:
      return "border-border bg-muted text-muted-foreground";
  }
}

function shortTask(name: string): string {
  const parts = name.split(":");
  return parts[parts.length - 1] || name;
}

function domainLink(job: JobItem): string | null {
  const args = job.args || {};
  if (job.task_name.includes("execute_scenario_run") && typeof args.run_id === "string") {
    return `/scenarios?run=${encodeURIComponent(args.run_id)}`;
  }
  if (job.task_name.includes("execute_sensitivity_study") && typeof args.study_id === "string") {
    return `/scenarios/sensitivity?study=${encodeURIComponent(args.study_id)}`;
  }
  return null;
}

function jobIdFromSearchParams(searchParams: ReturnType<typeof useSearchParams>): number | null {
  const raw = searchParams.get("job");
  if (!raw) {
    return null;
  }
  const id = Number.parseInt(raw, 10);
  return Number.isFinite(id) ? id : null;
}

export type JobsPanelProps = {
  /** From the server `searchParams` so SSR matches the first client paint. */
  initialSelectedJobId?: number | null;
};

function JobsPanelInner({
  initialSelectedJobId = null,
  urlJobId = null,
}: JobsPanelProps & { urlJobId?: number | null }) {
  const t = useTranslations("jobs");
  const tc = useTranslations("common");
  const [jobs, setJobs] = useState<JobItem[]>([]);
  const [total, setTotal] = useState(0);
  const [worker, setWorker] = useState<WorkerStatus | null>(null);
  const [statusFilter, setStatusFilter] = useState("");
  const [selectedId, setSelectedId] = useState<number | null>(initialSelectedJobId);
  const [resultJson, setResultJson] = useState<string | null>(null);
  const [resultError, setResultError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [logScope, setLogScope] = useState<LogScope>("job");
  const [logLines, setLogLines] = useState<string[]>([]);
  const [logTruncated, setLogTruncated] = useState(false);
  const [logsLoading, setLogsLoading] = useState(false);
  const [logsRefreshing, setLogsRefreshing] = useState(false);
  const [clockMs, setClockMs] = useState(() => Date.now());
  const logPreRef = useRef<HTMLPreElement>(null);
  const logScrollRestoreRef = useRef<{ top: number } | { toBottom: true } | null>(null);

  const refresh = useCallback(async () => {
    try {
      const [list, workerStatus] = await Promise.all([
        fetchJobs({ status: statusFilter || undefined, limit: 100 }),
        fetchWorkerStatus(),
      ]);
      setJobs(list.jobs);
      setTotal(list.total);
      setWorker(workerStatus);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }, [statusFilter]);

  useEffect(() => {
    // Intentional fetch on mount / filter change; refresh() owns loading state.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void refresh();
  }, [refresh]);

  useEffect(() => {
    const hasActive = jobs.some((j) => j.status === "todo" || j.status === "doing");
    if (!hasActive) {
      return;
    }
    const interval = window.setInterval(() => {
      void refresh();
    }, 5_000);
    return () => window.clearInterval(interval);
  }, [jobs, refresh]);

  const loadJobResult = useCallback(async (jobId: number) => {
    try {
      const payload = await fetchJobResult(jobId);
      const { jobResultErrorMessage } = await import("@/lib/job-tracker");
      setResultError(jobResultErrorMessage(payload.result));
      setResultJson(stringifyForDisplay(payload.result ?? {}));
    } catch {
      setResultJson(null);
      setResultError(null);
    }
  }, []);

  const loadLogs = useCallback(
    async (scopeOverride?: LogScope, options?: { silent?: boolean }) => {
      const scope = scopeOverride ?? logScope;
      const silent = options?.silent ?? false;
      const el = logPreRef.current;
      if (el) {
        const atBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 24;
        logScrollRestoreRef.current = atBottom ? { toBottom: true } : { top: el.scrollTop };
      }
      if (!silent) {
        if (logLines.length === 0) {
          setLogsLoading(true);
        } else {
          setLogsRefreshing(true);
        }
      }
      try {
        if (scope === "worker") {
          const data = await fetchWorkerLogs(300);
          const text = data.lines.join("\n");
          setLogLines((prev) => (prev.join("\n") === text ? prev : data.lines));
          setLogTruncated(data.truncated);
        } else if (selectedId != null) {
          const data = await fetchJobLogs(selectedId, 200);
          const text = data.lines.join("\n");
          setLogLines((prev) => (prev.join("\n") === text ? prev : data.lines));
          setLogTruncated(data.truncated);
        } else {
          setLogLines([]);
          setLogTruncated(false);
        }
      } catch {
        if (!silent) {
          setLogLines([]);
          setLogTruncated(false);
        }
      } finally {
        if (!silent) {
          setLogsLoading(false);
          setLogsRefreshing(false);
        }
      }
    },
    [logScope, logLines.length, selectedId],
  );

  useLayoutEffect(() => {
    const pending = logScrollRestoreRef.current;
    const el = logPreRef.current;
    if (!pending || !el) {
      return;
    }
    logScrollRestoreRef.current = null;
    if ("toBottom" in pending) {
      el.scrollTop = el.scrollHeight;
    } else {
      el.scrollTop = pending.top;
    }
  }, [logLines]);

  useEffect(() => {
    if (urlJobId == null) {
      return;
    }
    // Client navigations to /jobs?job=…
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setSelectedId(urlJobId);
  }, [urlJobId]);

  useEffect(() => {
    const needsClock = jobs.some((job) => job.status === "todo" || job.status === "doing");
    if (!needsClock) {
      return;
    }
    const interval = window.setInterval(() => {
      setClockMs(Date.now());
    }, 1_000);
    return () => window.clearInterval(interval);
  }, [jobs]);

  useEffect(() => {
    if (selectedId == null) {
      return;
    }
    const row = jobs.find((j) => j.id === selectedId);
    if (row && TERMINAL_JOB_STATUSES.has(row.status)) {
      return;
    }
    const refreshSelected = async () => {
      try {
        const detail = await fetchJob(selectedId);
        setJobs((prev) => {
          const index = prev.findIndex((j) => j.id === selectedId);
          if (index < 0) {
            return prev;
          }
          const next = [...prev];
          next[index] = {
            ...next[index],
            status: detail.status,
            attempts: detail.attempts,
            abort_requested: detail.abort_requested,
            queued_at: detail.queued_at,
            started_at: detail.started_at,
            finished_at: detail.finished_at,
            duration_seconds: detail.duration_seconds,
          };
          return next;
        });
        if (TERMINAL_JOB_STATUSES.has(detail.status)) {
          await loadJobResult(selectedId);
        }
      } catch {
        /* ignore poll errors */
      }
      await loadLogs(undefined, { silent: true });
    };
    void refreshSelected();
    const interval = window.setInterval(() => {
      void refreshSelected();
    }, 3_000);
    return () => window.clearInterval(interval);
    // `jobs` is read once to skip polling a finished row. Including it would
    // reset the interval on every status update.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedId, loadJobResult, loadLogs]);

  async function onCancel(jobId: number) {
    if (!window.confirm(t("confirm_cancel", { id: jobId }))) {
      return;
    }
    setBusyId(jobId);
    setSuccess(null);
    setError(null);
    try {
      const response = await cancelJob(jobId);
      if (!response.ok) {
        setError(response.detail ?? t("cancel_failed", { id: jobId }));
        return;
      }
      if (response.status === "cancelled") {
        setSuccess(t("cancelled", { id: jobId }));
      } else {
        setSuccess(t("cancel_abort_requested", { id: jobId }));
      }
      setJobs((prev) =>
        prev.map((job) =>
          job.id === jobId
            ? {
                ...job,
                status: response.status ?? job.status,
                abort_requested:
                  response.status === "doing" || job.abort_requested,
              }
            : job,
        ),
      );
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusyId(null);
    }
  }

  async function onRetry(jobId: number) {
    if (!window.confirm(t("confirm_retry", { id: jobId }))) {
      return;
    }
    setBusyId(jobId);
    setSuccess(null);
    try {
      await retryJob(jobId);
      setSuccess(t("retried", { id: jobId }));
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusyId(null);
    }
  }

  async function onSelect(job: JobItem) {
    setSelectedId(job.id);
    setResultJson(null);
    setResultError(null);
    setLogScope("job");
    if (TERMINAL_JOB_STATUSES.has(job.status)) {
      await loadJobResult(job.id);
    }
    await loadLogs();
  }

  const selected = jobs.find((j) => j.id === selectedId) ?? null;

  return (
    <div className="space-y-6">
      <PageHeader
        icon={ListTodo}
        title={t("page_title")}
        description={t("page_desc")}
        actions={
          <Button type="button" variant="outline" size="sm" onClick={() => void refresh()}>
            <RefreshCw className="size-4" />
            {tc("refresh")}
          </Button>
        }
      />

      {error ? (
        <Alert variant="destructive">
          <AlertTitle>{tc("error")}</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}
      {success ? (
        <Alert>
          <AlertTitle>{tc("success")}</AlertTitle>
          <AlertDescription>{success}</AlertDescription>
        </Alert>
      ) : null}

      <section className="rounded-lg border border-border/70 bg-card/40 p-4 text-sm">
        <div className="flex flex-wrap items-center gap-3">
          <span className="font-medium">{t("worker")}</span>
          <span
            className={cn(
              "rounded-md border px-2 py-0.5 text-xs",
              worker?.running
                ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-800"
                : "border-amber-500/40 bg-amber-500/10 text-amber-900",
            )}
          >
            {worker?.running ? t("worker_running", { pid: worker.pid ?? "—" }) : t("worker_stopped")}
          </span>
          <span className="text-xs text-muted-foreground">{t("logs_view_below")}</span>
        </div>
      </section>

      <div className="flex flex-wrap items-center gap-3">
        <label className="text-sm text-muted-foreground" htmlFor="job-status-filter">
          {t("filter_status")}
        </label>
        <select
          id="job-status-filter"
          className="rounded-md border border-border bg-background px-2 py-1.5 text-sm"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
        >
          {STATUS_OPTIONS.map((value) => (
            <option key={value || "all"} value={value}>
              {value || t("status_all")}
            </option>
          ))}
        </select>
        <span className="text-xs text-muted-foreground">{t("showing", { count: jobs.length, total })}</span>
      </div>

      <div className="overflow-x-auto rounded-lg border border-border/70">
        <table className="w-full min-w-[800px] text-left text-sm">
          <thead className="bg-muted/40 text-xs uppercase tracking-wide text-muted-foreground">
            <tr>
              <th className="px-3 py-2">{t("col_id")}</th>
              <th className="px-3 py-2">{t("col_task")}</th>
              <th className="px-3 py-2">{t("col_status")}</th>
              <th className="px-3 py-2">{t("col_duration")}</th>
              <th className="px-3 py-2">{t("col_queue")}</th>
              <th className="px-3 py-2">{t("col_attempts")}</th>
              <th className="px-3 py-2">{t("col_actions")}</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr>
                <td colSpan={7} className="px-3 py-8 text-center text-muted-foreground">
                  <LoaderCircle className="mx-auto size-5 animate-spin" />
                </td>
              </tr>
            ) : jobs.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-3 py-8 text-center text-muted-foreground">
                  {t("empty")}
                </td>
              </tr>
            ) : (
              jobs.map((job) => {
                const link = domainLink(job);
                const canCancel = job.status === "todo" || job.status === "doing";
                const canRetry =
                  job.status === "failed" || job.status === "cancelled" || job.status === "aborted";
                const durationKind = jobDurationKind(job);
                const durationLabel =
                  durationKind === "queued"
                    ? t("duration_queued")
                    : durationKind === "run"
                      ? t("duration_running")
                      : t("duration_elapsed");
                const durationText = formatDuration(jobDurationSeconds(job, clockMs));
                return (
                  <tr
                    key={job.id}
                    role="button"
                    tabIndex={0}
                    className={cn(
                      "border-t border-border/60 cursor-pointer hover:bg-muted/30",
                      selectedId === job.id && "bg-muted/40",
                    )}
                    onClick={() => void onSelect(job)}
                    onKeyDown={(event) => {
                      if (event.key === "Enter" || event.key === " ") {
                        event.preventDefault();
                        void onSelect(job);
                      }
                    }}
                  >
                    <td className="px-3 py-2 font-mono text-xs">{job.id}</td>
                    <td className="px-3 py-2">
                      <div className="font-medium">{shortTask(job.task_name)}</div>
                      <div className="text-xs text-muted-foreground">{job.task_name}</div>
                      {link ? (
                        <Link
                          href={link}
                          className={cn(buttonVariants({ variant: "link", size: "sm" }), "h-auto px-0")}
                          onClick={(e) => e.stopPropagation()}
                        >
                          {t("open_result")}
                        </Link>
                      ) : null}
                    </td>
                    <td className="px-3 py-2">
                      <div className="flex flex-wrap items-center gap-1">
                        <span className={cn("rounded-md border px-2 py-0.5 text-xs", statusBadgeClass(job.status))}>
                          {job.status}
                        </span>
                        {job.abort_requested && job.status === "doing" ? (
                          <span className="rounded-md border border-amber-500/50 bg-amber-500/10 px-2 py-0.5 text-xs text-amber-900 dark:text-amber-200">
                            {t("abort_requested_badge")}
                          </span>
                        ) : null}
                      </div>
                    </td>
                    <td className="px-3 py-2 font-mono text-xs text-muted-foreground">
                      <span title={durationLabel}>{durationText}</span>
                    </td>
                    <td className="px-3 py-2 text-muted-foreground">{job.queue}</td>
                    <td className="px-3 py-2">{job.attempts}</td>
                    <td className="px-3 py-2">
                      <div className="flex flex-wrap gap-1">
                        {canCancel ? (
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            disabled={busyId === job.id}
                            onClick={(e) => {
                              e.stopPropagation();
                              void onCancel(job.id);
                            }}
                          >
                            <XCircle className="size-3.5" />
                            {t("cancel")}
                          </Button>
                        ) : null}
                        {canRetry ? (
                          <Button
                            type="button"
                            size="sm"
                            variant="outline"
                            disabled={busyId === job.id}
                            onClick={(e) => {
                              e.stopPropagation();
                              void onRetry(job.id);
                            }}
                          >
                            <RotateCcw className="size-3.5" />
                            {t("retry")}
                          </Button>
                        ) : null}
                      </div>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {selectedId != null ? (
        <section className="space-y-3 rounded-lg border border-border/70 p-4">
          <h2 className="text-sm font-semibold">{t("detail_title", { id: selectedId })}</h2>
          {selected ? (
            <div className="space-y-2 text-xs text-muted-foreground">
              <p>
                <span className="font-medium text-foreground">{t("detail_status")}</span>{" "}
                {selected.status}
                {selected.abort_requested ? (
                  <span className="ml-2 text-amber-800 dark:text-amber-200">
                    · {t("abort_requested_hint")}
                  </span>
                ) : null}
              </p>
              <p>
                <span className="font-medium text-foreground">{t("detail_duration")}</span>{" "}
                {formatDuration(jobDurationSeconds(selected, clockMs))}
                <span className="ml-1 text-muted-foreground">
                  ({jobDurationKind(selected) === "queued" ? t("duration_queued") : jobDurationKind(selected) === "run" ? t("duration_running") : t("duration_elapsed")})
                </span>
              </p>
              {selected.started_at ? (
                <p>
                  <span className="font-medium text-foreground">{t("detail_started")}</span>{" "}
                  {new Date(selected.started_at).toLocaleString()}
                </p>
              ) : null}
              {selected.finished_at ? (
                <p>
                  <span className="font-medium text-foreground">{t("detail_finished")}</span>{" "}
                  {new Date(selected.finished_at).toLocaleString()}
                </p>
              ) : null}
              <pre className="overflow-x-auto rounded-md bg-muted/40 p-3 text-xs text-foreground">
                {JSON.stringify(selected.args, null, 2)}
              </pre>
            </div>
          ) : (
            <p className="text-xs text-muted-foreground">{t("detail_not_in_list")}</p>
          )}
          {resultError ? (
            <Alert variant="destructive">
              <AlertTitle>{t("result_error")}</AlertTitle>
              <AlertDescription className="whitespace-pre-wrap">{resultError}</AlertDescription>
            </Alert>
          ) : null}
          {resultJson ? (
            <>
              <h3 className="text-sm font-medium">{t("result")}</h3>
              <pre className="max-h-96 overflow-auto rounded-md bg-muted/40 p-3 text-xs">{resultJson}</pre>
            </>
          ) : null}
          {selected && !TERMINAL_JOB_STATUSES.has(selected.status) ? (
            <p className="text-xs text-muted-foreground">{t("live_status_polling")}</p>
          ) : null}
        </section>
      ) : null}

      <section className="space-y-3 rounded-lg border border-border/70 p-4">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="text-sm font-semibold">{t("logs_panel_title")}</h2>
          <div className="flex gap-1 rounded-md border border-border p-0.5 text-xs">
            <button
              type="button"
              className={cn(
                "rounded px-2 py-1",
                logScope === "job" && selectedId != null && "bg-muted font-medium",
              )}
              disabled={selectedId == null}
              onClick={() => {
                setLogScope("job");
                void loadLogs("job");
              }}
            >
              {t("logs_scope_job")}
            </button>
            <button
              type="button"
              className={cn(
                "rounded px-2 py-1",
                logScope === "worker" && "bg-muted font-medium",
              )}
              onClick={() => {
                setLogScope("worker");
                void loadLogs("worker");
              }}
            >
              {t("logs_scope_worker")}
            </button>
          </div>
          <Button
            type="button"
            size="sm"
            variant="outline"
            disabled={logsRefreshing}
            onClick={() => void loadLogs()}
          >
            <RefreshCw className={cn("size-3.5", logsRefreshing && "animate-spin")} />
            {tc("refresh")}
          </Button>
        </div>
        {logTruncated ? (
          <p className="text-xs text-amber-700 dark:text-amber-300">{t("logs_truncated")}</p>
        ) : null}
        {logsLoading && logLines.length === 0 ? (
          <LoaderCircle className="size-5 animate-spin text-muted-foreground" aria-hidden />
        ) : logLines.length ? (
          <pre
            ref={logPreRef}
            className="max-h-96 overflow-auto rounded-md bg-muted/40 p-3 font-mono text-[11px] leading-snug"
          >
            {logLines.join("\n")}
          </pre>
        ) : (
          <p className="text-sm text-muted-foreground">{t("logs_empty")}</p>
        )}
        {worker?.log_file ? (
          <p className="text-[11px] text-muted-foreground">
            {t("log_file", { path: formatDataPath(worker.log_file) })}
          </p>
        ) : null}
      </section>
    </div>
  );
}

export function JobsPanel({ initialSelectedJobId = null }: JobsPanelProps) {
  const searchParams = useSearchParams();
  const urlJobId = jobIdFromSearchParams(searchParams);
  const resolvedInitial = initialSelectedJobId ?? urlJobId;
  return (
    <JobsPanelInner initialSelectedJobId={resolvedInitial} urlJobId={urlJobId} />
  );
}
