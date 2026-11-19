import type { JobItem } from "@/lib/job-types";

export function formatDuration(seconds: number | null | undefined): string {
  if (seconds == null || !Number.isFinite(seconds)) {
    return "—";
  }
  const total = Math.max(0, Math.round(seconds));
  if (total < 60) {
    return `${total}s`;
  }
  const minutes = Math.floor(total / 60);
  const remSec = total % 60;
  if (minutes < 60) {
    return remSec > 0 ? `${minutes}m ${remSec}s` : `${minutes}m`;
  }
  const hours = Math.floor(minutes / 60);
  const remMin = minutes % 60;
  return remMin > 0 ? `${hours}h ${remMin}m` : `${hours}h`;
}

/** Live duration for queued or running jobs; settled value otherwise. */
export function jobDurationSeconds(job: JobItem, nowMs = Date.now()): number | null {
  if (job.started_at) {
    const start = Date.parse(job.started_at);
    if (!Number.isFinite(start)) {
      return job.duration_seconds ?? null;
    }
    if (job.finished_at) {
      const end = Date.parse(job.finished_at);
      if (Number.isFinite(end)) {
        return Math.max(0, (end - start) / 1000);
      }
    }
    if (job.status === "doing") {
      return Math.max(0, (nowMs - start) / 1000);
    }
  }

  if (job.status === "todo") {
    const anchorRaw = job.scheduled_at ?? job.queued_at;
    if (anchorRaw) {
      const anchor = Date.parse(anchorRaw);
      if (Number.isFinite(anchor)) {
        return Math.max(0, (nowMs - anchor) / 1000);
      }
    }
  }

  return job.duration_seconds ?? null;
}

export type JobDurationKind = "run" | "queued" | "elapsed";

export function jobDurationKind(job: JobItem): JobDurationKind {
  if (job.status === "todo") {
    return "queued";
  }
  if (job.status === "doing" && job.started_at) {
    return "run";
  }
  if (job.started_at) {
    return "run";
  }
  return "elapsed";
}