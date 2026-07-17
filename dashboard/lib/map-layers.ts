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

/** MapLibre expression: coerce a GeoJSON property to number (null → fallback). */
function propNumber(property: string, fallback = 0): unknown[] {
  return [
    "coalesce",
    ["to-number", ["get", property]],
    fallback,
  ];
}

/**
 * PM2.5 → heatmap weight. Floor keeps sparse/low readings visible;
 * typical municipal values (~5–40) map into a readable density range.
 */
function pm25HeatmapWeight(): unknown[] {
  return [
    "interpolate",
    ["linear"],
    propNumber("pm25"),
    0,
    0.2,
    10,
    0.45,
    20,
    0.7,
    35,
    0.9,
    55,
    1,
  ];
}

/** Data-driven circle paint for AQ stations (PM2.5) or vulnerability POIs. */
export function pointCirclePaint(
  layerId: string,
  options: { heatSymbology?: boolean } = {},
): Record<string, unknown> {
  if (layerId === "aq_observations") {
    // Flat station markers when heatmap mode is off — otherwise the PM2.5
    // color ramp looks like a heatmap and the checkbox appears broken.
    if (!options.heatSymbology) {
      return {
        "circle-radius": [
          "interpolate",
          ["linear"],
          ["zoom"],
          6,
          5,
          10,
          8,
          14,
          12,
        ],
        "circle-color": "#1971c2",
        "circle-stroke-color": "#ffffff",
        "circle-stroke-width": 2,
        "circle-opacity": 0.95,
        "circle-stroke-opacity": 1,
      };
    }

    return {
      "circle-radius": [
        "interpolate",
        ["linear"],
        ["zoom"],
        8,
        [
          "interpolate",
          ["linear"],
          propNumber("pm25"),
          0,
          5,
          25,
          8,
          55,
          11,
        ],
        14,
        [
          "interpolate",
          ["linear"],
          propNumber("pm25"),
          0,
          8,
          25,
          14,
          55,
          20,
        ],
      ],
      "circle-color": [
        "interpolate",
        ["linear"],
        propNumber("pm25"),
        0,
        "#22c55e",
        12,
        "#84cc16",
        20,
        "#eab308",
        30,
        "#f97316",
        45,
        "#ef4444",
        60,
        "#7f1d1d",
      ],
      "circle-stroke-color": "#ffffff",
      "circle-stroke-width": 1.5,
      "circle-opacity": 0.85,
      "circle-stroke-opacity": 1,
    };
  }

  if (layerId === "poi_vulnerability") {
    return {
      "circle-radius": [
        "interpolate",
        ["linear"],
        propNumber("vulnerability_score"),
        0,
        7,
        0.5,
        10,
        1,
        14,
      ],
      "circle-color": [
        "interpolate",
        ["linear"],
        propNumber("vulnerability_score"),
        0,
        "#fde68a",
        0.35,
        "#f59e0b",
        0.65,
        "#ea580c",
        1,
        "#b91c1c",
      ],
      "circle-stroke-color": [
        "case",
        ["==", ["get", "alert_active"], true],
        "#7f1d1d",
        ["==", ["to-string", ["get", "alert_active"]], "true"],
        "#7f1d1d",
        "#ffffff",
      ],
      "circle-stroke-width": [
        "case",
        ["==", ["get", "alert_active"], true],
        3,
        ["==", ["to-string", ["get", "alert_active"]], "true"],
        3,
        1.5,
      ],
      "circle-opacity": 0.9,
    };
  }

  return {
    "circle-radius": [
      "interpolate",
      ["linear"],
      ["zoom"],
      6,
      5,
      10,
      8,
      14,
      12,
    ],
    "circle-color": pointLayerColor(layerId),
    "circle-stroke-color": "#ffffff",
    "circle-stroke-width": 2,
    "circle-opacity": 0.95,
  };
}

/**
 * Heatmap underlay for AQ points. Kept visible across municipal zooms so the
 * overlay checkbox has a clear on/off effect (stations stay as circles).
 */
export function aqHeatmapPaint(): Record<string, unknown> {
  return {
    "heatmap-weight": pm25HeatmapWeight(),
    "heatmap-intensity": [
      "interpolate",
      ["linear"],
      ["zoom"],
      7,
      1.1,
      10,
      1.8,
      13,
      2.4,
    ],
    "heatmap-color": [
      "interpolate",
      ["linear"],
      ["heatmap-density"],
      0,
      "rgba(33,102,172,0)",
      0.15,
      "rgba(103,169,207,0.85)",
      0.35,
      "rgb(209,229,240)",
      0.55,
      "rgb(253,219,199)",
      0.75,
      "rgb(239,138,98)",
      1,
      "rgb(178,24,43)",
    ],
    "heatmap-radius": [
      "interpolate",
      ["linear"],
      ["zoom"],
      7,
      26,
      10,
      40,
      13,
      58,
    ],
    "heatmap-opacity": 0.7,
  };
}

export function supportsAqHeatmap(layerId: string): boolean {
  return layerId === "aq_observations";
}
