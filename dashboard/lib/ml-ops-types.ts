export type MetricHistoryPoint = {
  step: number | null;
  value: number;
};

export type MlRun = {
  id: string;
  experiment_name: string;
  run_name: string | null;
  status: string;
  parent_run_id: string | null;
  created_at: string;
  ended_at: string | null;
  tags: Record<string, string>;
  params: Record<string, unknown>;
  metrics: Record<string, number>;
  metric_history?: Record<string, MetricHistoryPoint[]>;
  artifact_dir: string | null;
};

export type MlRunListResponse = {
  runs: MlRun[];
};

export type ModelVersion = {
  model_name: string;
  version: number;
  run_id: string;
  stage: string;
  artifact_dir: string;
  metrics_summary: Record<string, unknown>;
  manifest: Record<string, unknown>;
  service_status?: "operating" | "uncertain" | "malfunctioning" | null;
  created_at: string;
  promoted_at: string | null;
  promoted_by: string | null;
};

export type ModelVersionListResponse = {
  model_name: string;
  versions: ModelVersion[];
};

export type PromoteModelResponse = {
  model_name: string;
  version: number;
  stage: string;
  artifact_dir: string;
  canonical_dir: string | null;
  status: string;
};

export type MlOpsModelInfo = {
  id: string;
  label: string;
  tKey?: string;
  description: string;
  tDescKey?: string;
  metricLabel: string;
  tMetricKey?: string;
  metricKey: string;
};
