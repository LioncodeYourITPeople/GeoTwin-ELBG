export const COLLECTED_DATA_CLEAR_PHRASE = "DELETE COLLECTED DATA";

export type CollectedDataPreview = {
  table_counts: Record<string, number>;
  total_rows: number;
  local_artifact_actions: string[];
};

export type CollectedDataClearResult = {
  rows_deleted: number;
  tables_truncated: number;
  local_artifact_actions: string[];
};

export async function fetchCollectedDataPreview(): Promise<CollectedDataPreview> {
  const response = await fetch("/api/backend/api/platform/collected-data/preview", {
    cache: "no-store",
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Preview failed (${response.status})`);
  }
  return (await response.json()) as CollectedDataPreview;
}

export async function clearCollectedData(
  phrase: string,
): Promise<CollectedDataClearResult> {
  const response = await fetch("/api/backend/api/platform/collected-data/clear", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ confirm: true, phrase }),
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Clear failed (${response.status})`);
  }
  return (await response.json()) as CollectedDataClearResult;
}