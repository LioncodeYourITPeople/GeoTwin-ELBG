export type FlowStepResult = {
  step: string;
  status: "ok" | "failed" | "skipped";
  detail: string;
  duration_ms: number;
};

export type FlowTestReport = {
  started_at: string;
  finished_at: string;
  overall: "passed" | "failed" | "skipped";
  steps: FlowStepResult[];
  historization: Record<string, string>;
  entities_seeded: number;
  subscriptions_registered: number;
};

export type ObservationHistoryItem = {
  id: number;
  entity_id: string;
  entity_type: string;
  observed_at: string;
  source: string;
  created_at: string;
  payload: Record<string, unknown>;
};

export type ObservationHistoryResponse = {
  items: ObservationHistoryItem[];
};

export type HistorizationStatus = {
  timescale: string;
  postgis: string;
};
