import "server-only";

import { backendJson } from "@/lib/backend";
import type { MunicipalReportList, PlatformAnalytics } from "@/lib/analytics-types";
import { DEFAULT_ANALYTICS_WINDOW_DAYS } from "@/lib/analytics-types";

export type AnalyticsLoadResult = {
  analytics: PlatformAnalytics;
  error: string | null;
};

const EMPTY_ANALYTICS: PlatformAnalytics = {
  profile: "research",
  allowed_pilot_cases: [],
  primary_pilot_case: null,
  window_days: DEFAULT_ANALYTICS_WINDOW_DAYS,
  summary: {
    total_layers: 0,
    total_historized_observations: 0,
    open_datasets: 0,
    live_entities: 0,
    ingestion_jobs: 0,
    pipeline_graphs: 0,
    ml_artifacts_ready: 0,
    ml_artifacts_total: 0,
  },
  layers_by_indicator: [],
  historized_by_entity_type: [],
  live_by_entity_type: [],
  observations_by_day: [],
  ml_artifacts: [],
  data_models: [],
  ingestion_schedules: [],
  regional_observation_trends: [],
  regional_comparison: [],
  layers_by_pilot_region: [],
  pollutant_kpis: [],
  show_platform_operations: false,
};

export async function loadPlatformAnalytics(): Promise<AnalyticsLoadResult> {
  try {
    const analytics = await backendJson<PlatformAnalytics>("/api/platform/analytics");
    return { analytics, error: null };
  } catch (error) {
    const message =
      error instanceof Error ? error.message : "Could not load analytics data";
    console.error("[analytics] Failed to load platform analytics:", message);
    return { analytics: EMPTY_ANALYTICS, error: message };
  }
}

export async function loadMunicipalReports(): Promise<MunicipalReportList> {
  try {
    return await backendJson<MunicipalReportList>("/api/platform/reports");
  } catch {
    return { items: [] };
  }
}
