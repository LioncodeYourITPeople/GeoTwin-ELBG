"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import { Info, MapPin } from "lucide-react";
import maplibregl from "maplibre-gl";

import { MapControls, CollapsibleMapInfoBox, MapInfoHud } from "@/components/map/map-controls";
import {
  INDICATOR_COLORS,
  PILOT_MAP_BOUNDS,
  fitBoundsCoords,
  layerBbox,
  layersToFeatureCollection,
} from "@/lib/layer-geojson";
import {
  formatIndicatorValue,
  humanizeIndicatorId,
  type IndicatorMeta,
} from "@/lib/layer-indicators";
import type { RasterLayerItem } from "@/lib/layer-types";
import {
  DEFAULT_MAP_DISPLAY,
  getBasemapStyle,
  type MapDisplaySettings,
} from "@/lib/map-config";
import {
  adminFillPaint,
  adminLinePaint,
  aqHeatmapPaint,
  buildRasterTileUrl,
  buildVectorGeoJsonUrl,
  defaultLinePaint,
  defaultPolygonFillPaint,
  defaultPolygonLinePaint,
  vulensClusterFillPaint,
  vulensClusterLinePaint,
  landuseFillPaint,
  landuseLinePaint,
  pointCirclePaint,
  referenceOverlayKind,
  roadCasingPaint,
  roadHitPaint,
  roadLinePaint,
  supportsAqHeatmap,
} from "@/lib/map-layers";
import type {
  MapGeometryKind,
  RasterTileOverlayConfig,
  VectorOverlayConfig,
} from "@/lib/map-layer-types";

import "maplibre-gl/dist/maplibre-gl.css";

const SOURCE_ID = "environmental-layers";
const FILL_LAYER_ID = "environmental-layers-fill";
const LINE_LAYER_ID = "environmental-layers-line";
const SELECTED_LINE_LAYER_ID = "environmental-layers-selected";
const HOVER_LINE_LAYER_ID = "environmental-layers-hover";
const VECTOR_SOURCE_PREFIX = "map-vector-";
const VECTOR_FILL_PREFIX = "map-vector-fill-";
const VECTOR_LINE_PREFIX = "map-vector-line-";
const VECTOR_CASING_PREFIX = "map-vector-casing-";
const VECTOR_HIT_PREFIX = "map-vector-hit-";
const VECTOR_CIRCLE_PREFIX = "map-vector-circle-";
const VECTOR_HEATMAP_PREFIX = "map-vector-heatmap-";
const RASTER_TILE_SOURCE_PREFIX = "map-raster-tile-";
const RASTER_TILE_LAYER_PREFIX = "map-raster-tile-layer-";

/**
 * Stable paint order:
 * land-use / boundaries → footprint fill → indicator raster → roads →
 * footprint outlines → points.
 * Raster sits above the amber footprint fill so DEM/NDVI tiles are not
 * covered by a solid bbox wash; roads stay above the raster for readability.
 */
function overlayStackRank(layerId: string): number {
  if (layerId.startsWith(VECTOR_FILL_PREFIX)) {
    const id = layerId.slice(VECTOR_FILL_PREFIX.length);
    const kind = referenceOverlayKind(id);
    if (id === "vulens_clusters") {
      return 52;
    }
    if (kind === "landuse") {
      return 20;
    }
    if (kind === "boundaries") {
      return 30;
    }
    return 25;
  }
  if (layerId === FILL_LAYER_ID) {
    return 40;
  }
  if (layerId === RASTER_TILE_LAYER_PREFIX) {
    return 50;
  }
  if (layerId.startsWith(VECTOR_LINE_PREFIX)) {
    const id = layerId.slice(VECTOR_LINE_PREFIX.length);
    const kind = referenceOverlayKind(id);
    if (id === "vulens_clusters") {
      return 54;
    }
    if (kind === "landuse") {
      return 22;
    }
    if (kind === "boundaries") {
      return 35;
    }
    if (kind === "roads") {
      return 60;
    }
    return 55;
  }
  if (layerId.startsWith(VECTOR_CASING_PREFIX)) {
    return 58;
  }
  if (layerId.startsWith(VECTOR_HIT_PREFIX)) {
    return 65;
  }
  if (layerId === LINE_LAYER_ID) {
    return 70;
  }
  if (layerId === HOVER_LINE_LAYER_ID) {
    return 80;
  }
  if (layerId === SELECTED_LINE_LAYER_ID) {
    return 90;
  }
  if (layerId.startsWith(VECTOR_CIRCLE_PREFIX)) {
    return 100;
  }
  if (layerId.startsWith(VECTOR_HEATMAP_PREFIX)) {
    return 95;
  }
  return 0;
}

function reorderOverlayStack(map: maplibregl.Map) {
  if (!canUseMapStyle(map)) {
    return;
  }
  const managed = safeGetStyleLayers(map)
    .map((layer) => layer.id)
    .filter((id) => overlayStackRank(id) > 0)
    .sort((a, b) => overlayStackRank(a) - overlayStackRank(b));

  for (const layerId of managed) {
    try {
      if (hasLayer(map, layerId)) {
        map.moveLayer(layerId);
      }
    } catch {
      // Style may be mid-reload.
    }
  }
}

let workerConfigured = false;

function configureMapLibreWorker() {
  if (typeof window === "undefined" || workerConfigured) {
    return;
  }

  const workerFile =
    process.env.NODE_ENV === "development"
      ? "/maplibre-gl-csp-worker-dev.js"
      : "/maplibre-gl-csp-worker.js";

  maplibregl.setWorkerUrl(`${window.location.origin}${workerFile}`);
  workerConfigured = true;
}

function isMapAlive(map: maplibregl.Map | null): map is maplibregl.Map {
  if (!map) {
    return false;
  }
  try {
    return map.getCanvas()?.isConnected ?? false;
  } catch {
    return false;
  }
}

function canUseMapStyle(map: maplibregl.Map | null): map is maplibregl.Map {
  if (!isMapAlive(map)) {
    return false;
  }
  try {
    return map.isStyleLoaded() === true;
  } catch {
    return false;
  }
}

function hasLayer(map: maplibregl.Map, layerId: string): boolean {
  if (!canUseMapStyle(map)) {
    return false;
  }
  try {
    return map.getLayer(layerId) != null;
  } catch {
    return false;
  }
}

function safeGetStyleLayers(map: maplibregl.Map): { id: string }[] {
  if (!canUseMapStyle(map)) {
    return [];
  }
  try {
    return map.getStyle().layers ?? [];
  } catch {
    return [];
  }
}

function isIgnorableMapError(message: string): boolean {
  return (
    message.includes("not, or is no longer, usable") ||
    message.includes("Failed to fetch") ||
    message.includes("could not be decoded") ||
    message.includes("AJAXError") ||
    message.includes("this.style is undefined") ||
    message.includes("Style is not done loading") ||
    message.includes("already exists on this map")
  );
}

function isDuplicateMapResourceError(error: unknown): boolean {
  const message = error instanceof Error ? error.message : String(error);
  return message.includes("already exists on this map");
}

function addLayerIfMissing(
  map: maplibregl.Map,
  layer: maplibregl.AddLayerObject,
  beforeId?: string,
): void {
  if (map.getLayer(layer.id)) {
    return;
  }

  try {
    if (beforeId) {
      map.addLayer(layer, beforeId);
    } else {
      map.addLayer(layer);
    }
  } catch (error) {
    if (!map.getLayer(layer.id) && !isDuplicateMapResourceError(error)) {
      throw error;
    }
  }
}

function ensureGeoJsonSource(
  map: maplibregl.Map,
  sourceId: string,
  data: GeoJSON.FeatureCollection,
): maplibregl.GeoJSONSource {
  const existingSource = map.getSource(sourceId) as maplibregl.GeoJSONSource | undefined;
  if (existingSource) {
    existingSource.setData(data);
    return existingSource;
  }

  try {
    map.addSource(sourceId, {
      type: "geojson",
      data,
    });
  } catch (error) {
    if (!map.getSource(sourceId) && !isDuplicateMapResourceError(error)) {
      throw error;
    }
  }

  const source = map.getSource(sourceId) as maplibregl.GeoJSONSource | undefined;
  if (!source) {
    throw new Error(`Failed to create GeoJSON source "${sourceId}"`);
  }

  source.setData(data);
  return source;
}

function formatDate(value: string) {
  return new Date(value).toLocaleDateString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

export type VectorOverlayState = VectorOverlayConfig;

export type RasterTileOverlayState = RasterTileOverlayConfig;

type LayersMapProps = {
  layers: RasterLayerItem[];
  selectedLayer: RasterLayerItem | null;
  selectedId: number | null;
  onSelectLayer: (id: number | null) => void;
  vectorOverlays: VectorOverlayState[];
  /** Explicit AQ heatmap toggle — preferred over reading overlay.heatmap alone. */
  aqHeatmapEnabled?: boolean;
  rasterTileOverlay: RasterTileOverlayState | null;
  indicatorMeta?: IndicatorMeta | null;
  showRasterLegend?: boolean;
  initialDisplay?: Partial<MapDisplaySettings>;
};

type HoverState = {
  id: number;
  indicator: string;
  pilotRegion: string;
  x: number;
  y: number;
};

function addLayerSource(map: maplibregl.Map, layers: RasterLayerItem[]) {
  if (!canUseMapStyle(map)) {
    return;
  }

  const data = layersToFeatureCollection(layers);

  if (map.getSource(SOURCE_ID)) {
    (map.getSource(SOURCE_ID) as maplibregl.GeoJSONSource).setData(data);
    return;
  }

  map.addSource(SOURCE_ID, {
    type: "geojson",
    data,
  });

  map.addLayer({
    id: FILL_LAYER_ID,
    type: "fill",
    source: SOURCE_ID,
    paint: {
      "fill-color": ["get", "color"],
      "fill-opacity": 0.2,
    },
  });

  map.addLayer({
    id: LINE_LAYER_ID,
    type: "line",
    source: SOURCE_ID,
    paint: {
      "line-color": ["get", "color"],
      "line-width": 1.5,
    },
  });

  map.addLayer({
    id: HOVER_LINE_LAYER_ID,
    type: "line",
    source: SOURCE_ID,
    filter: ["==", ["get", "id"], -1],
    paint: {
      "line-color": ["get", "color"],
      "line-width": 2.5,
      "line-opacity": 0.9,
    },
  });

  map.addLayer({
    id: SELECTED_LINE_LAYER_ID,
    type: "line",
    source: SOURCE_ID,
    filter: ["==", ["get", "id"], -1],
    paint: {
      "line-color": "#0f172a",
      "line-width": 3,
    },
  });
}

function applyDisplaySettings(
  map: maplibregl.Map,
  display: MapDisplaySettings,
  selectedId: number | null,
  hoverId: number | null,
  options?: { suppressFootprintFill?: boolean },
) {
  if (!canUseMapStyle(map)) {
    return;
  }

  const footprintVisibility = display.showFootprints ? "visible" : "none";
  const showFill =
    display.showFootprints &&
    display.showFootprintFill &&
    !options?.suppressFootprintFill;

  for (const layerId of [FILL_LAYER_ID, LINE_LAYER_ID, HOVER_LINE_LAYER_ID, SELECTED_LINE_LAYER_ID]) {
    if (!hasLayer(map, layerId)) {
      continue;
    }
    map.setLayoutProperty(layerId, "visibility", footprintVisibility);
  }

  if (hasLayer(map, FILL_LAYER_ID)) {
    map.setLayoutProperty(
      FILL_LAYER_ID,
      "visibility",
      showFill ? "visible" : "none",
    );
    map.setPaintProperty(FILL_LAYER_ID, "fill-opacity", [
      "case",
      ["==", ["get", "id"], selectedId ?? -1],
      Math.min(display.footprintFillOpacity + 0.15, 0.75),
      ["==", ["get", "id"], hoverId ?? -1],
      Math.min(display.footprintFillOpacity + 0.1, 0.6),
      display.footprintFillOpacity,
    ]);
  }

  if (hasLayer(map, LINE_LAYER_ID)) {
    map.setLayoutProperty(
      LINE_LAYER_ID,
      "visibility",
      display.showFootprints && display.showFootprintLines ? "visible" : "none",
    );
    map.setPaintProperty(LINE_LAYER_ID, "line-width", display.footprintLineWidth);
  }
}

function applySelection(
  map: maplibregl.Map,
  selectedId: number | null,
  hoverId: number | null,
) {
  if (!canUseMapStyle(map)) {
    return;
  }

  if (hasLayer(map, SELECTED_LINE_LAYER_ID)) {
    map.setFilter(SELECTED_LINE_LAYER_ID, [
      "==",
      ["get", "id"],
      selectedId ?? -1,
    ]);
  }

  if (hasLayer(map, HOVER_LINE_LAYER_ID)) {
    map.setFilter(HOVER_LINE_LAYER_ID, [
      "all",
      ["==", ["get", "id"], hoverId ?? -1],
      ["!=", ["get", "id"], selectedId ?? -1],
    ]);
  }
}

function removeVectorOverlay(map: maplibregl.Map, layerId: string) {
  if (!canUseMapStyle(map)) {
    return;
  }

  const sourceId = `${VECTOR_SOURCE_PREFIX}${layerId}`;
  for (const mapLayerId of [
    `${VECTOR_HEATMAP_PREFIX}${layerId}`,
    `${VECTOR_HIT_PREFIX}${layerId}`,
    `${VECTOR_CIRCLE_PREFIX}${layerId}`,
    `${VECTOR_LINE_PREFIX}${layerId}`,
    `${VECTOR_CASING_PREFIX}${layerId}`,
    `${VECTOR_FILL_PREFIX}${layerId}`,
  ]) {
    if (hasLayer(map, mapLayerId)) {
      map.removeLayer(mapLayerId);
    }
  }
  if (map.getSource(sourceId)) {
    map.removeSource(sourceId);
  }
}

function listActiveOverlayIds(map: maplibregl.Map): string[] {
  const ids = new Set<string>();
  for (const layer of safeGetStyleLayers(map)) {
    for (const prefix of [
      VECTOR_FILL_PREFIX,
      VECTOR_LINE_PREFIX,
      VECTOR_CASING_PREFIX,
      VECTOR_HIT_PREFIX,
      VECTOR_CIRCLE_PREFIX,
      VECTOR_HEATMAP_PREFIX,
    ]) {
      if (layer.id.startsWith(prefix)) {
        ids.add(layer.id.slice(prefix.length));
      }
    }
  }
  return [...ids];
}

function escapeHtml(value: string): string {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function formatPropNumber(value: unknown, digits = 1): string {
  const num = typeof value === "number" ? value : Number(value);
  if (!Number.isFinite(num)) {
    return "—";
  }
  return num.toFixed(digits);
}

function vectorLayerTitle(layerId: string): string {
  const kind = referenceOverlayKind(layerId);
  if (kind === "roads") {
    return "Road";
  }
  if (kind === "landuse") {
    return "Land use";
  }
  if (kind === "boundaries") {
    return "Administrative boundary";
  }
  if (layerId === "aq_observations") {
    return "Air quality observation";
  }
  if (layerId === "poi_vulnerability") {
    return "Vulnerable facility";
  }
  return layerId.replaceAll("_", " ");
}

function buildVectorFeaturePopupHtml(
  layerId: string,
  props: Record<string, unknown>,
): string {
  const pilot =
    typeof props.pilot_region === "string" ? props.pilot_region : "";
  const entityType =
    typeof props.entity_type === "string" ? props.entity_type : "";
  const entityId = typeof props.entity_id === "string" ? props.entity_id : "";
  const observedAt =
    typeof props.observed_at === "string" ? props.observed_at : "";
  const kind = referenceOverlayKind(layerId);

  const title = vectorLayerTitle(layerId);
  const rows: string[] = [];

  if (kind === "roads") {
    const highway =
      typeof props.highway === "string" ? props.highway : "";
    const name =
      typeof props.name === "string"
        ? props.name
        : typeof props.ref === "string"
          ? props.ref
          : "";
    if (name) {
      rows.push(
        `<div><span style="color:#64748b">Name:</span> ${escapeHtml(name)}</div>`,
      );
    }
    if (highway) {
      rows.push(
        `<div><span style="color:#64748b">Class:</span> ${escapeHtml(highway)}</div>`,
      );
    }
    if (typeof props.surface === "string" && props.surface) {
      rows.push(
        `<div><span style="color:#64748b">Surface:</span> ${escapeHtml(props.surface)}</div>`,
      );
    }
  }

  if (kind === "landuse") {
    const landuse =
      typeof props.landuse_class === "string"
        ? props.landuse_class
        : typeof props.landuse === "string"
          ? props.landuse
          : typeof props.fclass === "string"
            ? props.fclass
            : "";
    if (landuse) {
      rows.push(
        `<div><span style="color:#64748b">Class:</span> ${escapeHtml(landuse)}</div>`,
      );
    }
  }

  if (kind === "boundaries") {
    const name =
      typeof props.name === "string"
        ? props.name
        : typeof props.admin_name === "string"
          ? props.admin_name
          : "";
    const level =
      props.admin_level != null ? String(props.admin_level) : "";
    if (name) {
      rows.push(
        `<div><span style="color:#64748b">Name:</span> ${escapeHtml(name)}</div>`,
      );
    }
    if (level) {
      rows.push(
        `<div><span style="color:#64748b">Admin level:</span> ${escapeHtml(level)}</div>`,
      );
    }
  }

  if (pilot) {
    rows.push(`<div><span style="color:#64748b">Pilot:</span> ${escapeHtml(pilot)}</div>`);
  }
  if (entityType) {
    rows.push(
      `<div><span style="color:#64748b">Type:</span> ${escapeHtml(entityType)}</div>`,
    );
  }
  if (layerId === "aq_observations" || props.pm25 != null) {
    rows.push(
      `<div><span style="color:#64748b">PM2.5:</span> ${formatPropNumber(props.pm25)} µg/m³</div>`,
    );
  }
  if (props.no2 != null) {
    rows.push(
      `<div><span style="color:#64748b">NO₂:</span> ${formatPropNumber(props.no2)} µg/m³</div>`,
    );
  }
  if (props.pm10 != null) {
    rows.push(
      `<div><span style="color:#64748b">PM10:</span> ${formatPropNumber(props.pm10)} µg/m³</div>`,
    );
  }
  if (props.o3 != null) {
    rows.push(
      `<div><span style="color:#64748b">O₃:</span> ${formatPropNumber(props.o3)} µg/m³</div>`,
    );
  }
  if (layerId === "poi_vulnerability" || props.vulnerability_score != null) {
    rows.push(
      `<div><span style="color:#64748b">Vulnerability:</span> ${formatPropNumber(props.vulnerability_score, 2)}</div>`,
    );
  }
  if (props.alert_active === true || props.alert_active === "true") {
    const metric =
      typeof props.alert_metric === "string"
        ? props.alert_metric
        : typeof props.alert_pollutant === "string"
          ? props.alert_pollutant
          : "metric";
    const level =
      typeof props.alert_level === "string" ? props.alert_level : "high";
    rows.push(
      `<div style="margin-top:6px;padding:4px 6px;border-radius:4px;background:#fef2f2;color:#991b1b"><strong>Active alert</strong> · ${escapeHtml(String(level))} · ${escapeHtml(String(metric).toUpperCase())} ${formatPropNumber(props.alert_value)}</div>`,
    );
    if (props.alert_threshold != null) {
      rows.push(
        `<div><span style="color:#64748b">Threshold:</span> ${formatPropNumber(props.alert_threshold)}</div>`,
      );
    }
  }
  if (observedAt) {
    rows.push(
      `<div style="color:#64748b;font-size:11px;margin-top:4px">${escapeHtml(observedAt)}</div>`,
    );
  }
  if (entityId) {
    rows.push(
      `<div style="color:#94a3b8;font-size:11px;margin-top:2px;word-break:break-all">${escapeHtml(entityId)}</div>`,
    );
  }
  if (typeof props.source_id === "string" && props.source_id && kind) {
    rows.push(
      `<div style="color:#94a3b8;font-size:11px;margin-top:2px;word-break:break-all">${escapeHtml(props.source_id)}</div>`,
    );
  }

  return `
    <div style="font-family: system-ui, sans-serif; font-size: 13px; line-height: 1.4; min-width: 180px;">
      <strong>${escapeHtml(title)}</strong>
      <div style="margin-top: 6px;">${rows.join("")}</div>
    </div>
  `;
}

function applyPaintProperties(
  map: maplibregl.Map,
  layerId: string,
  paint: Record<string, unknown>,
) {
  for (const [key, value] of Object.entries(paint)) {
    map.setPaintProperty(layerId, key, value);
  }
}

function syncAqHeatmapLayer(
  map: maplibregl.Map,
  {
    heatmapId,
    circleId,
    sourceId,
    visible,
    aqMetric = "pm25",
  }: {
    heatmapId: string;
    circleId: string;
    sourceId: string;
    visible: boolean;
    aqMetric?: import("@/lib/map-layers").AqMapMetric;
  },
) {
  const layerExists = () => {
    try {
      return map.getLayer(heatmapId) != null;
    } catch {
      return false;
    }
  };

  if (!visible) {
    if (layerExists()) {
      try {
        map.setLayoutProperty(heatmapId, "visibility", "none");
      } catch {
        // best-effort before remove
      }
      try {
        map.removeLayer(heatmapId);
      } catch {
        // already gone
      }
    }
    return;
  }

  if (layerExists()) {
    try {
      map.setLayoutProperty(heatmapId, "visibility", "visible");
      applyPaintProperties(map, heatmapId, aqHeatmapPaint(aqMetric));
    } catch {
      // ignore
    }
    return;
  }

  addLayerIfMissing(
    map,
    {
      id: heatmapId,
      type: "heatmap",
      source: sourceId,
      layout: { visibility: "visible" },
      paint: aqHeatmapPaint(aqMetric),
    } as maplibregl.AddLayerObject,
    (() => {
      try {
        return map.getLayer(circleId) ? circleId : undefined;
      } catch {
        return undefined;
      }
    })(),
  );
}

function ensureVectorLayers(
  map: maplibregl.Map,
  layerId: string,
  geometry: MapGeometryKind,
  sourceId: string,
  options: { heatmap?: boolean; aqMetric?: import("@/lib/map-layers").AqMapMetric } = {},
) {
  const heatmap = Boolean(options.heatmap);
  const aqMetric = options.aqMetric ?? "pm25";
  if (geometry === "point") {
    const heatmapId = `${VECTOR_HEATMAP_PREFIX}${layerId}`;
    const circleId = `${VECTOR_CIRCLE_PREFIX}${layerId}`;
    const wantsHeatmap = heatmap && supportsAqHeatmap(layerId);
    const circlePaint = pointCirclePaint(layerId, {
      heatSymbology: wantsHeatmap,
      aqMetric,
    });

    if (supportsAqHeatmap(layerId)) {
      syncAqHeatmapLayer(map, {
        heatmapId,
        circleId,
        sourceId,
        visible: wantsHeatmap,
        aqMetric,
      });
    } else if (hasLayer(map, heatmapId)) {
      map.removeLayer(heatmapId);
    }

    if (!hasLayer(map, circleId)) {
      addLayerIfMissing(map, {
        id: circleId,
        type: "circle",
        source: sourceId,
        paint: circlePaint,
      } as maplibregl.AddLayerObject);
    } else {
      applyPaintProperties(map, circleId, circlePaint);
    }

    if (hasLayer(map, heatmapId) && hasLayer(map, circleId)) {
      try {
        map.moveLayer(heatmapId, circleId);
      } catch {
        // ignore if style briefly unavailable
      }
    }
    return;
  }

  const kind = referenceOverlayKind(layerId);

  if (geometry === "polygon") {
    const fillPaint =
      layerId === "vulens_clusters"
        ? vulensClusterFillPaint()
        : kind === "landuse"
          ? landuseFillPaint()
          : kind === "boundaries"
            ? adminFillPaint()
            : defaultPolygonFillPaint();
    const linePaint =
      layerId === "vulens_clusters"
        ? vulensClusterLinePaint()
        : kind === "landuse"
          ? landuseLinePaint()
          : kind === "boundaries"
            ? adminLinePaint()
            : defaultPolygonLinePaint();

    const fillId = `${VECTOR_FILL_PREFIX}${layerId}`;
    const lineId = `${VECTOR_LINE_PREFIX}${layerId}`;

    if (!hasLayer(map, fillId)) {
      addLayerIfMissing(map, {
        id: fillId,
        type: "fill",
        source: sourceId,
        paint: fillPaint,
      } as maplibregl.AddLayerObject);
    } else {
      applyPaintProperties(map, fillId, fillPaint);
    }

    if (!hasLayer(map, lineId)) {
      addLayerIfMissing(map, {
        id: lineId,
        type: "line",
        source: sourceId,
        paint: linePaint,
      } as maplibregl.AddLayerObject);
    } else {
      applyPaintProperties(map, lineId, linePaint);
    }
    return;
  }

  // Line geometries (roads and generic lines)
  if (kind === "roads") {
    const casingId = `${VECTOR_CASING_PREFIX}${layerId}`;
    const lineId = `${VECTOR_LINE_PREFIX}${layerId}`;
    const hitId = `${VECTOR_HIT_PREFIX}${layerId}`;
    const casingPaint = roadCasingPaint();
    const linePaint = roadLinePaint();
    const hitPaint = roadHitPaint();

    if (!hasLayer(map, casingId)) {
      addLayerIfMissing(map, {
        id: casingId,
        type: "line",
        source: sourceId,
        layout: { "line-cap": "round", "line-join": "round" },
        paint: casingPaint,
      } as maplibregl.AddLayerObject);
    } else {
      applyPaintProperties(map, casingId, casingPaint);
    }

    if (!hasLayer(map, lineId)) {
      addLayerIfMissing(map, {
        id: lineId,
        type: "line",
        source: sourceId,
        layout: { "line-cap": "round", "line-join": "round" },
        paint: linePaint,
      } as maplibregl.AddLayerObject);
    } else {
      applyPaintProperties(map, lineId, linePaint);
    }

    if (!hasLayer(map, hitId)) {
      addLayerIfMissing(map, {
        id: hitId,
        type: "line",
        source: sourceId,
        layout: { "line-cap": "round", "line-join": "round" },
        paint: hitPaint,
      } as maplibregl.AddLayerObject);
    } else {
      applyPaintProperties(map, hitId, hitPaint);
    }
    return;
  }

  const lineId = `${VECTOR_LINE_PREFIX}${layerId}`;
  const hitId = `${VECTOR_HIT_PREFIX}${layerId}`;
  const linePaint = defaultLinePaint();
  const hitPaint = roadHitPaint();

  if (!hasLayer(map, lineId)) {
    addLayerIfMissing(map, {
      id: lineId,
      type: "line",
      source: sourceId,
      paint: linePaint,
    } as maplibregl.AddLayerObject);
  } else {
    applyPaintProperties(map, lineId, linePaint);
  }

  if (!hasLayer(map, hitId)) {
    addLayerIfMissing(map, {
      id: hitId,
      type: "line",
      source: sourceId,
      paint: hitPaint,
    } as maplibregl.AddLayerObject);
  } else {
    applyPaintProperties(map, hitId, hitPaint);
  }
}

function removeRasterTileOverlay(map: maplibregl.Map) {
  if (!canUseMapStyle(map)) {
    return;
  }

  const sourceId = RASTER_TILE_SOURCE_PREFIX;
  const rasterLayerId = RASTER_TILE_LAYER_PREFIX;
  if (hasLayer(map, rasterLayerId)) {
    map.removeLayer(rasterLayerId);
  }
  if (map.getSource(sourceId)) {
    map.removeSource(sourceId);
  }
}

function applyVectorOverlayData(
  map: maplibregl.Map,
  overlays: VectorOverlayState[],
  dataByLayerId: Record<string, GeoJSON.FeatureCollection>,
) {
  if (!canUseMapStyle(map)) {
    return;
  }

  const activeVisible = new Set(
    overlays.filter((overlay) => overlay.visible).map((overlay) => overlay.layerId),
  );

  for (const layerId of listActiveOverlayIds(map)) {
    if (!activeVisible.has(layerId)) {
      removeVectorOverlay(map, layerId);
    }
  }

  for (const overlay of overlays) {
    if (!overlay.visible) {
      removeVectorOverlay(map, overlay.layerId);
      continue;
    }

    const data = dataByLayerId[overlay.layerId];
    if (!data) {
      continue;
    }

    const sourceId = `${VECTOR_SOURCE_PREFIX}${overlay.layerId}`;
    ensureGeoJsonSource(map, sourceId, data);
    ensureVectorLayers(map, overlay.layerId, overlay.geometry, sourceId, {
      heatmap: Boolean(overlay.heatmap),
      aqMetric: overlay.aqMetric,
    });
  }

  reorderOverlayStack(map);
}

function rasterSourceSignature(overlay: RasterTileOverlayState): string {
  const boundsKey = overlay.bounds?.join(",") ?? "";
  return `${overlay.layerId}:${boundsKey}`;
}

function syncRasterTileOverlay(
  map: maplibregl.Map,
  overlay: RasterTileOverlayState | null,
) {
  if (!canUseMapStyle(map)) {
    return;
  }

  if (!overlay?.visible) {
    removeRasterTileOverlay(map);
    return;
  }

  const sourceId = RASTER_TILE_SOURCE_PREFIX;
  const rasterLayerId = RASTER_TILE_LAYER_PREFIX;
  const tileUrl = buildRasterTileUrl(overlay.layerId);
  const signature = rasterSourceSignature(overlay);
  const existingSource = map.getSource(sourceId) as
    | (maplibregl.RasterTileSource & { aquaguardSignature?: string })
    | undefined;

  // Recreate when layer/bounds change so MapLibre does not keep stale
  // world-covering tiles from a previous toggle or selection.
  if (existingSource && existingSource.aquaguardSignature !== signature) {
    removeRasterTileOverlay(map);
  }

  if (!map.getSource(sourceId)) {
    const source: maplibregl.RasterSourceSpecification = {
      type: "raster",
      tiles: [tileUrl],
      tileSize: 256,
      ...(overlay.bounds ? { bounds: overlay.bounds } : {}),
    };
    map.addSource(sourceId, source);
    const created = map.getSource(sourceId) as
      | (maplibregl.RasterTileSource & { aquaguardSignature?: string })
      | undefined;
    if (created) {
      created.aquaguardSignature = signature;
    }
    map.addLayer({
      id: rasterLayerId,
      type: "raster",
      source: sourceId,
      paint: {
        "raster-opacity": overlay.opacity,
        "raster-fade-duration": 0,
      },
    });
    reorderOverlayStack(map);
    return;
  }

  if (hasLayer(map, rasterLayerId)) {
    map.setPaintProperty(rasterLayerId, "raster-opacity", overlay.opacity);
    map.setLayoutProperty(rasterLayerId, "visibility", "visible");
  }
  reorderOverlayStack(map);
}

function buildLayerPopupHtml(layer: RasterLayerItem): string {
  const color = INDICATOR_COLORS[layer.indicator] ?? "#2563eb";
  const mean =
    typeof layer.stats.mean === "number" ? layer.stats.mean.toFixed(3) : "—";
  const validPct =
    layer.stats.valid_pixel_pct != null
      ? `${layer.stats.valid_pixel_pct}% valid pixels`
      : "";

  return `
    <div style="font-family: system-ui, sans-serif; font-size: 13px; line-height: 1.4; min-width: 200px;">
      <div style="display: flex; align-items: center; gap: 8px; margin-bottom: 6px;">
        <span style="width: 10px; height: 10px; border-radius: 9999px; background: ${color}; flex-shrink: 0;"></span>
        <strong style="text-transform: capitalize;">${layer.indicator}</strong>
        <span style="color: #64748b; font-size: 12px;">#${layer.id}</span>
      </div>
      <div style="color: #475569; text-transform: capitalize;">${layer.pilot_region}</div>
      <div style="color: #64748b; font-size: 12px; margin-top: 4px;">
        ${formatDate(layer.composite_start)} – ${formatDate(layer.composite_end)}
      </div>
      <div style="margin-top: 8px; font-size: 12px;">
        <span style="color: #64748b;">Mean:</span> ${mean}
        ${validPct ? `<span style="color: #94a3b8;"> · ${validPct}</span>` : ""}
      </div>
      ${
        layer.public_url
          ? `<a href="${layer.public_url}" target="_blank" rel="noreferrer" style="display: inline-block; margin-top: 8px; color: #2563eb; font-size: 12px;">Open COG ↗</a>`
          : ""
      }
    </div>
  `;
}

function layerCentroid(layer: RasterLayerItem): [number, number] | null {
  const bbox = layerBbox(layer);
  if (!bbox) {
    return null;
  }
  return [(bbox.west + bbox.east) / 2, (bbox.south + bbox.north) / 2];
}

export function LayersMap({
  layers,
  selectedLayer,
  selectedId,
  onSelectLayer,
  vectorOverlays,
  aqHeatmapEnabled = false,
  rasterTileOverlay,
  indicatorMeta = null,
  showRasterLegend = false,
  initialDisplay,
}: LayersMapProps) {
  const t = useTranslations("map");
  const ti = useTranslations("indicators");
  const shellRef = useRef<HTMLDivElement | null>(null);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const popupRef = useRef<maplibregl.Popup | null>(null);
  const layersRef = useRef(layers);
  const selectedIdRef = useRef(selectedId);
  const onSelectRef = useRef(onSelectLayer);
  const displayRef = useRef<MapDisplaySettings>({
    ...DEFAULT_MAP_DISPLAY,
    ...initialDisplay,
  });
  const hoverIdRef = useRef<number | null>(null);
  const rasterTileOverlayRef = useRef(rasterTileOverlay);
  const interactivityBoundRef = useRef(false);
  const basemapRef = useRef(
    initialDisplay?.basemapId ?? DEFAULT_MAP_DISPLAY.basemapId,
  );

  const [mapError, setMapError] = useState<string | null>(null);
  const [mapReady, setMapReady] = useState(false);
  const [vectorOverlayData, setVectorOverlayData] = useState<
    Record<string, GeoJSON.FeatureCollection>
  >({});
  const [vectorOverlayStatus, setVectorOverlayStatus] = useState<{
    loading: boolean;
    errors: string[];
    featureCounts: Record<string, number>;
  }>({ loading: false, errors: [], featureCounts: {} });
  const [display, setDisplay] = useState<MapDisplaySettings>({
    ...DEFAULT_MAP_DISPLAY,
    ...initialDisplay,
  });
  const [hover, setHover] = useState<HoverState | null>(null);
  const [cursor, setCursor] = useState<{
    lng: number;
    lat: number;
    zoom: number;
  } | null>(null);
  const [viewState, setViewState] = useState({ zoom: 8, lat: 41.35 });
  const [isFullscreen, setIsFullscreen] = useState(false);
  const prevSelectedIdRef = useRef<number | null>(null);

  useEffect(() => {
    layersRef.current = layers;
  }, [layers]);

  useEffect(() => {
    selectedIdRef.current = selectedId;
  }, [selectedId]);

  useEffect(() => {
    onSelectRef.current = onSelectLayer;
  }, [onSelectLayer]);

  useEffect(() => {
    displayRef.current = display;
  }, [display]);

  useEffect(() => {
    rasterTileOverlayRef.current = rasterTileOverlay;
  }, [rasterTileOverlay]);

  const visibleOverlayKey = vectorOverlays
    .filter((overlay) => overlay.visible)
    .map((overlay) => overlay.layerId)
    .sort()
    .join(",");
  useEffect(() => {
    const controller = new AbortController();
    const activeOverlays = vectorOverlays.filter((overlay) => overlay.visible);
    const activeIds = new Set(activeOverlays.map((overlay) => overlay.layerId));

    void (async () => {
      if (activeOverlays.length === 0) {
        setVectorOverlayStatus({ loading: false, errors: [], featureCounts: {} });
        setVectorOverlayData({});
        return;
      }

      setVectorOverlayStatus((current) => ({
        ...current,
        loading: true,
        errors: [],
      }));

      const fetched: Record<string, GeoJSON.FeatureCollection> = {};
      const errors: string[] = [];
      const featureCounts: Record<string, number> = {};

      await Promise.all(
        activeOverlays.map(async (overlay) => {
          if (controller.signal.aborted) {
            return;
          }
          try {
            const response = await fetch(buildVectorGeoJsonUrl(overlay.layerId), {
              signal: controller.signal,
              cache: "no-store",
            });
            if (controller.signal.aborted) {
              return;
            }
            if (!response.ok) {
              errors.push(`${overlay.layerId} (${response.status})`);
              return;
            }
            const data = (await response.json()) as GeoJSON.FeatureCollection;
            if (controller.signal.aborted) {
              return;
            }
            fetched[overlay.layerId] = data;
            featureCounts[overlay.layerId] = data.features?.length ?? 0;
          } catch (error) {
            if (
              controller.signal.aborted ||
              (error instanceof DOMException && error.name === "AbortError")
            ) {
              return;
            }
            errors.push(overlay.layerId);
          }
        }),
      );

      if (controller.signal.aborted) {
        return;
      }

      // Detect legacy straight-line mock roads still loaded in PostGIS.
      const roadLayers = Object.entries(fetched).filter(([layerId]) =>
        layerId.includes("osm_roads"),
      );
      for (const [layerId, data] of roadLayers) {
        const features = data.features ?? [];
        if (features.length === 0) {
          continue;
        }
        const placeholderish = features.filter((feature) => {
          const geometry = feature.geometry;
          let coords: GeoJSON.Position[] | null = null;
          if (geometry?.type === "LineString") {
            coords = geometry.coordinates;
          } else if (
            geometry?.type === "MultiLineString" &&
            geometry.coordinates.length === 1
          ) {
            coords = geometry.coordinates[0];
          }
          return (
            Array.isArray(coords) &&
            coords.length === 2 &&
            features.length <= 2
          );
        });
        if (placeholderish.length === features.length) {
          errors.push(
            `${layerId} (placeholder geometry — re-run reference_geodata with live OSM)`,
          );
        }
      }

      setVectorOverlayData((current) => {
        const next: Record<string, GeoJSON.FeatureCollection> = {};
        for (const [layerId, data] of Object.entries(current)) {
          if (activeIds.has(layerId)) {
            next[layerId] = data;
            if (!(layerId in featureCounts)) {
              featureCounts[layerId] = data.features?.length ?? 0;
            }
          }
        }
        return { ...next, ...fetched };
      });
      setVectorOverlayStatus({
        loading: false,
        errors,
        featureCounts,
      });
    })();

    return () => {
      controller.abort();
    };
    // Keys encode visible layer ids; avoid refetch on referential churn.
    // eslint-disable-next-line react-hooks/exhaustive-deps -- visibleOverlayKey
  }, [visibleOverlayKey]);

  const syncFootprintsAndRaster = useCallback((map: maplibregl.Map) => {
    if (!canUseMapStyle(map)) {
      return;
    }

    addLayerSource(map, layersRef.current);
    applySelection(map, selectedIdRef.current, hoverIdRef.current);
    applyDisplaySettings(
      map,
      displayRef.current,
      selectedIdRef.current,
      hoverIdRef.current,
      { suppressFootprintFill: Boolean(rasterTileOverlayRef.current?.visible) },
    );
    syncRasterTileOverlay(map, rasterTileOverlayRef.current);
    reorderOverlayStack(map);
  }, []);

  const bindFootprintInteractivity = useCallback((map: maplibregl.Map) => {
    if (interactivityBoundRef.current) {
      return;
    }
    interactivityBoundRef.current = true;

    const interactiveVectorLayerIds = () =>
      safeGetStyleLayers(map)
        .map((layer) => layer.id)
        .filter(
          (id) =>
            id.startsWith(VECTOR_CIRCLE_PREFIX) ||
            id.startsWith(VECTOR_HIT_PREFIX) ||
            id.startsWith(VECTOR_FILL_PREFIX) ||
            (id.startsWith(VECTOR_LINE_PREFIX) &&
              !id.includes("landuse")), // prefer hit layer for roads; landuse uses fill
        );

    const openFeaturePopup = (
      overlayId: string,
      props: Record<string, unknown>,
      lngLat: [number, number],
    ) => {
      popupRef.current?.remove();
      const popup = new maplibregl.Popup({
        closeButton: true,
        closeOnClick: true,
        maxWidth: "280px",
        offset: 12,
      })
        .setLngLat(lngLat)
        .setHTML(buildVectorFeaturePopupHtml(overlayId, props))
        .addTo(map);
      popupRef.current = popup;
    };

    const overlayIdFromMapLayer = (mapLayerId: string): string => {
      for (const prefix of [
        VECTOR_CIRCLE_PREFIX,
        VECTOR_HIT_PREFIX,
        VECTOR_FILL_PREFIX,
        VECTOR_LINE_PREFIX,
        VECTOR_CASING_PREFIX,
      ]) {
        if (mapLayerId.startsWith(prefix)) {
          return mapLayerId.slice(prefix.length);
        }
      }
      return mapLayerId;
    };

    map.on("click", FILL_LAYER_ID, (event) => {
      if (!canUseMapStyle(map)) {
        return;
      }

      // Prefer vector features under the cursor when both overlap.
      const vectorHits = map.queryRenderedFeatures(event.point, {
        layers: interactiveVectorLayerIds().filter((id) => hasLayer(map, id)),
      });
      if (vectorHits.length > 0) {
        return;
      }

      const rawId = event.features?.[0]?.properties?.id;
      const id = typeof rawId === "number" ? rawId : Number(rawId);
      if (Number.isNaN(id)) {
        return;
      }

      onSelectRef.current(id);

      const layer = layersRef.current.find((item) => item.id === id);
      if (!layer) {
        return;
      }

      const centroid = layerCentroid(layer);
      if (!centroid) {
        return;
      }

      popupRef.current?.remove();
      const popup = new maplibregl.Popup({
        closeButton: true,
        closeOnClick: true,
        maxWidth: "280px",
        offset: 12,
      })
        .setLngLat(centroid)
        .setHTML(buildLayerPopupHtml(layer))
        .addTo(map);
      popupRef.current = popup;
    });

    map.on("mousemove", FILL_LAYER_ID, (event) => {
      if (!canUseMapStyle(map)) {
        return;
      }

      const vectorHits = map.queryRenderedFeatures(event.point, {
        layers: interactiveVectorLayerIds().filter((id) => hasLayer(map, id)),
      });
      if (vectorHits.length > 0) {
        map.getCanvas().style.cursor = "pointer";
        return;
      }

      const feature = event.features?.[0];
      const rawId = feature?.properties?.id;
      const id = typeof rawId === "number" ? rawId : Number(rawId);
      if (Number.isNaN(id)) {
        return;
      }

      hoverIdRef.current = id;
      applySelection(map, selectedIdRef.current, id);
      applyDisplaySettings(
        map,
        displayRef.current,
        selectedIdRef.current,
        id,
        { suppressFootprintFill: Boolean(rasterTileOverlayRef.current?.visible) },
      );

      const indicator =
        typeof feature?.properties?.indicator === "string"
          ? feature.properties.indicator
          : "";
      const pilotRegion =
        typeof feature?.properties?.pilotRegion === "string"
          ? feature.properties.pilotRegion
          : "";

      setHover({
        id,
        indicator,
        pilotRegion,
        x: event.point.x,
        y: event.point.y,
      });
      map.getCanvas().style.cursor = "pointer";
    });

    map.on("mouseleave", FILL_LAYER_ID, () => {
      if (!canUseMapStyle(map)) {
        setHover(null);
        return;
      }

      hoverIdRef.current = null;
      setHover(null);
      applySelection(map, selectedIdRef.current, null);
      applyDisplaySettings(
        map,
        displayRef.current,
        selectedIdRef.current,
        null,
        { suppressFootprintFill: Boolean(rasterTileOverlayRef.current?.visible) },
      );
      map.getCanvas().style.cursor = "";
    });

    map.on("click", (event) => {
      if (!canUseMapStyle(map)) {
        return;
      }

      const vectorLayers = interactiveVectorLayerIds().filter((id) =>
        hasLayer(map, id),
      );
      if (vectorLayers.length > 0) {
        const pointFeatures = map.queryRenderedFeatures(event.point, {
          layers: vectorLayers,
        });
        if (pointFeatures.length > 0) {
          const feature = pointFeatures[0];
          const props = (feature.properties ?? {}) as Record<string, unknown>;
          const overlayId = overlayIdFromMapLayer(feature.layer.id);
          const coords =
            feature.geometry.type === "Point"
              ? (feature.geometry.coordinates as [number, number])
              : ([event.lngLat.lng, event.lngLat.lat] as [number, number]);
          openFeaturePopup(overlayId, props, coords);
          return;
        }
      }

      const interactiveLayers = [FILL_LAYER_ID].filter((layerId) =>
        Boolean(hasLayer(map, layerId)),
      );
      if (interactiveLayers.length === 0) {
        return;
      }
      const features = map.queryRenderedFeatures(event.point, {
        layers: interactiveLayers,
      });
      if (features.length === 0) {
        onSelectRef.current(null);
        popupRef.current?.remove();
        popupRef.current = null;
      }
    });

    map.on("mousemove", (event) => {
      if (!canUseMapStyle(map)) {
        return;
      }

      const vectorLayers = interactiveVectorLayerIds().filter((id) =>
        hasLayer(map, id),
      );
      if (vectorLayers.length > 0) {
        const overVector = map.queryRenderedFeatures(event.point, {
          layers: vectorLayers,
        });
        if (overVector.length > 0) {
          map.getCanvas().style.cursor = "pointer";
        } else {
          const overFill =
            hasLayer(map, FILL_LAYER_ID) &&
            map.queryRenderedFeatures(event.point, { layers: [FILL_LAYER_ID] })
              .length > 0;
          if (!overFill) {
            map.getCanvas().style.cursor = "";
          }
        }
      }

      if (!displayRef.current.showCoordinates) {
        return;
      }
      setCursor({
        lng: event.lngLat.lng,
        lat: event.lngLat.lat,
        zoom: map.getZoom(),
      });
    });

    map.on("move", () => {
      if (!canUseMapStyle(map) || !displayRef.current.showCoordinates) {
        return;
      }
      setCursor((current) =>
        current ? { ...current, zoom: map.getZoom() } : current,
      );
    });

    map.on("mouseout", () => {
      setCursor(null);
    });
  }, []);

  const resetView = useCallback(() => {
    const map = mapRef.current;
    if (!isMapAlive(map)) {
      return;
    }
    map.fitBounds(fitBoundsCoords(PILOT_MAP_BOUNDS), {
      padding: 48,
      duration: 800,
    });
  }, []);

  const toggleFullscreen = useCallback(async () => {
    const shell = shellRef.current;
    if (!shell) {
      return;
    }

    if (!document.fullscreenElement) {
      await shell.requestFullscreen();
      setIsFullscreen(true);
    } else {
      await document.exitFullscreen();
      setIsFullscreen(false);
    }

    window.setTimeout(() => {
      mapRef.current?.resize();
    }, 150);
  }, []);

  useEffect(() => {
    const onFullscreenChange = () => {
      setIsFullscreen(Boolean(document.fullscreenElement));
      mapRef.current?.resize();
    };
    document.addEventListener("fullscreenchange", onFullscreenChange);
    return () => {
      document.removeEventListener("fullscreenchange", onFullscreenChange);
    };
  }, []);

  useEffect(() => {
    const container = containerRef.current;
    if (!container || mapRef.current) {
      return;
    }

    configureMapLibreWorker();

    const map = new maplibregl.Map({
      container,
      style: getBasemapStyle(displayRef.current.basemapId),
      center: [24.0, 41.35],
      zoom: 8,
      attributionControl: { compact: true },
    });

    map.addControl(new maplibregl.NavigationControl(), "top-right");

    const syncViewState = () => {
      if (!isMapAlive(map)) {
        return;
      }
      const center = map.getCenter();
      setViewState({ zoom: map.getZoom(), lat: center.lat });
    };

    map.on("move", syncViewState);
    map.on("zoom", syncViewState);

    map.on("error", (event) => {
      const message =
        event.error instanceof Error
          ? event.error.message
          : "Map failed to load";
      if (isIgnorableMapError(message)) {
        return;
      }
      setMapError(message);
    });

    const onStyleReady = () => {
      if (!isMapAlive(map) || !map.isStyleLoaded()) {
        map.once("idle", onStyleReady);
        return;
      }
      map.resize();
      syncFootprintsAndRaster(map);
      bindFootprintInteractivity(map);
      setMapError(null);
      setMapReady(true);
    };

    map.on("load", () => {
      map.fitBounds(fitBoundsCoords(PILOT_MAP_BOUNDS), {
        padding: 48,
        duration: 0,
      });
      syncViewState();
      onStyleReady();
    });

    mapRef.current = map;

    return () => {
      popupRef.current?.remove();
      popupRef.current = null;
      interactivityBoundRef.current = false;
      map.remove();
      mapRef.current = null;
      setMapReady(false);
    };
  }, [bindFootprintInteractivity, syncFootprintsAndRaster]);

  useEffect(() => {
    const map = mapRef.current;
    if (!isMapAlive(map) || !mapReady) {
      return;
    }

    if (basemapRef.current === display.basemapId) {
      return;
    }

    basemapRef.current = display.basemapId;
    interactivityBoundRef.current = false;
    setMapReady(false);
    setHover(null);
    hoverIdRef.current = null;
    popupRef.current?.remove();
    popupRef.current = null;

    map.setStyle(getBasemapStyle(display.basemapId));
    map.once("style.load", () => {
      const finishStyleSwap = () => {
        syncFootprintsAndRaster(map);
        bindFootprintInteractivity(map);
        setMapReady(true);
      };
      if (!isMapAlive(map) || !map.isStyleLoaded()) {
        map.once("idle", finishStyleSwap);
        return;
      }
      finishStyleSwap();
    });
  }, [bindFootprintInteractivity, display.basemapId, mapReady, syncFootprintsAndRaster]);

  useEffect(() => {
    const map = mapRef.current;
    if (!canUseMapStyle(map) || !mapReady) {
      return;
    }

    addLayerSource(map, layers);
    applySelection(map, selectedId, hoverIdRef.current);
    applyDisplaySettings(map, display, selectedId, hoverIdRef.current, {
      suppressFootprintFill: Boolean(rasterTileOverlay?.visible),
    });
  }, [display, layers, mapReady, rasterTileOverlay?.visible, selectedId]);

  useEffect(() => {
    const map = mapRef.current;
    if (!canUseMapStyle(map) || !mapReady) {
      return;
    }

    try {
      syncRasterTileOverlay(map, rasterTileOverlay);
      applyDisplaySettings(map, display, selectedId, hoverIdRef.current, {
        suppressFootprintFill: Boolean(rasterTileOverlay?.visible),
      });
      reorderOverlayStack(map);
    } catch {
      // Style may be reloading; ignore transient MapLibre errors.
    }
  }, [display, mapReady, rasterTileOverlay, selectedId]);

  useEffect(() => {
    const map = mapRef.current;
    if (!canUseMapStyle(map) || !mapReady) {
      return;
    }

    try {
      applyVectorOverlayData(map, vectorOverlays, vectorOverlayData);
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      if (!isIgnorableMapError(message)) {
        queueMicrotask(() => {
          setMapError(message);
        });
      }
    }
  }, [mapReady, vectorOverlays, vectorOverlayData]);

  useEffect(() => {
    const map = mapRef.current;
    if (!canUseMapStyle(map) || !mapReady) {
      return;
    }

    const sourceId = `${VECTOR_SOURCE_PREFIX}aq_observations`;
    const heatmapId = `${VECTOR_HEATMAP_PREFIX}aq_observations`;
    const circleId = `${VECTOR_CIRCLE_PREFIX}aq_observations`;
    const aqVisible = vectorOverlays.some(
      (overlay) => overlay.layerId === "aq_observations" && overlay.visible,
    );
    const showHeat = aqVisible && aqHeatmapEnabled;
    const aqOverlay = vectorOverlays.find(
      (overlay) => overlay.layerId === "aq_observations",
    );
    const aqMetric = aqOverlay?.aqMetric ?? "pm25";

    if (!map.getSource(sourceId)) {
      return;
    }

    try {
      syncAqHeatmapLayer(map, {
        heatmapId,
        circleId,
        sourceId,
        visible: showHeat,
        aqMetric,
      });

      if (hasLayer(map, circleId)) {
        const circlePaint = pointCirclePaint("aq_observations", {
          heatSymbology: showHeat,
          aqMetric,
        });
        applyPaintProperties(map, circleId, circlePaint);
      }

      if (hasLayer(map, heatmapId) && hasLayer(map, circleId)) {
        map.moveLayer(heatmapId, circleId);
      }
      reorderOverlayStack(map);
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      if (!isIgnorableMapError(message)) {
        queueMicrotask(() => {
          setMapError(message);
        });
      }
    }
  }, [aqHeatmapEnabled, mapReady, vectorOverlayData, vectorOverlays]);

  useEffect(() => {
    const map = mapRef.current;
    if (!isMapAlive(map) || !mapReady || selectedId === null) {
      return;
    }

    if (prevSelectedIdRef.current === selectedId) {
      return;
    }
    prevSelectedIdRef.current = selectedId;

    const layer = layers.find((item) => item.id === selectedId);
    const bbox = layer ? layerBbox(layer) : null;
    if (!bbox) {
      return;
    }

    map.fitBounds(fitBoundsCoords(bbox), { padding: 56, duration: 600 });
  }, [layers, selectedId, mapReady]);

  const handleDisplayChange = useCallback((patch: Partial<MapDisplaySettings>) => {
    if (patch.showCoordinates === false) {
      setCursor(null);
    }
    setDisplay((current) => ({ ...current, ...patch }));
  }, []);

  return (
    <div
      ref={shellRef}
      role="region"
      aria-label={t("map_view")}
      className="relative h-full min-h-[240px] w-full overflow-hidden rounded-lg border border-border bg-muted"
    >
      <div ref={containerRef} className="maplibre-layer-host absolute inset-0" />

      <MapControls
        display={display}
        onDisplayChange={handleDisplayChange}
        onResetView={resetView}
        isFullscreen={isFullscreen}
        onToggleFullscreen={() => void toggleFullscreen()}
        belowToolbar={
          selectedLayer ? (
            <CollapsibleMapInfoBox
              visible={display.showLayerInfo}
              onVisibleChange={(showLayerInfo) =>
                handleDisplayChange({ showLayerInfo })
              }
              collapsedLabel={t("show_layer_summary")}
              collapsedIcon={<Info className="size-3.5" />}
              className="w-full max-w-xs"
            >
              <div className="rounded-md border border-border/70 bg-background/95 px-3 py-2 text-xs shadow-md backdrop-blur">
                <p className="font-medium">
                  {indicatorMeta
                    ? ti(indicatorMeta.tLabel)
                    : humanizeIndicatorId(selectedLayer.indicator)}
                </p>
                <p className="mt-0.5 capitalize text-muted-foreground">
                  {selectedLayer.pilot_region} ·{" "}
                  {formatDate(selectedLayer.composite_end)}
                </p>
                {typeof selectedLayer.stats.mean === "number" ? (
                  <p className="mt-1.5">
                    <span className="text-muted-foreground">Mean: </span>
                    {formatIndicatorValue(
                      selectedLayer.indicator,
                      selectedLayer.stats.mean,
                    )}
                  </p>
                ) : null}
                {showRasterLegend ? (
                  <p className="mt-1 text-muted-foreground">
                    {t("color_ramp_desc")}
                  </p>
                ) : (
                  <p className="mt-1 text-amber-700 dark:text-amber-300">
                    {t("raster_overlay_hint")}
                  </p>
                )}
              </div>
            </CollapsibleMapInfoBox>
          ) : null
        }
      />

      {mapError ? (
        <div className="absolute right-3 top-14 z-10 max-w-sm rounded-md border border-destructive/40 bg-background/95 px-3 py-2 text-sm text-destructive shadow-sm">
          {mapError}
        </div>
      ) : null}

      {(() => {
        const emptyReference = Object.entries(vectorOverlayStatus.featureCounts)
          .filter(([layerId, count]) => {
            const kind = referenceOverlayKind(layerId);
            return kind != null && count === 0;
          })
          .map(([layerId]) => layerId);
        const showStatus =
          vectorOverlayStatus.loading ||
          vectorOverlayStatus.errors.length > 0 ||
          emptyReference.length > 0;
        if (!showStatus) {
          return null;
        }
        return (
          <div className="pointer-events-none absolute right-3 top-14 z-10 max-w-xs rounded-md border border-border/70 bg-background/95 px-3 py-2 text-xs shadow-sm backdrop-blur">
            {vectorOverlayStatus.loading ? (
              <p className="text-muted-foreground">{t("loading_overlays")}</p>
            ) : null}
            {vectorOverlayStatus.errors.length > 0 ? (
              <p className="text-destructive">
                {t("overlay_load_error", {
                  layers: vectorOverlayStatus.errors
                    .map((id) => id.replaceAll("_", " "))
                    .join(", "),
                })}
              </p>
            ) : null}
            {!vectorOverlayStatus.loading && emptyReference.length > 0 ? (
              <p className="text-amber-700 dark:text-amber-300">
                {t("overlay_empty_reference", {
                  layers: emptyReference
                    .map((id) => {
                      const kind = referenceOverlayKind(id);
                      if (kind === "roads") {
                        return t("overlay_roads");
                      }
                      if (kind === "landuse") {
                        return t("overlay_landuse");
                      }
                      if (kind === "boundaries") {
                        return t("overlay_boundaries");
                      }
                      return id.replaceAll("_", " ");
                    })
                    .join(", "),
                })}
              </p>
            ) : null}
          </div>
        );
      })()}

      {hover && display.showFootprints && display.showHoverInfo ? (
        <CollapsibleMapInfoBox
          visible
          onVisibleChange={(showHoverInfo) =>
            handleDisplayChange({ showHoverInfo })
          }
          collapsedLabel={t("show_footprint_tooltip")}
          collapsedIcon={<MapPin className="size-3.5" />}
          showRestoreButton={false}
          className="absolute z-10"
          style={{
            left: hover.x + 14,
            top: hover.y + 14,
          }}
        >
          <div className="rounded-md border border-border/70 bg-background/95 px-2.5 py-1.5 text-xs shadow-md backdrop-blur">
            <p className="font-medium capitalize">
              {hover.indicator}
              <span className="ml-1.5 font-normal text-muted-foreground">
                #{hover.id}
              </span>
            </p>
            <p className="capitalize text-muted-foreground">{hover.pilotRegion}</p>
          </div>
        </CollapsibleMapInfoBox>
      ) : null}

      <MapInfoHud
        legend={INDICATOR_COLORS}
        indicatorMeta={indicatorMeta}
        showRasterLegend={showRasterLegend}
        showRoadLegend={vectorOverlays.some(
          (overlay) =>
            overlay.visible && referenceOverlayKind(overlay.layerId) === "roads",
        )}
        display={display}
        viewZoom={viewState.zoom}
        viewLat={viewState.lat}
        cursorLng={cursor?.lng ?? null}
        cursorLat={cursor?.lat ?? null}
        cursorZoom={cursor?.zoom ?? null}
      />
    </div>
  );
}
