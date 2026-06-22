import { redirect } from "next/navigation";

import { CatalogPanel } from "@/components/catalog/catalog-panel";
import { DashboardHeader } from "@/components/dashboard/dashboard-header";
import { backendJson } from "@/lib/backend";
import type { CatalogDatasetListResponse } from "@/lib/catalog-types";
import { getCurrentUser } from "@/lib/session";

export default async function CatalogPage() {
  const user = await getCurrentUser();

  if (!user) {
    redirect("/login?next=/catalog");
  }

  let initialDatasets: CatalogDatasetListResponse["items"] = [];

  try {
    const response =
      await backendJson<CatalogDatasetListResponse>("/api/catalog/datasets");
    initialDatasets = response.items;
  } catch {
    initialDatasets = [];
  }

  return (
    <div className="flex min-h-full flex-1 flex-col bg-muted/20">
      <DashboardHeader user={user} activePath="/catalog" />
      <main className="mx-auto flex w-full max-w-6xl flex-1 flex-col px-4 py-8 sm:px-6">
        <CatalogPanel initialDatasets={initialDatasets} />
      </main>
    </div>
  );
}
