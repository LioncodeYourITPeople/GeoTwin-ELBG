export type JobStatus =
  | "todo"
  | "doing"
  | "succeeded"
  | "failed"
  | "cancelled"
  | "aborting"
  | "aborted";

export type JobItem = {
  id: number;
  status: JobStatus | string;
  task_name: string;
  queue: string;
  priority: number;
  attempts: number;
  scheduled_at: string | null;
  queued_at: string | null;
  started_at: string | null;
  finished_at: string | null;
  duration_seconds: number | null;
  abort_requested: boolean;
  args: Record<string, unknown>;
  lock: string | null;
  queueing_lock: string | null;
};

export type JobListResponse = {
  jobs: JobItem[];
  total: number;
};

export type JobDetail = JobItem & {
  result_available: boolean;
  result_ref: string | null;
};

export type JobResultResponse = {
  job_id: number;
  task_name: string;
  status: string;
  result: Record<string, unknown> | null;
};

export type JobActionResponse = {
  job_id: number;
  ok: boolean;
  status: string | null;
  detail: string | null;
};

export type WorkerStatus = {
  running: boolean;
  pid: number | null;
  log_file: string;
  state_dir: string;
  jobs_app: string;
};

export type WorkerLogResponse = {
  log_file: string;
  lines: string[];
  truncated: boolean;
};

export type JobEnqueueResponse = {
  job_id: number;
  status: "queued";
  task: string;
  action?: string | null;
  run_id?: string | null;
  study_id?: string | null;
  report_id?: string | null;
};

export const TERMINAL_JOB_STATUSES = new Set([
  "succeeded",
  "failed",
  "cancelled",
  "aborted",
]);

export function isJobEnqueueResponse(value: unknown): value is JobEnqueueResponse {
  return (
    typeof value === "object" &&
    value !== null &&
    "job_id" in value &&
    typeof (value as JobEnqueueResponse).job_id === "number" &&
    (value as JobEnqueueResponse).status === "queued"
  );
}
