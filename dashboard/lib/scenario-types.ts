/** Types mirroring rest/app/schemas/scenarios.py */

export type InterventionParamSchema = {
  type: string;
  min?: number;
  max?: number;
  required?: boolean;
  description?: string;
};

export type InterventionType = {
  type: string;
  label: string;
  description: string;
  params: Record<string, InterventionParamSchema>;
  target_columns: string[];
};

export type InterventionTypeListResponse = {
  interventions: InterventionType[];
};

export type ImpactSummary = {
  pilot_case: string;
  horizon_hours: number;
  baseline_pm25: number;
  scenario_pm25: number;
  delta_pm25: number;
  delta_pm25_pct: number | null;
  baseline_no2: number;
  scenario_no2: number;
  delta_no2: number;
  delta_no2_pct: number | null;
  baseline_risk_level: string | null;
  scenario_risk_level: string | null;
  risk_level_change: string | null;
  trend: string;
};

export type ScenarioRun = {
  run_id: string;
  scenario_name: string;
  status: string;
  started_at: string;
  finished_at: string | null;
  model_versions: Record<string, unknown>;
  metrics: Record<string, unknown>;
  errors: string[];
  warnings: string[];
  impacts: ImpactSummary[];
  baseline_metrics: Record<string, unknown>;
  scenario_metrics: Record<string, unknown>;
};

export type ScenarioRunDetail = ScenarioRun & {
  scenario_definition: Record<string, unknown>;
};

export type ScenarioRunListResponse = {
  runs: ScenarioRun[];
};

export type ScenarioCompareRequest = {
  baseline_run_id: string;
  scenario_run_ids: string[];
};

export type ScenarioComparisonEntry = {
  run_id: string;
  scenario_name: string;
  status: string;
  avg_delta_pm25: number | null;
  avg_delta_no2: number | null;
  improved_count: number;
  worsened_count: number;
  impacts: ImpactSummary[];
};

export type ScenarioCompareResponse = {
  baseline_run_id: string;
  baseline_scenario_name: string;
  entries: ScenarioComparisonEntry[];
  ranked_by_pm25_improvement: string[];
};

export type ScenarioRunRequest = {
  scenario: {
    name: string;
    description: string;
    interventions: Array<{
      type: string;
      pilot_cases: string[] | null;
      params: Record<string, unknown>;
    }>;
  };
  pilot_cases: string[];
  forecast_horizons_hours: number[];
  history_days?: number;
};
