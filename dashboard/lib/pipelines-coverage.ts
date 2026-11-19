export type CoverageGap = {
  start: string;
  end: string;
  missing_slots: number;
  suggested_sources: string[];
};

export type CoverageTimelinePoint = {
  at: string;
  status: "covered" | "missing";
};

export type IngestionCoverageReport = {
  entity_type: string;
  since: string;
  until: string;
  step_hours: number;
  pilot_cases: string[] | null;
  expected_slots: number;
  covered_slots: number;
  missing_slots: number;
  coverage_pct: number;
  gaps: CoverageGap[];
  timeline: CoverageTimelinePoint[];
};

export type CoverageQuery = {
  entity_type: string;
  since: string;
  until: string;
  pilot_case?: string;
  step_hours?: number;
};

export async function fetchIngestionCoverage(
  query: CoverageQuery,
): Promise<IngestionCoverageReport> {
  const params = new URLSearchParams({
    entity_type: query.entity_type,
    since: query.since,
    until: query.until,
  });
  if (query.pilot_case) {
    params.set("pilot_case", query.pilot_case);
  }
  if (query.step_hours != null) {
    params.set("step_hours", String(query.step_hours));
  }
  const response = await fetch(
    `/api/backend/api/pipelines/coverage?${params.toString()}`,
    { cache: "no-store" },
  );
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Coverage request failed (${response.status})`);
  }
  return (await response.json()) as IngestionCoverageReport;
}

export type BackfillEnqueueResponse = {
  job_id: number;
  task: string;
  action: string;
};

export async function enqueueBackfill(body: {
  until?: string;
  end?: string;
  sources: string[];
  resume?: boolean;
  build_dataset?: boolean;
}): Promise<BackfillEnqueueResponse> {
  const response = await fetch("/api/backend/api/pipelines/backfill", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      resume: true,
      build_dataset: false,
      ...body,
    }),
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Backfill request failed (${response.status})`);
  }
  return (await response.json()) as BackfillEnqueueResponse;
}

export const BACKFILL_SOURCE_OPTIONS = [
  { id: "cams", labelKey: "source_cams" as const },
  { id: "cams-weather", labelKey: "source_cams_weather" as const },
  { id: "static", labelKey: "source_static" as const },
  { id: "sentinel", labelKey: "source_sentinel" as const },
] as const;

export const COVERAGE_ENTITY_TYPES = [
  { id: "AirQualityObserved", source: "cams" },
  { id: "WeatherObserved", source: "cams-weather" },
] as const;