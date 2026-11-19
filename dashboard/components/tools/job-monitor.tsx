"use client";

import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import Link from "next/link";
import { LoaderCircle } from "lucide-react";
import { useTranslations } from "next-intl";

import { buttonVariants } from "@/components/ui/button-variants";
import { fetchJob, fetchJobLogs } from "@/lib/jobs";
import { TERMINAL_JOB_STATUSES } from "@/lib/job-types";
import { cn } from "@/lib/utils";

type JobMonitorProps = {
  jobId: number;
  onDone?: (status: string) => void;
  className?: string;
};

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
    default:
      return "border-border bg-muted text-muted-foreground";
  }
}

export function JobMonitor({ jobId, onDone, className }: JobMonitorProps) {
  const t = useTranslations("jobs");
  const [status, setStatus] = useState<string>("todo");
  const [logLines, setLogLines] = useState<string[]>([]);
  const [polling, setPolling] = useState(true);
  const logPreRef = useRef<HTMLPreElement>(null);
  const logScrollRestoreRef = useRef<{ top: number } | { toBottom: true } | null>(null);

  const poll = useCallback(async () => {
    const el = logPreRef.current;
    if (el) {
      const atBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 24;
      logScrollRestoreRef.current = atBottom ? { toBottom: true } : { top: el.scrollTop };
    }
    try {
      const detail = await fetchJob(jobId);
      setStatus(detail.status);
      try {
        const logs = await fetchJobLogs(jobId, 80);
        const next = logs.lines.slice(-30);
        const text = next.join("\n");
        setLogLines((prev) => (prev.join("\n") === text ? prev : next));
      } catch {
        setLogLines([]);
      }
      if (TERMINAL_JOB_STATUSES.has(detail.status)) {
        setPolling(false);
        onDone?.(detail.status);
      }
    } catch {
      setPolling(false);
    }
  }, [jobId, onDone]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void poll();
  }, [poll]);

  useEffect(() => {
    if (!polling) {
      return;
    }
    const interval = window.setInterval(() => {
      void poll();
    }, 3_000);
    return () => window.clearInterval(interval);
  }, [poll, polling]);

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

  return (
    <div
      className={cn(
        "space-y-2 rounded-md border border-border/70 bg-muted/20 p-3 text-sm",
        className,
      )}
    >
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-medium">{t("monitor_title", { id: jobId })}</span>
        <span
          className={cn(
            "rounded-md border px-2 py-0.5 text-xs font-medium",
            statusBadgeClass(status),
          )}
        >
          {status}
        </span>
        {polling ? (
          <LoaderCircle className="size-4 animate-spin text-muted-foreground" aria-hidden />
        ) : null}
        <Link
          href={`/jobs?job=${jobId}`}
          className={buttonVariants({ variant: "link", size: "sm" })}
        >
          {t("monitor_open_full")}
        </Link>
      </div>
      {logLines.length ? (
        <pre
          ref={logPreRef}
          className="max-h-40 overflow-auto rounded bg-background/80 p-2 font-mono text-[11px] leading-snug"
        >
          {logLines.join("\n")}
        </pre>
      ) : (
        <p className="text-xs text-muted-foreground">{t("logs_empty")}</p>
      )}
    </div>
  );
}