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

export type MunicipalPoiImportRowResult = {
  line: number;
  name: string | null;
  status: "created" | "failed" | string;
  entity_id: string | null;
  error: string | null;
};

export type MunicipalPoiImportResponse = {
  created: number;
  failed: number;
  rows: MunicipalPoiImportRowResult[];
};

export const FACILITY_TYPES_CSV_HINT = FACILITY_TYPES.join(", ");

export const MUNICIPAL_POI_CSV_TEMPLATE = `name,facility_type,longitude,latitude
# facility_type: ${FACILITY_TYPES_CSV_HINT}
Example primary school,school,24.70000,41.13000
`;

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

function filenameFromContentDisposition(header: string | null): string | null {
  if (!header) {
    return null;
  }
  const match = /filename="([^"]+)"/i.exec(header);
  return match?.[1] ?? null;
}

export async function downloadMunicipalPoisCsv(): Promise<void> {
  const res = await fetch(`${API_BASE}/export`, { cache: "no-store" });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(detail || "Failed to export facilities");
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download =
    filenameFromContentDisposition(res.headers.get("Content-Disposition")) ??
    "facilities-export.csv";
  anchor.click();
  URL.revokeObjectURL(url);
}

export async function importMunicipalPoisCsv(file: File): Promise<MunicipalPoiImportResponse> {
  const body = new FormData();
  body.append("file", file);
  const res = await fetch(`${API_BASE}/import`, {
    method: "POST",
    body,
  });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(detail || "Failed to import CSV");
  }
  return (await res.json()) as MunicipalPoiImportResponse;
}

export async function deleteMunicipalPoi(reference: string): Promise<void> {
  const encoded = encodeURIComponent(reference);
  const res = await fetch(`${API_BASE}/${encoded}`, { method: "DELETE" });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(detail || "Failed to delete facility");
  }
}