import type {
  ObservationEntityType,
  ObservationListResponse,
  ObservationSummaryResponse,
} from "@/lib/observations-types";

type FetchObservationsParams = {
  entityType: ObservationEntityType;
  pilotCase?: string;
  limit?: number;
  offset?: number;
};

function buildQuery(params: Record<string, string | number | undefined>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== "") {
      search.set(key, String(value));
    }
  }
  const query = search.toString();
  return query ? `?${query}` : "";
}

export async function fetchObservationSummary(
  pilotCase?: string,
): Promise<ObservationSummaryResponse> {
  const response = await fetch(
    `/api/backend/api/ngsi-ld/observations/summary${buildQuery({ pilot_case: pilotCase })}`,
    { cache: "no-store" },
  );
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Summary request failed (${response.status})`);
  }
  return (await response.json()) as ObservationSummaryResponse;
}

export async function fetchObservations(
  params: FetchObservationsParams,
): Promise<ObservationListResponse> {
  const response = await fetch(
    `/api/backend/api/ngsi-ld/observations${buildQuery({
      entity_type: params.entityType,
      pilot_case: params.pilotCase,
      limit: params.limit ?? 50,
      offset: params.offset ?? 0,
    })}`,
    { cache: "no-store" },
  );
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Observations request failed (${response.status})`);
  }
  return (await response.json()) as ObservationListResponse;
}

export const OBSERVATION_ENTITY_TYPES: ObservationEntityType[] = [
  "AirQualityObserved",
  "WeatherObserved",
  "PointOfInterest",
];

export const PILOT_CASES = ["nestos", "sandanski"] as const;
