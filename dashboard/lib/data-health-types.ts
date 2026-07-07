export type DataHealthStatus = "ok" | "warning" | "critical" | "unknown";
export type DataHealthOverall = "healthy" | "degraded" | "unhealthy";
export type DataHealthActionKind = "cli" | "api" | "link";

export type DataHealthAction = {
  id: string;
  label: string;
  description: string;
  kind: DataHealthActionKind;
  command?: string | null;
  href?: string | null;
  api_method?: string | null;
  api_path?: string | null;
  min_role?: string | null;
};

export type DataHealthCheck = {
  id: string;
  category: "ingestion" | "dataset" | "models" | "inference";
  label: string;
  status: DataHealthStatus;
  detail?: string | null;
  current?: string | null;
  required?: string | null;
  actions: DataHealthAction[];
};

export type PilotDataCoverage = {
  pilot_case: string;
  historized_aq_observations: number;
  live_inference_rows: number;
  dataset_rows: number;
  lstm_lookback_ready: boolean;
};

export type DataHealthReport = {
  overall: DataHealthOverall;
  checked_at: string;
  pilot_cases: string[];
  lookback_steps: number;
  checks: DataHealthCheck[];
  pilots: PilotDataCoverage[];
  scenario_ready: boolean;
  summary: string;
  live_inference_checked: boolean;
};
