import { LayersMapPanel } from "@/components/map/layers-map-panel";
import { backendJson } from "@/lib/backend";
import type { RasterLayerListResponse } from "@/lib/layer-types";
import type { OgcLayerListResponse } from "@/lib/ogc-layer-types";

function getBackendUrl(): string {
  return (
    process.env.BACKEND_URL ??
    process.env.NEXT_PUBLIC_BACKEND_URL ??
    "http://localhost:8000"
  ).replace(/\/$/, "");
}

export default async function MapPage() {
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
    <LayersMapPanel
      initialLayers={initialLayers}
      initialOgcLayers={initialOgcLayers}
    />
  );
}
