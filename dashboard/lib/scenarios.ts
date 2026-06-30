/** Defaults and helpers for the policy scenario explorer. */

import type {
  SensitivityStudyListResponse,
  SensitivityStudyRequest,
  SensitivityStudyResponse,
} from "@/lib/scenario-types";

export const PILOT_CASES = ["nestos", "sandanski"] as const;

export const FORECAST_HORIZONS = [48, 72] as const;

export const DEFAULT_SCENARIO_NAME = "Traffic reduction pilot";

export const DEFAULT_SCENARIO_DESCRIPTION =
  "Hypothetical mobility reduction to estimate air-quality impact.";

/** Sensible starter intervention for the run form. */
export const DEFAULT_INTERVENTION = {
  type: "traffic_reduction",
  pilot_cases: null as string[] | null,
  params: { percent: 20 },
};

export function defaultParamValues(
  paramSchemas: Record<string, { type: string; required?: boolean }>,
): Record<string, string> {
  const values: Record<string, string> = {};
  for (const [key, schema] of Object.entries(paramSchemas)) {
    if (schema.type === "float") {
      values[key] = schema.required ? "10" : "";
    } else if (schema.type === "list[str]") {
      values[key] = "primary, motorway";
    } else {
      values[key] = "";
    }
  }
  return values;
}

export function parseInterventionParams(
  paramSchemas: Record<string, { type: string }>,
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

async function parseApiError(response: Response, fallback: string): Promise<string> {
  const raw = await response.text();
  try {
    const parsed = JSON.parse(raw) as { detail?: string };
    return parsed.detail ?? raw;
  } catch {
    return raw || fallback;
  }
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
  return (await response.json()) as SensitivityStudyResponse;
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
