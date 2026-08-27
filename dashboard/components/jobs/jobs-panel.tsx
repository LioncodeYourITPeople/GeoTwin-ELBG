"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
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
  fetchJobResult,
  fetchJobs,
  fetchWorkerStatus,
  retryJob,
} from "@/lib/jobs";
import { TERMINAL_JOB_STATUSES, type JobItem, type WorkerStatus } from "@/lib/job-types";
import { cn } from "@/lib/utils";

const STATUS_OPTIONS = ["", "todo", "doing", "succeeded", "failed", "cancelled", "aborted"] as const;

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

export function JobsPanel() {
  const t = useTranslations("jobs");
  const tc = useTranslations("common");
  const [jobs, setJobs] = useState<JobItem[]>([]);
  const [total, setTotal] = useState(0);
  const [worker, setWorker] = useState<WorkerStatus | null>(null);
  const [statusFilter, setStatusFilter] = useState("");
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [resultJson, setResultJson] = useState<string | null>(null);
  const [resultError, setResultError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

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

  async function onCancel(jobId: number) {
    if (!window.confirm(t("confirm_cancel", { id: jobId }))) {
      return;
    }
    setBusyId(jobId);
    setSuccess(null);
    try {
      await cancelJob(jobId);
      setSuccess(t("cancelled", { id: jobId }));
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
    if (!TERMINAL_JOB_STATUSES.has(job.status)) {
      return;
    }
    try {
      const payload = await fetchJobResult(job.id);
      const { jobResultErrorMessage } = await import("@/lib/job-tracker");
      setResultError(jobResultErrorMessage(payload.result));
      setResultJson(JSON.stringify(payload.result ?? {}, null, 2));
    } catch {
      setResultJson(null);
      setResultError(null);
    }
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
          {worker?.log_file ? (
            <span className="text-muted-foreground">{t("log_file", { path: worker.log_file })}</span>
          ) : null}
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
        <table className="w-full min-w-[720px] text-left text-sm">
          <thead className="bg-muted/40 text-xs uppercase tracking-wide text-muted-foreground">
            <tr>
              <th className="px-3 py-2">{t("col_id")}</th>
              <th className="px-3 py-2">{t("col_task")}</th>
              <th className="px-3 py-2">{t("col_status")}</th>
              <th className="px-3 py-2">{t("col_queue")}</th>
              <th className="px-3 py-2">{t("col_attempts")}</th>
              <th className="px-3 py-2">{t("col_actions")}</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr>
                <td colSpan={6} className="px-3 py-8 text-center text-muted-foreground">
                  <LoaderCircle className="mx-auto size-5 animate-spin" />
                </td>
              </tr>
            ) : jobs.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-3 py-8 text-center text-muted-foreground">
                  {t("empty")}
                </td>
              </tr>
            ) : (
              jobs.map((job) => {
                const link = domainLink(job);
                const canCancel = job.status === "todo" || job.status === "doing";
                const canRetry =
                  job.status === "failed" || job.status === "cancelled" || job.status === "aborted";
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
                      <span className={cn("rounded-md border px-2 py-0.5 text-xs", statusBadgeClass(job.status))}>
                        {job.status}
                      </span>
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

      {selected ? (
        <section className="space-y-3 rounded-lg border border-border/70 p-4">
          <h2 className="text-sm font-semibold">{t("detail_title", { id: selected.id })}</h2>
          <pre className="overflow-x-auto rounded-md bg-muted/40 p-3 text-xs">
            {JSON.stringify(selected.args, null, 2)}
          </pre>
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
        </section>
      ) : null}
    </div>
  );
}
