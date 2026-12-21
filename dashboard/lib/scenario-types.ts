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
  baseline_pm10?: number;
  scenario_pm10?: number;
  delta_pm10?: number;
  delta_pm10_pct?: number | null;
  baseline_o3?: number;
  scenario_o3?: number;
  delta_o3?: number;
  delta_o3_pct?: number | null;
  baseline_risk_level: string | null;
  scenario_risk_level: string | null;
  risk_level_change: string | null;
  trend: string;
  longitude?: number | null;
  latitude?: number | null;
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
  job_id?: number | null;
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

export type SensitivityParameterSpec = {
  intervention_type: string;
  param_key: string;
  bounds?: number[];
};

export type SensitivityStudyRequest = {
  name: string;
  parameters: SensitivityParameterSpec[];
  methods: string[];
  oat_steps: number;
  sobol_samples: number;
  reference_percent: number;
  output_metric: string;
  ranking_method: string;
  pilot_cases: string[];
  forecast_horizons_hours: number[];
  history_days?: number;
};

export type ImpactInterval = {
  metric: string;
  point: number;
  lower: number;
  upper: number;
  level: number;
  n_samples: number | null;
  method: string;
};

export type QuantifiedImpact = {
  parameter: string;
  label: string;
  at_value: number;
  unit: string;
  absolute_delta_pm25: number;
  absolute_delta_no2: number;
  relative_delta_pm25_pct: number | null;
  relative_delta_no2_pct: number | null;
  elasticity: number | null;
  importance_share_pct: number | null;
  impact_intervals?: ImpactInterval[];
};

export type FactorRanking = {
  rank: number;
  factor_id: string;
  label: string;
  impact_pm25_pct: number | null;
  impact_pm25_abs: number;
  direction: string;
  confidence: string;
  score: number;
  importance_share_pct: number | null;
  impact_intervals?: ImpactInterval[];
};

export type OATCurve = {
  parameter: string;
  label: string;
  values: number[];
  outputs: number[];
  impact_outputs: Array<Record<string, number | null>>;
};

export type SensitivitySummary = {
  headline: string;
  bullets: string[];
  caveat: string;
  locale: string;
};

export type SensitivityStudyResponse = {
  study_id: string;
  name: string;
  status: string;
  started_at: string;
  finished_at: string | null;
  methods: string[];
  problem: Record<string, unknown>;
  metrics: Record<string, unknown>;
  errors: string[];
  warnings: string[];
  oat_result: { output_metric: string; curves: OATCurve[] } | null;
  sobol_result: Record<string, unknown> | null;
  quantified_impacts: QuantifiedImpact[];
  rankings: FactorRanking[];
  summary: SensitivitySummary | null;
  job_id?: number | null;
};

export type SensitivityStudySummary = {
  study_id: string;
  name: string;
  status: string;
  started_at: string;
  finished_at: string | null;
  methods: string[];
  headline: string | null;
};

export type SensitivityStudyListResponse = {
  studies: SensitivityStudySummary[];
};

export type LeverCovariateStatus = {
  lever_id: string;
  label: string;
  ready: boolean;
  columns_present: string[];
  columns_missing: string[];
  remediation: string;
};

export type SensitivityCovariateReadiness = {
  levers: LeverCovariateStatus[];
  all_ready: boolean;
  message: string | null;
  dataset_dir: string;
  source: string;
};
