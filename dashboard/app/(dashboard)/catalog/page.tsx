import { CatalogPanel } from "@/components/catalog/catalog-panel";
import { backendJson } from "@/lib/backend";
import type { CatalogDatasetListResponse } from "@/lib/catalog-types";

export default async function CatalogPage() {
  let initialDatasets: CatalogDatasetListResponse["items"] = [];

  try {
    const response =
      await backendJson<CatalogDatasetListResponse>("/api/catalog/datasets");
    initialDatasets = response.items;
  } catch {
    initialDatasets = [];
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <CatalogPanel initialDatasets={initialDatasets} />
    </div>
  );
}
