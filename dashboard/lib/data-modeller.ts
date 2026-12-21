export type DataModellerCatalogItem = {
  reference_name: string;
  name: string;
  schema_id: string | null;
  is_approved: boolean | null;
  evaluation_score: number | null;
  sync_status: "in_sync" | "missing" | "drift" | "unreachable";
  sync_detail: string | null;
};

export type DataModellerCatalogResponse = {
  configured: boolean;
  reachable: boolean;
  items: DataModellerCatalogItem[];
};

export type DataModellerPreviewResponse = {
  reference_name: string;
  record_count: number;
  synthetic_data: Record<string, unknown>;
};

export type DataModellerApproveResponse = {
  reference_name: string;
  schema_id: string;
  is_approved: boolean;
  evaluation_score: number | null;
};

async function readError(response: Response, fallback: string): Promise<string> {
  const detail = await response.text();
  return detail || `${fallback} (${response.status})`;
}

export async function fetchDataModellerCatalog(): Promise<DataModellerCatalogResponse> {
  const response = await fetch("/api/backend/api/platform/data-modeller/catalog", {
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(await readError(response, "Catalog request failed"));
  }
  return (await response.json()) as DataModellerCatalogResponse;
}

export async function previewSchemaSamples(
  referenceName: string,
  recordCount = 3,
): Promise<DataModellerPreviewResponse> {
  const query = new URLSearchParams({ record_count: String(recordCount) });
  const response = await fetch(
    `/api/backend/api/platform/data-modeller/schemas/${encodeURIComponent(referenceName)}/preview?${query}`,
    { cache: "no-store" },
  );
  if (!response.ok) {
    throw new Error(await readError(response, "Preview failed"));
  }
  return (await response.json()) as DataModellerPreviewResponse;
}

export async function approveSchema(
  referenceName: string,
  evaluationScore: number,
): Promise<DataModellerApproveResponse> {
  const response = await fetch(
    `/api/backend/api/platform/data-modeller/schemas/${encodeURIComponent(referenceName)}/approve`,
    {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ evaluation_score: evaluationScore }),
    },
  );
  if (!response.ok) {
    throw new Error(await readError(response, "Approve failed"));
  }
  return (await response.json()) as DataModellerApproveResponse;
}