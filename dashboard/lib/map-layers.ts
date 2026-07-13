import type { MapGeometryKind } from "@/lib/map-layer-types";

/** Public map layer reads (proxied to backend /api/open/map without auth). */
const MAP_API_BASE = "/api/open/map";

export const MAP_GROUP_LABELS: Record<string, string> = {
  reference: "Reference (OSM / EEA / INSPIRE)",
  environmental: "Environmental rasters",
  vulnerability: "Vulnerability",
};

export const MAP_GROUP_TKEYS: Record<string, string> = {
  reference: "group_reference",
  environmental: "group_environmental",
  vulnerability: "group_vulnerability",
};

export const VECTOR_LAYER_GEOMETRY: Record<string, MapGeometryKind> = {
  nestos_osm_roads: "line",
  sandanski_osm_roads: "line",
  nestos_landuse: "polygon",
  sandanski_landuse: "polygon",
  nestos_admin_boundaries: "polygon",
  sandanski_admin_boundaries: "polygon",
  poi_vulnerability: "point",
  aq_observations: "point",
};

export const REFERENCE_VECTOR_LAYERS = [
  "nestos_admin_boundaries",
  "nestos_landuse",
  "nestos_osm_roads",
  "sandanski_admin_boundaries",
  "sandanski_landuse",
  "sandanski_osm_roads",
] as const;

export function buildVectorGeoJsonUrl(layerId: string): string {
  return `${MAP_API_BASE}/vectors/${encodeURIComponent(layerId)}`;
}

export function buildRasterTileUrl(layerId: number): string {
  return `${MAP_API_BASE}/raster/${layerId}/tiles/{z}/{x}/{y}.png`;
}

export function referenceVectorLayersForRegion(pilotRegion: string): string[] {
  return REFERENCE_VECTOR_LAYERS.filter((layerName) =>
    layerName.startsWith(`${pilotRegion}_`),
  );
}

export function vectorLayerGeometry(layerId: string): MapGeometryKind {
  return VECTOR_LAYER_GEOMETRY[layerId] ?? "polygon";
}

export function pointLayerColor(layerId: string): string {
  if (layerId.includes("vulnerability")) {
    return "#e03131";
  }
  return "#1971c2";
}
