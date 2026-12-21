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

export type ReferenceOverlayKind = "roads" | "landuse" | "boundaries";

export const VECTOR_LAYER_GEOMETRY: Record<string, MapGeometryKind> = {
  nestos_osm_roads: "line",
  sandanski_osm_roads: "line",
  nestos_landuse: "polygon",
  sandanski_landuse: "polygon",
  nestos_admin_boundaries: "polygon",
  sandanski_admin_boundaries: "polygon",
  poi_vulnerability: "point",
  vulens_clusters: "polygon",
  aq_observations: "point",
};

const VULENS_CLUSTER_COLORS = [
  "#e03131",
  "#f76707",
  "#f59f00",
  "#74b816",
  "#0ca678",
  "#1098ad",
  "#1c7ed6",
  "#7048e8",
  "#ae3ec9",
  "#d6336c",
  "#868e96",
];

export function vulensClusterColor(label: string | number): string {
  const index = Number(label);
  if (!Number.isFinite(index) || index < 0) {
    return VULENS_CLUSTER_COLORS[VULENS_CLUSTER_COLORS.length - 1];
  }
  return VULENS_CLUSTER_COLORS[index % VULENS_CLUSTER_COLORS.length];
}

export function vulensClusterFillPaint(): Record<string, unknown> {
  const expression: unknown[] = [
    "match",
    ["to-string", ["get", "cluster_label"]],
  ];
  VULENS_CLUSTER_COLORS.forEach((color, index) => {
    expression.push(String(index), color);
  });
  expression.push(VULENS_CLUSTER_COLORS[VULENS_CLUSTER_COLORS.length - 1]);
  return {
    "fill-color": expression,
    "fill-opacity": 0.55,
  };
}

export function vulensClusterLinePaint(): Record<string, unknown> {
  return {
    "line-color": "#212529",
    "line-width": 0.4,
    "line-opacity": 0.35,
  };
}

export type AqMapMetric = "pm25" | "no2" | "pm10" | "o3";

export const AQ_MAP_METRICS: AqMapMetric[] = ["pm25", "no2", "pm10", "o3"];

/** [value µg/m³, weight] stops for heatmap density by pollutant. */
const AQ_HEATMAP_STOPS: Record<AqMapMetric, [number, number][]> = {
  pm25: [
    [0, 0.2],
    [10, 0.45],
    [20, 0.7],
    [35, 0.9],
    [55, 1],
  ],
  no2: [
    [0, 0.2],
    [25, 0.45],
    [40, 0.7],
    [55, 0.9],
    [80, 1],
  ],
  pm10: [
    [0, 0.2],
    [20, 0.45],
    [35, 0.7],
    [50, 0.9],
    [80, 1],
  ],
  o3: [
    [0, 0.2],
    [60, 0.45],
    [90, 0.7],
    [110, 0.9],
    [140, 1],
  ],
};

/** Color ramp stops (µg/m³) shared across circle symbology. */
const AQ_COLOR_STOPS: Record<AqMapMetric, [number, string][]> = {
  pm25: [
    [0, "#22c55e"],
    [12, "#84cc16"],
    [20, "#eab308"],
    [30, "#f97316"],
    [45, "#ef4444"],
    [60, "#7f1d1d"],
  ],
  no2: [
    [0, "#22c55e"],
    [25, "#84cc16"],
    [40, "#eab308"],
    [50, "#f97316"],
    [70, "#ef4444"],
    [100, "#7f1d1d"],
  ],
  pm10: [
    [0, "#22c55e"],
    [20, "#84cc16"],
    [35, "#eab308"],
    [50, "#f97316"],
    [70, "#ef4444"],
    [100, "#7f1d1d"],
  ],
  o3: [
    [0, "#22c55e"],
    [60, "#84cc16"],
    [85, "#eab308"],
    [100, "#f97316"],
    [120, "#ef4444"],
    [160, "#7f1d1d"],
  ],
};

function buildInterpolateStops(
  property: string,
  stops: [number, number | string][],
): unknown[] {
  const expression: unknown[] = ["interpolate", ["linear"], propNumber(property)];
  for (const [value, stop] of stops) {
    expression.push(value, stop);
  }
  return expression;
}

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

export function referenceOverlayKind(
  layerId: string,
): ReferenceOverlayKind | null {
  if (layerId.includes("osm_roads")) {
    return "roads";
  }
  if (layerId.includes("landuse")) {
    return "landuse";
  }
  if (layerId.includes("admin_boundaries")) {
    return "boundaries";
  }
  return null;
}

export function referenceVectorLayersForRegion(
  pilotRegion: string,
  kinds?: ReferenceOverlayKind[],
): string[] {
  return REFERENCE_VECTOR_LAYERS.filter((layerName) => {
    if (!layerName.startsWith(`${pilotRegion}_`)) {
      return false;
    }
    if (!kinds || kinds.length === 0) {
      return true;
    }
    const kind = referenceOverlayKind(layerName);
    return kind != null && kinds.includes(kind);
  });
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

function aqHeatmapWeight(metric: AqMapMetric = "pm25"): unknown[] {
  return buildInterpolateStops(metric, AQ_HEATMAP_STOPS[metric]) as unknown[];
}

/** Data-driven circle paint for AQ stations (PM2.5) or vulnerability POIs. */
export function pointCirclePaint(
  layerId: string,
  options: { heatSymbology?: boolean; aqMetric?: AqMapMetric } = {},
): Record<string, unknown> {
  const aqMetric = options.aqMetric ?? "pm25";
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

    const radiusStops = AQ_HEATMAP_STOPS[aqMetric];
    const mid = radiusStops[Math.min(2, radiusStops.length - 1)][0];
    const high = radiusStops[radiusStops.length - 1][0];

    return {
      "circle-radius": [
        "interpolate",
        ["linear"],
        ["zoom"],
        8,
        [
          "interpolate",
          ["linear"],
          propNumber(aqMetric),
          0,
          5,
          mid,
          8,
          high,
          11,
        ],
        14,
        [
          "interpolate",
          ["linear"],
          propNumber(aqMetric),
          0,
          8,
          mid,
          14,
          high,
          20,
        ],
      ],
      "circle-color": buildInterpolateStops(aqMetric, AQ_COLOR_STOPS[aqMetric]),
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
export function aqHeatmapPaint(metric: AqMapMetric = "pm25"): Record<string, unknown> {
  return {
    "heatmap-weight": aqHeatmapWeight(metric),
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

function highwayClass(): unknown[] {
  return [
    "downcase",
    ["to-string", ["coalesce", ["get", "highway"], ""]],
  ];
}

function roadWidthByZoom(stops: {
  motorway: [number, number, number];
  trunk: [number, number, number];
  primary: [number, number, number];
  secondary: [number, number, number];
  tertiary: [number, number, number];
  other: [number, number, number];
}): unknown[] {
  const at = (index: 0 | 1 | 2) => [
    "match",
    highwayClass(),
    "motorway",
    stops.motorway[index],
    "trunk",
    stops.trunk[index],
    "primary",
    stops.primary[index],
    "secondary",
    stops.secondary[index],
    "tertiary",
    stops.tertiary[index],
    stops.other[index],
  ];

  return [
    "interpolate",
    ["linear"],
    ["zoom"],
    6,
    at(0),
    12,
    at(1),
    16,
    at(2),
  ];
}

export function roadHitPaint(): Record<string, unknown> {
  return {
    "line-color": "#000000",
    "line-opacity": 0,
    "line-width": [
      "interpolate",
      ["linear"],
      ["zoom"],
      6,
      8,
      10,
      12,
      14,
      18,
      16,
      24,
    ],
  };
}

export function roadCasingPaint(): Record<string, unknown> {
  return {
    "line-color": "#ffffff",
    "line-opacity": 0.9,
    "line-width": roadWidthByZoom({
      motorway: [3, 8, 14],
      trunk: [2.5, 7, 12],
      primary: [2.2, 6, 10],
      secondary: [1.8, 4.5, 8],
      tertiary: [1.4, 3.5, 6],
      other: [1, 2.5, 4.5],
    }),
  };
}

export function roadLinePaint(): Record<string, unknown> {
  return {
    "line-color": [
      "match",
      highwayClass(),
      "motorway",
      "#c92a2a",
      "trunk",
      "#e8590c",
      "primary",
      "#f08c00",
      "secondary",
      "#fcc419",
      "tertiary",
      "#748ffc",
      "residential",
      "#868e96",
      "service",
      "#adb5bd",
      "track",
      "#a1744a",
      "path",
      "#94d82d",
      "#495057",
    ],
    "line-opacity": 0.95,
    "line-width": roadWidthByZoom({
      motorway: [1.6, 4.5, 9],
      trunk: [1.4, 4, 7.5],
      primary: [1.2, 3.2, 6],
      secondary: [1, 2.5, 4.5],
      tertiary: [0.8, 2, 3.5],
      other: [0.6, 1.4, 2.5],
    }),
  };
}

export function landuseFillPaint(): Record<string, unknown> {
  return {
    "fill-color": [
      "match",
      [
        "downcase",
        [
          "to-string",
          [
            "coalesce",
            ["get", "landuse_class"],
            ["get", "landuse"],
            ["get", "fclass"],
            "",
          ],
        ],
      ],
      "urban",
      "#ffc9c9",
      "residential",
      "#ffc9c9",
      "industrial",
      "#e9ecef",
      "agricultural",
      "#d8f5a2",
      "farmland",
      "#d8f5a2",
      "forest",
      "#8ce99a",
      "wood",
      "#8ce99a",
      "water",
      "#a5d8ff",
      "wetland",
      "#99e9f2",
      "#c0eb75",
    ],
    "fill-opacity": 0.28,
  };
}

export function landuseLinePaint(): Record<string, unknown> {
  return {
    "line-color": "#2b8a3e",
    "line-width": 0.8,
    "line-opacity": 0.55,
  };
}

export function adminFillPaint(): Record<string, unknown> {
  return {
    "fill-color": "#748ffc",
    "fill-opacity": 0.06,
  };
}

export function adminLinePaint(): Record<string, unknown> {
  return {
    "line-color": "#364fc7",
    "line-width": [
      "interpolate",
      ["linear"],
      ["zoom"],
      6,
      1.2,
      10,
      2,
      14,
      3,
    ],
    "line-dasharray": [2, 1.5],
    "line-opacity": 0.9,
  };
}

export function defaultPolygonFillPaint(): Record<string, unknown> {
  return {
    "fill-color": "#74c0fc",
    "fill-opacity": 0.25,
  };
}

export function defaultPolygonLinePaint(): Record<string, unknown> {
  return {
    "line-color": "#1864ab",
    "line-width": 1.2,
  };
}

export function defaultLinePaint(): Record<string, unknown> {
  return {
    "line-color": "#4c6ef5",
    "line-width": 1.5,
    "line-opacity": 0.85,
  };
}
