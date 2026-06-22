import { redirect } from "next/navigation";

import { DashboardHeader } from "@/components/dashboard/dashboard-header";
import { LayersMapPanel } from "@/components/map/layers-map-panel";
import { backendJson } from "@/lib/backend";
import type { RasterLayerListResponse } from "@/lib/layer-types";
import type { OgcLayerListResponse } from "@/lib/ogc-layer-types";
import { getCurrentUser } from "@/lib/session";

function getBackendUrl(): string {
  return (
    process.env.BACKEND_URL ??
    process.env.NEXT_PUBLIC_BACKEND_URL ??
    "http://localhost:8000"
  ).replace(/\/$/, "");
}

export default async function MapPage() {
  const user = await getCurrentUser();

  if (!user) {
    redirect("/login?next=/map");
  }

  let initialLayers: RasterLayerListResponse["items"] = [];
  let initialOgcLayers: OgcLayerListResponse["items"] = [];

  try {
    const response = await backendJson<RasterLayerListResponse>("/api/layers");
    initialLayers = response.items;
  } catch {
    initialLayers = [];
  }

  try {
    const ogcResponse = await fetch(`${getBackendUrl()}/api/open/ogc/layers`, {
      cache: "no-store",
    });
    if (ogcResponse.ok) {
      const payload = (await ogcResponse.json()) as OgcLayerListResponse;
      initialOgcLayers = payload.items;
    }
  } catch {
    initialOgcLayers = [];
  }

  return (
    <div className="flex min-h-full flex-1 flex-col bg-muted/20">
      <DashboardHeader user={user} activePath="/map" />
      <main className="mx-auto flex w-full max-w-7xl flex-1 flex-col px-4 py-8 sm:px-6">
        <LayersMapPanel
          initialLayers={initialLayers}
          initialOgcLayers={initialOgcLayers}
        />
      </main>
    </div>
  );
}
