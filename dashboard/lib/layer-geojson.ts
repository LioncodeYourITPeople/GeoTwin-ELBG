import type { LayerBbox, RasterLayerItem } from "@/lib/layer-types";

/** Cross-border pilot extent (Nestos GR + Sandanski BG). */
export const PILOT_MAP_BOUNDS: LayerBbox = {
  west: 23.0,
  south: 41.0,
  east: 25.0,
  north: 41.7,
};

export const INDICATOR_COLORS: Record<string, string> = {
  ndvi: "#16a34a",
  no2: "#ea580c",
  aerosol: "#7c3aed",
  lst: "#dc2626",
};

function isWgs84Bbox(bbox: LayerBbox): boolean {
  return (
    Number.isFinite(bbox.west) &&
    Number.isFinite(bbox.south) &&
    Number.isFinite(bbox.east) &&
    Number.isFinite(bbox.north) &&
    bbox.south >= -90 &&
    bbox.north <= 90 &&
    bbox.west >= -180 &&
    bbox.east <= 180
  );
}

export function layerBbox(layer: RasterLayerItem): LayerBbox | null {
  const bbox = layer.stats.bbox;
  if (
    bbox &&
    typeof bbox.west === "number" &&
    typeof bbox.south === "number" &&
    typeof bbox.east === "number" &&
    typeof bbox.north === "number" &&
    isWgs84Bbox(bbox)
  ) {
    return bbox;
  }
  return null;
}

export function bboxToPolygon(bbox: LayerBbox): GeoJSON.Polygon {
  const { west, south, east, north } = bbox;
  return {
    type: "Polygon",
    coordinates: [
      [
        [west, south],
        [east, south],
        [east, north],
        [west, north],
        [west, south],
      ],
    ],
  };
}

export function layersToFeatureCollection(
  layers: RasterLayerItem[],
): GeoJSON.FeatureCollection {
  const features: GeoJSON.Feature[] = [];
  for (const layer of layers) {
    const bbox = layerBbox(layer);
    if (!bbox) {
      continue;
    }
    features.push({
      type: "Feature",
      id: layer.id,
      geometry: bboxToPolygon(bbox),
      properties: {
        id: layer.id,
        indicator: layer.indicator,
        pilotRegion: layer.pilot_region,
        observedAt: layer.observed_at,
        publicUrl: layer.public_url,
        color: INDICATOR_COLORS[layer.indicator] ?? "#2563eb",
      },
    });
  }
  return { type: "FeatureCollection", features };
}

export function fitBoundsCoords(
  bbox: LayerBbox,
): [[number, number], [number, number]] {
  return [
    [bbox.west, bbox.south],
    [bbox.east, bbox.north],
  ];
}
