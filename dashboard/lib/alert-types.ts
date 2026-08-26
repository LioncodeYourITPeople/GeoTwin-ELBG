export type ActiveAlertItem = {
  pilot_case: string;
  origin_pilot: string;
  federation_kind: string;
  entity_id: string;
  pollutant: string;
  risk_level: string;
  value: number | null;
  threshold: number | null;
  source: string;
  observed_at: string | null;
};

export type ActiveAlertListResponse = {
  items: ActiveAlertItem[];
  total: number;
};
