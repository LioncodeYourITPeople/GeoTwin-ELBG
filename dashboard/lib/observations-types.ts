export type ObservationEntityType =
  | "AirQualityObserved"
  | "WeatherObserved"
  | "PointOfInterest";

export type FlatObservation = {
  id: number;
  entity_id: string;
  entity_type: ObservationEntityType;
  observed_at: string;
  source: string;
  created_at: string;
  pilot_case: string | null;
  municipality: string | null;
  data_source: string | null;
  pm25: number | null;
  pm10: number | null;
  no2: number | null;
  o3: number | null;
  so2: number | null;
  air_quality_index: number | null;
  is_forecast: boolean | null;
  forecast_horizon_hours: number | null;
  temperature: number | null;
  relative_humidity: number | null;
  wind_speed: number | null;
  name: string | null;
  category: string | null;
  facility_type: string | null;
  vulnerability_score: number | null;
};

export type ObservationListResponse = {
  items: FlatObservation[];
  total: number;
  limit: number;
  offset: number;
};

export type ObservationTypeSummary = {
  entity_type: ObservationEntityType;
  count: number;
  latest_observed_at: string | null;
};

export type ObservationSummaryResponse = {
  total: number;
  by_type: ObservationTypeSummary[];
  pilot_cases: string[];
};

export type ObservationFilters = {
  entityType: ObservationEntityType;
  pilotCase: string | "all";
  limit: number;
  offset: number;
};
