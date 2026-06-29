/** Defaults and helpers for the policy scenario explorer. */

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
