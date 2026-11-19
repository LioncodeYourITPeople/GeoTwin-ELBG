export type PipelineGraphInfo = {
  name: string;
  description: string | null;
};

export type PipelineListResponse = {
  graphs: PipelineGraphInfo[];
};

export type PipelineEnqueueResponse = {
  job_id: number;
  task: string;
  action: string;
};

export async function fetchPipelineGraphs(): Promise<PipelineGraphInfo[]> {
  const response = await fetch("/api/backend/api/pipelines", { cache: "no-store" });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Pipeline list failed (${response.status})`);
  }
  const payload = (await response.json()) as PipelineListResponse;
  return payload.graphs;
}

export async function enqueuePipelineGraph(
  graphName: string,
): Promise<PipelineEnqueueResponse> {
  const response = await fetch(
    `/api/backend/api/pipelines/${encodeURIComponent(graphName)}`,
    { method: "POST", headers: { "Content-Type": "application/json" } },
  );
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Pipeline run failed (${response.status})`);
  }
  return (await response.json()) as PipelineEnqueueResponse;
}