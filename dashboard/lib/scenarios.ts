/** Defaults and helpers for the policy scenario explorer. */

import type {
  InterventionParamSchema,
  SensitivityCovariateReadiness,
  SensitivityStudyListResponse,
  SensitivityStudyRequest,
  SensitivityStudyResponse,
  ScenarioRunRequest,
} from "@/lib/scenario-types";

export const PILOT_CASES = ["nestos", "sandanski"] as const;

export const FORECAST_HORIZONS = [48, 72] as const;

export const ALL_FORECAST_HORIZONS = [24, 48, 72] as const;

export const DEFAULT_HISTORY_DAYS = 90;

export const SCENARIO_DRAFT_STORAGE_KEY = "geotwin-scenario-draft-v1";

export const DEFAULT_SCENARIO_NAME = "Traffic reduction pilot";

export const DEFAULT_SCENARIO_DESCRIPTION =
  "Hypothetical mobility reduction to estimate air-quality impact.";

/** Sensible starter intervention for the run form. */
export const DEFAULT_INTERVENTION = {
  type: "traffic_reduction",
  pilot_cases: null as string[] | null,
  params: { percent: 20 },
};

export type ScenarioTemplate = {
  id: string;
  label: string;
  description: string;
  name: string;
  scenarioDescription: string;
  interventions: Array<{
    type: string;
    pilot_cases: string[] | null;
    params: Record<string, unknown>;
  }>;
};

export const SCENARIO_TEMPLATES: ScenarioTemplate[] = [
  {
    id: "traffic-20",
    label: "20% traffic reduction",
    description: "Moderate mobility reduction across pilot municipalities.",
    name: "20% traffic reduction",
    scenarioDescription: "Reduce road traffic by 20% to estimate air-quality benefits.",
    interventions: [
      { type: "traffic_reduction", pilot_cases: null, params: { percent: 20 } },
    ],
  },
  {
    id: "greening-10",
    label: "Greening +10% NDVI",
    description: "Increase vegetation cover via urban greening intervention.",
    name: "Urban greening +10%",
    scenarioDescription: "Boost NDVI by 10% to model vegetation cooling effects.",
    interventions: [
      { type: "greening", pilot_cases: null, params: { percent: 10 } },
    ],
  },
  {
    id: "industrial-15",
    label: "Industrial -15%",
    description: "Reduce industrial emissions proxy via satellite indicators.",
    name: "Industrial emissions -15%",
    scenarioDescription: "Cut industrial emission indicators by 15%.",
    interventions: [
      { type: "industrial_reduction", pilot_cases: null, params: { percent: 15 } },
    ],
  },
];

export type ScenarioFormDraft = {
  scenarioName: string;
  scenarioDescription: string;
  selectedPilots: string[];
  forecastHorizons: number[];
  historyDays: number;
  interventions: Array<{
    type: string;
    allPilots: boolean;
    pilot_cases: string[];
    params: Record<string, string>;
  }>;
};

export function defaultParamValues(
  paramSchemas: Record<string, InterventionParamSchema>,
): Record<string, string> {
  const values: Record<string, string> = {};
  for (const [key, schema] of Object.entries(paramSchemas)) {
    if (schema.type === "float") {
      const mid =
        schema.min !== undefined && schema.max !== undefined
          ? String((schema.min + schema.max) / 2)
          : schema.required
            ? "10"
            : "";
      values[key] = mid;
    } else if (schema.type === "list[str]") {
      values[key] = "primary, motorway";
    } else {
      values[key] = "";
    }
  }
  return values;
}

export function paramsFromObject(
  paramSchemas: Record<string, InterventionParamSchema>,
  params: Record<string, unknown>,
): Record<string, string> {
  const values = defaultParamValues(paramSchemas);
  for (const [key, value] of Object.entries(params)) {
    if (Array.isArray(value)) {
      values[key] = value.map(String).join(", ");
    } else if (value !== null && value !== undefined) {
      values[key] = String(value);
    }
  }
  return values;
}

export function parseInterventionParams(
  paramSchemas: Record<string, InterventionParamSchema>,
  raw: Record<string, string>,
): Record<string, unknown> {
  const params: Record<string, unknown> = {};
  for (const [key, schema] of Object.entries(paramSchemas)) {
    const value = raw[key]?.trim() ?? "";
    if (!value) {
      continue;
    }
    if (schema.type === "float") {
      params[key] = Number.parseFloat(value);
    } else if (schema.type === "list[str]") {
      params[key] = value
        .split(",")
        .map((item) => item.trim())
        .filter(Boolean);
    } else {
      params[key] = value;
    }
  }
  return params;
}

export type ParamValidationError = {
  param: string;
  kind: "required" | "number" | "min" | "max" | "list";
  min?: number;
  max?: number;
};

export function validateInterventionParamErrors(
  paramSchemas: Record<string, InterventionParamSchema>,
  raw: Record<string, string>,
): ParamValidationError[] {
  const errors: ParamValidationError[] = [];
  for (const [key, schema] of Object.entries(paramSchemas)) {
    const value = raw[key]?.trim() ?? "";
    if (schema.required && !value) {
      errors.push({ param: key, kind: "required" });
      continue;
    }
    if (!value) {
      continue;
    }
    if (schema.type === "float") {
      const parsed = Number.parseFloat(value);
      if (Number.isNaN(parsed)) {
        errors.push({ param: key, kind: "number" });
        continue;
      }
      if (schema.min !== undefined && parsed < schema.min) {
        errors.push({ param: key, kind: "min", min: schema.min });
      }
      if (schema.max !== undefined && parsed > schema.max) {
        errors.push({ param: key, kind: "max", max: schema.max });
      }
    }
    if (
      schema.type === "list[str]" &&
      schema.required &&
      value.split(",").every((v) => !v.trim())
    ) {
      errors.push({ param: key, kind: "list" });
    }
  }
  return errors;
}

export function validateInterventionParams(
  paramSchemas: Record<string, InterventionParamSchema>,
  raw: Record<string, string>,
): string[] {
  return validateInterventionParamErrors(paramSchemas, raw).map((error) => {
    switch (error.kind) {
      case "required":
        return `${error.param} is required`;
      case "number":
        return `${error.param} must be a number`;
      case "min":
        return `${error.param} must be at least ${error.min}`;
      case "max":
        return `${error.param} must be at most ${error.max}`;
      case "list":
        return `${error.param} requires at least one value`;
      default:
        return `${error.param} is invalid`;
    }
  });
}

export function loadScenarioDraft(): ScenarioFormDraft | null {
  if (typeof window === "undefined") {
    return null;
  }
  try {
    const raw = window.sessionStorage.getItem(SCENARIO_DRAFT_STORAGE_KEY);
    if (!raw) {
      return null;
    }
    return JSON.parse(raw) as ScenarioFormDraft;
  } catch {
    return null;
  }
}

export function saveScenarioDraft(draft: ScenarioFormDraft): void {
  if (typeof window === "undefined") {
    return;
  }
  window.sessionStorage.setItem(SCENARIO_DRAFT_STORAGE_KEY, JSON.stringify(draft));
}

export function buildScenarioRunRequest(
  draft: ScenarioFormDraft,
  interventionTypes: Map<string, { params: Record<string, InterventionParamSchema> }>,
): ScenarioRunRequest {
  const interventions = draft.interventions.map((item) => {
    const meta = interventionTypes.get(item.type);
    const params = meta
      ? parseInterventionParams(meta.params, item.params)
      : {};
    return {
      type: item.type,
      pilot_cases: item.allPilots ? null : item.pilot_cases,
      params,
    };
  });

  return {
    scenario: {
      name: draft.scenarioName.trim(),
      description: draft.scenarioDescription.trim(),
      interventions,
    },
    pilot_cases: draft.selectedPilots,
    forecast_horizons_hours: draft.forecastHorizons,
    history_days: draft.historyDays,
  };
}

export type ScenarioReadiness = {
  lstm_ready: boolean;
  random_forest_ready: boolean;
  dataset_ready: boolean;
  lstm_model_dir: string;
  rf_model_dir: string;
  dataset_dir: string;
  dataset_train_rows: number | null;
  lookback_steps: number;
  live_rows_per_pilot: Record<string, number>;
  dataset_rows_per_pilot: Record<string, number>;
  ready: boolean;
  message: string | null;
};

export async function fetchScenarioReadiness(): Promise<ScenarioReadiness> {
  const response = await fetch("/api/backend/api/ml/scenarios/readiness", {
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(`Readiness check failed (${response.status})`);
  }
  return (await response.json()) as ScenarioReadiness;
}

const TERMINAL_SCENARIO_STATUSES = new Set(["success", "partial", "failed"]);

export { TERMINAL_SCENARIO_STATUSES };

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => {
    window.setTimeout(resolve, ms);
  });
}

function parseScenarioError(raw: string, status: number): string {
  try {
    const parsed = JSON.parse(raw) as { detail?: string; error?: string };
    if (status === 502 && parsed.error?.includes("fetch failed")) {
      return "PROXY_TIMEOUT";
    }
    return parsed.detail ?? parsed.error ?? raw;
  } catch {
    return raw;
  }
}

export async function waitForScenarioRun(
  runId: string,
  options?: { intervalMs?: number; timeoutMs?: number },
): Promise<import("@/lib/scenario-types").ScenarioRun> {
  const intervalMs = options?.intervalMs ?? 3_000;
  const timeoutMs = options?.timeoutMs ?? 4 * 60 * 60 * 1000;
  const deadline = Date.now() + timeoutMs;

  while (Date.now() < deadline) {
    await sleep(intervalMs);
    const detail = await fetchRunDetail(runId);
    if (TERMINAL_SCENARIO_STATUSES.has(detail.status)) {
      return detail;
    }
  }

  throw new Error(
    `Scenario run ${runId} did not finish within ${Math.round(timeoutMs / 60_000)} minutes.`,
  );
}

/** Start a scenario run and return immediately (fire-and-forget). Poll with waitForScenarioRun. */
export async function runScenario(request: ScenarioRunRequest): Promise<import("@/lib/scenario-types").ScenarioRun> {
  const response = await fetch("/api/backend/api/ml/scenarios/run", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
    cache: "no-store",
  });
  const raw = await response.text();
  if (!response.ok) {
    const message = parseScenarioError(raw, response.status);
    throw new Error(
      message === "PROXY_TIMEOUT"
        ? message
        : message || `Scenario run failed (${response.status})`,
    );
  }
  return JSON.parse(raw) as import("@/lib/scenario-types").ScenarioRun;
}

export function isScenarioProxyTimeoutError(message: string | null | undefined): boolean {
  return message === "PROXY_TIMEOUT" || Boolean(message?.includes("fetch failed"));
}

export async function fetchRuns(): Promise<import("@/lib/scenario-types").ScenarioRun[]> {
  const response = await fetch("/api/backend/api/ml/scenarios/runs", {
    cache: "no-store",
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Failed to load runs (${response.status})`);
  }
  const payload = (await response.json()) as import("@/lib/scenario-types").ScenarioRunListResponse;
  return payload.runs;
}

export async function fetchRunDetail(runId: string): Promise<import("@/lib/scenario-types").ScenarioRunDetail> {
  const response = await fetch(
    `/api/backend/api/ml/scenarios/runs/${encodeURIComponent(runId)}`,
    { cache: "no-store" },
  );
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Failed to load run (${response.status})`);
  }
  return (await response.json()) as import("@/lib/scenario-types").ScenarioRunDetail;
}

export async function compareRuns(
  baselineRunId: string,
  scenarioRunIds: string[],
): Promise<import("@/lib/scenario-types").ScenarioCompareResponse> {
  const response = await fetch("/api/backend/api/ml/scenarios/compare", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      baseline_run_id: baselineRunId,
      scenario_run_ids: scenarioRunIds,
    }),
    cache: "no-store",
  });
  const raw = await response.text();
  if (!response.ok) {
    let message = raw;
    try {
      const parsed = JSON.parse(raw) as { detail?: string };
      message = parsed.detail ?? raw;
    } catch {
      // keep raw
    }
    throw new Error(message || `Compare failed (${response.status})`);
  }
  return JSON.parse(raw) as import("@/lib/scenario-types").ScenarioCompareResponse;
}

export function exportRunUrl(runId: string, format: "csv" | "json"): string {
  return `/api/backend/api/ml/scenarios/runs/${encodeURIComponent(runId)}/export?format=${format}`;
}

export function runBriefUrl(runId: string): string {
  return `/scenarios/runs/${encodeURIComponent(runId)}/brief`;
}

export async function downloadCompareExport(
  baselineRunId: string,
  scenarioRunIds: string[],
): Promise<void> {
  const response = await fetch(
    "/api/backend/api/ml/scenarios/compare/export?format=csv",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        baseline_run_id: baselineRunId,
        scenario_run_ids: scenarioRunIds,
      }),
      cache: "no-store",
    },
  );
  if (!response.ok) {
    throw new Error(await parseApiError(response, "Compare export failed"));
  }
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = "scenario-comparison.csv";
  anchor.click();
  URL.revokeObjectURL(url);
}

async function parseApiError(response: Response, fallback: string): Promise<string> {
  const raw = await response.text();
  try {
    const parsed = JSON.parse(raw) as { detail?: string };
    return parsed.detail ?? raw;
  } catch {
    return raw || fallback;
  }
}

export async function fetchSensitivityCovariateReadiness(): Promise<SensitivityCovariateReadiness> {
  const response = await fetch("/api/backend/api/ml/scenarios/sensitivity/readiness", {
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(`Covariate readiness check failed (${response.status})`);
  }
  return (await response.json()) as SensitivityCovariateReadiness;
}

export async function runSensitivityStudy(
  request: SensitivityStudyRequest,
): Promise<SensitivityStudyResponse> {
  const response = await fetch("/api/backend/api/ml/scenarios/sensitivity", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(
      await parseApiError(response, `Sensitivity study failed (${response.status})`),
    );
  }
  const started = (await response.json()) as SensitivityStudyResponse;
  if (TERMINAL_SCENARIO_STATUSES.has(started.status)) {
    return started;
  }
  const intervalMs = 3_000;
  const timeoutMs = 4 * 60 * 60 * 1000;
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    await sleep(intervalMs);
    const detail = await fetchSensitivityStudy(started.study_id);
    if (TERMINAL_SCENARIO_STATUSES.has(detail.status)) {
      return detail;
    }
  }
  throw new Error(
    `Sensitivity study ${started.study_id} did not finish within ${Math.round(timeoutMs / 60_000)} minutes.`,
  );
}

export async function fetchSensitivityStudies(): Promise<SensitivityStudyListResponse> {
  const response = await fetch("/api/backend/api/ml/scenarios/sensitivity/studies", {
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(
      await parseApiError(response, `Failed to load studies (${response.status})`),
    );
  }
  return (await response.json()) as SensitivityStudyListResponse;
}

export async function fetchSensitivityStudy(
  studyId: string,
): Promise<SensitivityStudyResponse> {
  const response = await fetch(
    `/api/backend/api/ml/scenarios/sensitivity/${encodeURIComponent(studyId)}`,
    { cache: "no-store" },
  );
  if (!response.ok) {
    throw new Error(
      await parseApiError(response, `Failed to load study (${response.status})`),
    );
  }
  return (await response.json()) as SensitivityStudyResponse;
}
