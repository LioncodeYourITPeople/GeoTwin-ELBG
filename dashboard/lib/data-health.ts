import type { DataHealthReport } from "@/lib/data-health-types";

export async function fetchDataHealth(): Promise<DataHealthReport> {
  const response = await fetch("/api/backend/api/platform/data-health", {
    cache: "no-store",
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Data health check failed (${response.status})`);
  }
  return (await response.json()) as DataHealthReport;
}

export const DATA_HEALTH_ACTION_BODIES: Record<string, string> = {
  "backfill-cams": JSON.stringify({ sources: ["cams"], resume: true, build_dataset: false }),
  "build-dataset": JSON.stringify({
    pilot_cases: ["nestos", "sandanski"],
    freq: "6h",
    strict_quality: false,
  }),
  "train-lstm": JSON.stringify({
    lookback_steps: 24,
    forecast_steps: 12,
    max_epochs: 100,
  }),
  "train-rf": JSON.stringify({
    n_estimators: 200,
    max_depth: 12,
    random_state: 42,
  }),
  "run-cams": "{}",
};
