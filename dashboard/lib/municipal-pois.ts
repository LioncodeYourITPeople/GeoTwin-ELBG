export const FACILITY_TYPES = [
  "school",
  "hospital",
  "care_home",
  "park",
  "monitoring_station",
] as const;

export type FacilityType = (typeof FACILITY_TYPES)[number];

export type MunicipalPoi = {
  entity_id: string;
  local_id: string;
  name: string;
  pilot_case: string | null;
  municipality: string | null;
  facility_type: string | null;
  longitude: number | null;
  latitude: number | null;
  vulnerability_score: number | null;
};

export type MunicipalPoiListResponse = {
  items: MunicipalPoi[];
  total: number;
};

const API_BASE = "/api/backend/api/municipal/pois";

export async function fetchMunicipalPois(): Promise<MunicipalPoi[]> {
  const res = await fetch(API_BASE, { cache: "no-store" });
  if (!res.ok) {
    throw new Error("Failed to load facilities");
  }
  const payload = (await res.json()) as MunicipalPoiListResponse;
  return payload.items;
}

export async function createMunicipalPoi(body: {
  name: string;
  facility_type: string;
  longitude: number;
  latitude: number;
}): Promise<MunicipalPoi> {
  const res = await fetch(API_BASE, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(detail || "Failed to create facility");
  }
  return (await res.json()) as MunicipalPoi;
}

export async function updateMunicipalPoi(
  reference: string,
  body: {
    name?: string;
    facility_type?: string;
    longitude?: number;
    latitude?: number;
  },
): Promise<MunicipalPoi> {
  const encoded = encodeURIComponent(reference);
  const res = await fetch(`${API_BASE}/${encoded}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(detail || "Failed to update facility");
  }
  return (await res.json()) as MunicipalPoi;
}

export async function deleteMunicipalPoi(reference: string): Promise<void> {
  const encoded = encodeURIComponent(reference);
  const res = await fetch(`${API_BASE}/${encoded}`, { method: "DELETE" });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(detail || "Failed to delete facility");
  }
}