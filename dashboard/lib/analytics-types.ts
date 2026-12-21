export type ChartDataPoint = {
  name: string;
  value: number;
  category?: string | null;
  metric?: string | null;
};

export type RegionalTrendPoint = {
  name: string;
  region: string;
  value: number;
  category?: string | null;
  metric?: string | null;
};

export type RegionalComparisonRow = {
  municipality: string;
  pilot_case: string;
  pm25_avg: number | null;
  no2_avg: number | null;
  pm10_avg: number | null;
  o3_avg: number | null;
  observations: number;
  raster_layers: number;
  live_entities: number;
  vulnerability_avg: number | null;
};

export type DashboardProfile = "admin" | "municipal" | "research";

export type AnalyticsSummary = {
  total_layers: number;
  total_historized_observations: number;
  open_datasets: number;
  live_entities: number;
  ingestion_jobs: number;
  pipeline_graphs: number;
  ml_artifacts_ready: number;
  ml_artifacts_total: number;
};

export const ANALYTICS_WINDOW_DAYS = [7, 14, 30, 90] as const;
export type AnalyticsWindowDays = (typeof ANALYTICS_WINDOW_DAYS)[number];
export const DEFAULT_ANALYTICS_WINDOW_DAYS: AnalyticsWindowDays = 30;

export type PlatformAnalytics = {
  profile: DashboardProfile;
  allowed_pilot_cases: string[];
  primary_pilot_case: string | null;
  window_days: number;
  summary: AnalyticsSummary;
  layers_by_indicator: ChartDataPoint[];
  historized_by_entity_type: ChartDataPoint[];
  live_by_entity_type: ChartDataPoint[];
  observations_by_day: ChartDataPoint[];
  ml_artifacts: ChartDataPoint[];
  data_models: ChartDataPoint[];
  ingestion_schedules: ChartDataPoint[];
  regional_observation_trends: RegionalTrendPoint[];
  regional_comparison: RegionalComparisonRow[];
  layers_by_pilot_region: ChartDataPoint[];
  pollutant_kpis: ChartDataPoint[];
  show_platform_operations: boolean;
};

export type MunicipalReportEntry = {
  report_id: string;
  pilot_case: string;
  municipality: string;
  report_type: string;
  generated_at: string;
  storage_key: string;
  content_type: string;
  size_bytes: number;
};

export type MunicipalReportList = {
  items: MunicipalReportEntry[];
};

export type KpiEvidenceItem = {
  id: string;
  label: string;
  value: number | string;
  period?: string | null;
  target?: string | null;
  detail?: string | null;
};

export type KpiRepositoryAssets = {
  open_datasets: number;
  pipeline_graphs: number;
  ingestion_jobs: number;
  ml_artifacts_ready: number;
  ml_artifacts_total: number;
};

export type KpiEvidence = {
  generated_at: string;
  kpis: KpiEvidenceItem[];
  repository_assets: KpiRepositoryAssets;
};
