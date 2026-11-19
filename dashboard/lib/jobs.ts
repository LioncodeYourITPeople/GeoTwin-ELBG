import type {
  JobActionResponse,
  JobDetail,
  JobListResponse,
  JobResultResponse,
  WorkerLogResponse,
  WorkerStatus,
} from "@/lib/job-types";

async function parseError(response: Response): Promise<string> {
  const raw = await response.text();
  try {
    const parsed = JSON.parse(raw) as { detail?: string; error?: string };
    return parsed.detail ?? parsed.error ?? raw;
  } catch {
    return raw || `Request failed (${response.status})`;
  }
}

export async function fetchJobs(params?: {
  status?: string;
  task?: string;
  queue?: string;
  limit?: number;
}): Promise<JobListResponse> {
  const search = new URLSearchParams();
  if (params?.status) search.set("status", params.status);
  if (params?.task) search.set("task", params.task);
  if (params?.queue) search.set("queue", params.queue);
  if (params?.limit) search.set("limit", String(params.limit));
  const qs = search.toString();
  const response = await fetch(`/api/backend/api/jobs${qs ? `?${qs}` : ""}`, {
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return (await response.json()) as JobListResponse;
}

export async function fetchJob(jobId: number): Promise<JobDetail> {
  const response = await fetch(`/api/backend/api/jobs/${jobId}`, {
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return (await response.json()) as JobDetail;
}

export async function fetchJobResult(jobId: number): Promise<JobResultResponse> {
  const response = await fetch(`/api/backend/api/jobs/${jobId}/result`, {
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return (await response.json()) as JobResultResponse;
}

export async function cancelJob(jobId: number): Promise<JobActionResponse> {
  const response = await fetch(`/api/backend/api/jobs/${jobId}/cancel`, {
    method: "POST",
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return (await response.json()) as JobActionResponse;
}

export async function retryJob(jobId: number): Promise<JobActionResponse> {
  const response = await fetch(`/api/backend/api/jobs/${jobId}/retry`, {
    method: "POST",
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return (await response.json()) as JobActionResponse;
}

export async function fetchWorkerStatus(): Promise<WorkerStatus> {
  const response = await fetch("/api/backend/api/jobs/worker", {
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return (await response.json()) as WorkerStatus;
}

export async function fetchWorkerLogs(lines = 300): Promise<WorkerLogResponse> {
  const response = await fetch(
    `/api/backend/api/jobs/worker/logs?lines=${lines}`,
    { cache: "no-store" },
  );
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return (await response.json()) as WorkerLogResponse;
}

export async function fetchJobLogs(
  jobId: number,
  lines = 200,
): Promise<WorkerLogResponse> {
  const response = await fetch(
    `/api/backend/api/jobs/${jobId}/logs?lines=${lines}`,
    { cache: "no-store" },
  );
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return (await response.json()) as WorkerLogResponse;
}
