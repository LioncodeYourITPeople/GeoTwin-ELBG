"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Info, MapPin } from "lucide-react";
import maplibregl from "maplibre-gl";

import { MapControls, CollapsibleMapInfoBox, MapInfoHud } from "@/components/map/map-controls";
import {
  INDICATOR_COLORS,
  PILOT_MAP_BOUNDS,
  fitBoundsCoords,
  layersToFeatureCollection,
} from "@/lib/layer-geojson";
import type { IndicatorMeta } from "@/lib/layer-indicators";
import { formatIndicatorValue } from "@/lib/layer-indicators";
import type { RasterLayerItem } from "@/lib/layer-types";
import {
  DEFAULT_MAP_DISPLAY,
  getBasemapStyle,
  type MapDisplaySettings,
} from "@/lib/map-config";
import { buildWfsGeoJsonUrl, buildWmsTileUrl } from "@/lib/ogc-layers";

import "maplibre-gl/dist/maplibre-gl.css";

const SOURCE_ID = "environmental-layers";
const FILL_LAYER_ID = "environmental-layers-fill";
const LINE_LAYER_ID = "environmental-layers-line";
const SELECTED_LINE_LAYER_ID = "environmental-layers-selected";
const HOVER_LINE_LAYER_ID = "environmental-layers-hover";
const WFS_SOURCE_PREFIX = "ogc-wfs-";
const WFS_LAYER_PREFIX = "ogc-wfs-layer-";
const WMS_SOURCE_PREFIX = "ogc-wms-";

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

function safeGetLayer(
  map: maplibregl.Map,
  layerId: string,
): maplibregl.LayerSpecification | undefined {
  if (!canUseMapStyle(map)) {
    return undefined;
  }
  try {
    return map.getLayer(layerId);
  } catch {
    return undefined;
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
    message.includes("Style is not done loading")
  );
}

function formatDate(value: string) {
  return new Date(value).toLocaleDateString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

export type WmsOverlayState = {
  layerName: string;
  visible: boolean;
  opacity: number;
};

export type WfsOverlayState = {
  id: string;
  typename: string;
  visible: boolean;
};

type LayersMapProps = {
  layers: RasterLayerItem[];
  selectedLayer: RasterLayerItem | null;
  selectedId: number | null;
  onSelectLayer: (id: number | null) => void;
  wmsOverlays: WmsOverlayState[];
  wfsOverlays: WfsOverlayState[];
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
) {
  if (!canUseMapStyle(map)) {
    return;
  }

  const footprintVisibility = display.showFootprints ? "visible" : "none";

  for (const layerId of [FILL_LAYER_ID, LINE_LAYER_ID, HOVER_LINE_LAYER_ID, SELECTED_LINE_LAYER_ID]) {
    if (!safeGetLayer(map, layerId)) {
      continue;
    }
    map.setLayoutProperty(layerId, "visibility", footprintVisibility);
  }

  if (safeGetLayer(map, FILL_LAYER_ID)) {
    map.setLayoutProperty(
      FILL_LAYER_ID,
      "visibility",
      display.showFootprints && display.showFootprintFill ? "visible" : "none",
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

  if (safeGetLayer(map, LINE_LAYER_ID)) {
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

  if (safeGetLayer(map, SELECTED_LINE_LAYER_ID)) {
    map.setFilter(SELECTED_LINE_LAYER_ID, [
      "==",
      ["get", "id"],
      selectedId ?? -1,
    ]);
  }

  if (safeGetLayer(map, HOVER_LINE_LAYER_ID)) {
    map.setFilter(HOVER_LINE_LAYER_ID, [
      "all",
      ["==", ["get", "id"], hoverId ?? -1],
      ["!=", ["get", "id"], selectedId ?? -1],
    ]);
  }
}

function wmsSourceId(layerName: string) {
  return `${WMS_SOURCE_PREFIX}${layerName}`;
}

function wmsLayerId(layerName: string) {
  return `${WMS_SOURCE_PREFIX}layer-${layerName}`;
}

function removeWmsOverlay(map: maplibregl.Map, layerName: string) {
  if (!canUseMapStyle(map)) {
    return;
  }

  const sourceId = wmsSourceId(layerName);
  const rasterLayerId = wmsLayerId(layerName);
  if (safeGetLayer(map, rasterLayerId)) {
    map.removeLayer(rasterLayerId);
  }
  if (map.getSource(sourceId)) {
    map.removeSource(sourceId);
  }
}

function removeWfsOverlay(map: maplibregl.Map, overlayId: string) {
  if (!canUseMapStyle(map)) {
    return;
  }

  const sourceId = `${WFS_SOURCE_PREFIX}${overlayId}`;
  const circleLayerId = `${WFS_LAYER_PREFIX}${overlayId}`;
  if (safeGetLayer(map, circleLayerId)) {
    map.removeLayer(circleLayerId);
  }
  if (map.getSource(sourceId)) {
    map.removeSource(sourceId);
  }
}

function syncWmsOverlays(map: maplibregl.Map, overlays: WmsOverlayState[]) {
  if (!canUseMapStyle(map)) {
    return;
  }

  const activeVisible = new Set(
    overlays.filter((overlay) => overlay.visible).map((overlay) => overlay.layerName),
  );

  const existing = safeGetStyleLayers(map)
    .map((layer) => layer.id)
    .filter((id) => id.startsWith(`${WMS_SOURCE_PREFIX}layer-`))
    .map((id) => id.slice(`${WMS_SOURCE_PREFIX}layer-`.length));

  for (const layerName of existing) {
    if (!activeVisible.has(layerName)) {
      removeWmsOverlay(map, layerName);
    }
  }

  for (const overlay of overlays) {
    if (!overlay.visible) {
      removeWmsOverlay(map, overlay.layerName);
      continue;
    }

    const sourceId = wmsSourceId(overlay.layerName);
    const rasterLayerId = wmsLayerId(overlay.layerName);

    if (!map.getSource(sourceId)) {
      map.addSource(sourceId, {
        type: "raster",
        tiles: [buildWmsTileUrl(overlay.layerName)],
        tileSize: 256,
      });
      const beforeId = safeGetLayer(map, FILL_LAYER_ID) ? FILL_LAYER_ID : undefined;
      map.addLayer(
        {
          id: rasterLayerId,
          type: "raster",
          source: sourceId,
          paint: {
            "raster-opacity": overlay.opacity,
          },
        },
        beforeId,
      );
    } else if (safeGetLayer(map, rasterLayerId)) {
      map.setPaintProperty(rasterLayerId, "raster-opacity", overlay.opacity);
      map.setLayoutProperty(rasterLayerId, "visibility", "visible");
    }
  }
}

async function syncWfsOverlays(
  map: maplibregl.Map,
  overlays: WfsOverlayState[],
  signal: AbortSignal,
) {
  if (!canUseMapStyle(map)) {
    return;
  }

  const activeVisible = new Set(
    overlays.filter((overlay) => overlay.visible).map((overlay) => overlay.id),
  );

  const existing = safeGetStyleLayers(map)
    .map((layer) => layer.id)
    .filter((id) => id.startsWith(WFS_LAYER_PREFIX))
    .map((id) => id.slice(WFS_LAYER_PREFIX.length));

  for (const overlayId of existing) {
    if (!activeVisible.has(overlayId)) {
      removeWfsOverlay(map, overlayId);
    }
  }

  for (const overlay of overlays) {
    if (signal.aborted || !canUseMapStyle(map)) {
      return;
    }

    if (!overlay.visible) {
      removeWfsOverlay(map, overlay.id);
      continue;
    }

    const sourceId = `${WFS_SOURCE_PREFIX}${overlay.id}`;
    const circleLayerId = `${WFS_LAYER_PREFIX}${overlay.id}`;

    if (map.getSource(sourceId)) {
      continue;
    }

    try {
      const response = await fetch(buildWfsGeoJsonUrl(overlay.typename), {
        signal,
      });
      if (!response.ok || signal.aborted || !canUseMapStyle(map)) {
        continue;
      }
      const data = await response.json();
      if (signal.aborted || !canUseMapStyle(map)) {
        return;
      }
      map.addSource(sourceId, {
        type: "geojson",
        data,
      });
      map.addLayer({
        id: circleLayerId,
        type: "circle",
        source: sourceId,
        paint: {
          "circle-radius": 6,
          "circle-color": overlay.id.includes("vulnerability") ? "#e03131" : "#1971c2",
          "circle-stroke-color": "#ffffff",
          "circle-stroke-width": 1,
        },
      });
    } catch (error) {
      if (signal.aborted || (error instanceof DOMException && error.name === "AbortError")) {
        return;
      }
    }
  }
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
  const bbox = layer.stats.bbox;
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
  wmsOverlays,
  wfsOverlays,
  indicatorMeta = null,
  showRasterLegend = false,
  initialDisplay,
}: LayersMapProps) {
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
  const wfsAbortRef = useRef<AbortController | null>(null);
  const interactivityBoundRef = useRef(false);
  const basemapRef = useRef(
    initialDisplay?.basemapId ?? DEFAULT_MAP_DISPLAY.basemapId,
  );

  const [mapError, setMapError] = useState<string | null>(null);
  const [mapReady, setMapReady] = useState(false);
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

  const syncMapContent = useCallback(
    async (map: maplibregl.Map, signal?: AbortSignal) => {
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
      );
      syncWmsOverlays(map, wmsOverlays);

      if (signal) {
        await syncWfsOverlays(map, wfsOverlays, signal);
      } else {
        const controller = new AbortController();
        wfsAbortRef.current?.abort();
        wfsAbortRef.current = controller;
        await syncWfsOverlays(map, wfsOverlays, controller.signal);
      }
    },
    [wfsOverlays, wmsOverlays],
  );

  const bindFootprintInteractivity = useCallback((map: maplibregl.Map) => {
    if (!safeGetLayer(map, FILL_LAYER_ID)) {
      return;
    }

    if (interactivityBoundRef.current) {
      return;
    }
    interactivityBoundRef.current = true;

    map.on("click", FILL_LAYER_ID, (event) => {
      if (!canUseMapStyle(map)) {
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
      );
      map.getCanvas().style.cursor = "";
    });

    map.on("click", (event) => {
      if (!canUseMapStyle(map)) {
        return;
      }

      const interactiveLayers = [FILL_LAYER_ID].filter((layerId) =>
        Boolean(safeGetLayer(map, layerId)),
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
      if (!canUseMapStyle(map) || !displayRef.current.showCoordinates) {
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
      if (!canUseMapStyle(map)) {
        return;
      }
      map.resize();
      if (basemapRef.current === displayRef.current.basemapId) {
        void syncMapContent(map).then(() => {
          bindFootprintInteractivity(map);
          setMapError(null);
          setMapReady(true);
        });
      }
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
      wfsAbortRef.current?.abort();
      wfsAbortRef.current = null;
      popupRef.current?.remove();
      popupRef.current = null;
      interactivityBoundRef.current = false;
      map.remove();
      mapRef.current = null;
      setMapReady(false);
    };
  }, [bindFootprintInteractivity, syncMapContent]);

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
      if (!canUseMapStyle(map)) {
        return;
      }
      void syncMapContent(map).then(() => {
        bindFootprintInteractivity(map);
        setMapReady(true);
      });
    });
  }, [bindFootprintInteractivity, display.basemapId, mapReady, syncMapContent]);

  useEffect(() => {
    const map = mapRef.current;
    if (!canUseMapStyle(map) || !mapReady) {
      return;
    }

    addLayerSource(map, layers);
    applySelection(map, selectedId, hoverIdRef.current);
    applyDisplaySettings(map, display, selectedId, hoverIdRef.current);
  }, [display, layers, mapReady, selectedId]);

  useEffect(() => {
    const map = mapRef.current;
    if (!canUseMapStyle(map) || !mapReady) {
      return;
    }

    try {
      syncWmsOverlays(map, wmsOverlays);
    } catch {
      // Style may be reloading; ignore transient MapLibre errors.
    }
  }, [mapReady, wmsOverlays]);

  useEffect(() => {
    const map = mapRef.current;
    if (!canUseMapStyle(map) || !mapReady) {
      return;
    }

    wfsAbortRef.current?.abort();
    const controller = new AbortController();
    wfsAbortRef.current = controller;

    void syncWfsOverlays(map, wfsOverlays, controller.signal);

    return () => {
      controller.abort();
    };
  }, [mapReady, wfsOverlays]);

  useEffect(() => {
    const map = mapRef.current;
    if (!isMapAlive(map) || selectedId === null) {
      return;
    }

    const layer = layers.find((item) => item.id === selectedId);
    const bbox = layer?.stats.bbox;
    if (!bbox) {
      return;
    }

    const zoomToSelection = () => {
      if (!isMapAlive(map)) {
        return;
      }
      map.fitBounds(fitBoundsCoords(bbox), { padding: 56, duration: 600 });
    };

    if (map.isStyleLoaded()) {
      zoomToSelection();
    } else {
      map.once("load", zoomToSelection);
    }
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
      className="relative h-full min-h-[420px] w-full overflow-hidden rounded-lg border border-border bg-muted"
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
              collapsedLabel="Show layer summary"
              collapsedIcon={<Info className="size-3.5" />}
              className="w-full max-w-xs"
            >
              <div className="rounded-md border border-border/70 bg-background/95 px-3 py-2 text-xs shadow-md backdrop-blur">
                <p className="font-medium">
                  {indicatorMeta?.label ?? selectedLayer.indicator}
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
                    Color ramp shows spatial variation within the outline.
                  </p>
                ) : (
                  <p className="mt-1 text-amber-700 dark:text-amber-300">
                    Enable the raster overlay to see values on the map.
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

      {hover && display.showFootprints && display.showHoverInfo ? (
        <CollapsibleMapInfoBox
          visible
          onVisibleChange={(showHoverInfo) =>
            handleDisplayChange({ showHoverInfo })
          }
          collapsedLabel="Show footprint hover tooltip"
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
