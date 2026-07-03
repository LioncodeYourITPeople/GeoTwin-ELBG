import type { OgcLayerItem } from "@/lib/ogc-layer-types";

const WMS_PROXY_BASE = "/api/geoserver/geotwin/wms";
const WFS_PROXY_BASE = "/api/geoserver/geotwin/wfs";

export const OGC_GROUP_LABELS: Record<string, string> = {
  reference: "Reference (OSM / EEA / INSPIRE)",
  environmental: "Environmental rasters",
  vulnerability: "Vulnerability",
};

export const OGC_GROUP_TKEYS: Record<string, string> = {
  reference: "group_reference",
  environmental: "group_environmental",
  vulnerability: "group_vulnerability",
};

export function buildWmsTileUrl(layerName: string): string {
  // Keep {bbox-epsg-3857} unencoded — MapLibre substitutes it at tile-fetch time.
  const query = [
    "SERVICE=WMS",
    "VERSION=1.3.0",
    "REQUEST=GetMap",
    `LAYERS=geotwin:${encodeURIComponent(layerName)}`,
    "CRS=EPSG%3A3857",
    "BBOX={bbox-epsg-3857}",
    "WIDTH=256",
    "HEIGHT=256",
    "FORMAT=image%2Fpng",
    "TRANSPARENT=true",
  ].join("&");
  return `${WMS_PROXY_BASE}?${query}`;
}

export function buildWfsGeoJsonUrl(typename: string, cqlFilter?: string): string {
  const params = new URLSearchParams({
    SERVICE: "WFS",
    VERSION: "2.0.0",
    REQUEST: "GetFeature",
    TYPENAMES: typename,
    OUTPUTFORMAT: "application/json",
    SRSNAME: "EPSG:4326",
  });
  if (cqlFilter) {
    params.set("CQL_FILTER", cqlFilter);
  }
  return `${WFS_PROXY_BASE}?${params.toString()}`;
}

export function sentinelWmsLayerName(
  indicator: string,
  pilotRegion: string,
): string | null {
  const name = `sentinel_${indicator}_${pilotRegion}`;
  if (["ndvi", "no2", "aerosol", "lst"].includes(indicator)) {
    return name;
  }
  return null;
}

export function groupLayersByGroup(
  layers: OgcLayerItem[],
): Record<string, OgcLayerItem[]> {
  return layers.reduce<Record<string, OgcLayerItem[]>>((acc, layer) => {
    const group = layer.group || "other";
    acc[group] = acc[group] ?? [];
    acc[group].push(layer);
    return acc;
  }, {});
}

export const REFERENCE_WMS_LAYERS = [
  "nestos_admin_boundaries",
  "nestos_landuse",
  "nestos_osm_roads",
  "sandanski_admin_boundaries",
  "sandanski_landuse",
  "sandanski_osm_roads",
] as const;

export function referenceWmsLayersForRegion(pilotRegion: string): string[] {
  return REFERENCE_WMS_LAYERS.filter((layerName) =>
    layerName.startsWith(`${pilotRegion}_`),
  );
}
