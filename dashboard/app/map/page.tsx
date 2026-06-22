import { redirect } from "next/navigation";

import { DashboardHeader } from "@/components/dashboard/dashboard-header";
import { LayersMapPanel } from "@/components/map/layers-map-panel";
import { backendJson } from "@/lib/backend";
import type { RasterLayerListResponse } from "@/lib/layer-types";
import { getCurrentUser } from "@/lib/session";

export default async function MapPage() {
  const user = await getCurrentUser();

  if (!user) {
    redirect("/login?next=/map");
  }

  let initialLayers: RasterLayerListResponse["items"] = [];

  try {
    const response = await backendJson<RasterLayerListResponse>("/api/layers");
    initialLayers = response.items;
  } catch {
    initialLayers = [];
  }

  return (
    <div className="flex min-h-full flex-1 flex-col bg-muted/20">
      <DashboardHeader user={user} activePath="/map" />
      <main className="mx-auto flex w-full max-w-7xl flex-1 flex-col px-4 py-8 sm:px-6">
        <LayersMapPanel initialLayers={initialLayers} />
      </main>
    </div>
  );
}
