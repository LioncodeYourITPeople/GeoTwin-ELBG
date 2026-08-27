import { fetchJob, fetchJobResult } from "@/lib/jobs";
import {
  TERMINAL_JOB_STATUSES,
  type JobDetail,
  type JobResultResponse,
} from "@/lib/job-types";

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => {
    window.setTimeout(resolve, ms);
  });
}

export type TrackedJobState = {
  jobId: number;
  status: string;
  detail: JobDetail | null;
  result: JobResultResponse | null;
  error: string | null;
};

/** Extract a human-readable error from a stored job result payload. */
export function jobResultErrorMessage(payload: unknown): string | null {
  if (!payload || typeof payload !== "object") {
    return null;
  }
  const record = payload as Record<string, unknown>;
  if (typeof record.error === "string" && record.error.trim()) {
    const type = typeof record.error_type === "string" ? record.error_type : null;
    return type ? `${type}: ${record.error}` : record.error;
  }
  if (record.ok === false) {
    return "Job failed without an error message";
  }
  return null;
}

export async function waitForJob(
  jobId: number,
  options?: {
    intervalMs?: number;
    timeoutMs?: number;
    onUpdate?: (state: TrackedJobState) => void;
    signal?: AbortSignal;
  },
): Promise<TrackedJobState> {
  const intervalMs = options?.intervalMs ?? 3_000;
  const timeoutMs = options?.timeoutMs ?? 4 * 60 * 60 * 1000;
  const deadline = Date.now() + timeoutMs;

  let detail: JobDetail | null = null;
  while (Date.now() < deadline) {
    if (options?.signal?.aborted) {
      throw new DOMException("Aborted", "AbortError");
    }
    detail = await fetchJob(jobId);
    const state: TrackedJobState = {
      jobId,
      status: detail.status,
      detail,
      result: null,
      error: null,
    };
    options?.onUpdate?.(state);
    if (TERMINAL_JOB_STATUSES.has(detail.status)) {
      let result: JobResultResponse | null = null;
      try {
        result = await fetchJobResult(jobId);
      } catch {
        result = null;
      }
      const fromPayload = jobResultErrorMessage(result?.result);
      const failed =
        detail.status === "failed" ||
        detail.status === "cancelled" ||
        detail.status === "aborted";
      const finalState: TrackedJobState = {
        ...state,
        result,
        error: failed
          ? fromPayload ?? `Job ${jobId} ended with status ${detail.status}`
          : fromPayload,
      };
      options?.onUpdate?.(finalState);
      return finalState;
    }
    await sleep(intervalMs);
  }

  throw new Error(
    `Job ${jobId} did not finish within ${Math.round(timeoutMs / 60_000)} minutes.`,
  );
}

function unwrapJobPayload<T>(payload: unknown): T {
  if (
    payload &&
    typeof payload === "object" &&
    "result" in payload &&
    (payload as { result: unknown }).result !== undefined
  ) {
    return (payload as { result: T }).result;
  }
  return payload as T;
}

/** Unwrap enqueue envelope: if body has job_id + queued, poll until done and return result payload. */
export async function resolveQueuedResult<T>(
  body: unknown,
  options?: {
    onUpdate?: (state: TrackedJobState) => void;
    signal?: AbortSignal;
  },
): Promise<{ enqueued: boolean; jobId: number | null; result: T }> {
  if (
    typeof body === "object" &&
    body !== null &&
    "job_id" in body &&
    typeof (body as { job_id: unknown }).job_id === "number" &&
    (body as { status?: string }).status === "queued"
  ) {
    const jobId = (body as { job_id: number }).job_id;
    const state = await waitForJob(jobId, options);
    if (state.error) {
      throw new Error(state.error);
    }
    if (state.status !== "succeeded") {
      throw new Error(`Job ${jobId} ended with status ${state.status}`);
    }
    return {
      enqueued: true,
      jobId,
      result: unwrapJobPayload<T>(state.result?.result),
    };
  }
  return { enqueued: false, jobId: null, result: body as T };
}
