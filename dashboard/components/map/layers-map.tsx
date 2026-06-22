"use client";

import { useEffect, useRef, useState } from "react";
import maplibregl from "maplibre-gl";

import {
  INDICATOR_COLORS,
  PILOT_MAP_BOUNDS,
  fitBoundsCoords,
  layersToFeatureCollection,
} from "@/lib/layer-geojson";
import type { RasterLayerItem } from "@/lib/layer-types";
import { buildWfsGeoJsonUrl, buildWmsTileUrl } from "@/lib/ogc-layers";

import "maplibre-gl/dist/maplibre-gl.css";

const SOURCE_ID = "environmental-layers";
const FILL_LAYER_ID = "environmental-layers-fill";
const LINE_LAYER_ID = "environmental-layers-line";
const SELECTED_LINE_LAYER_ID = "environmental-layers-selected";
const WFS_SOURCE_PREFIX = "ogc-wfs-";
const WFS_LAYER_PREFIX = "ogc-wfs-layer-";
const WMS_SOURCE_PREFIX = "ogc-wms-";

const MAP_STYLE = "https://basemaps.cartocdn.com/gl/positron-gl-style/style.json";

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

function isIgnorableMapError(message: string): boolean {
  return (
    message.includes("not, or is no longer, usable") ||
    message.includes("Failed to fetch") ||
    message.includes("could not be decoded") ||
    message.includes("AJAXError")
  );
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
  selectedId: number | null;
  onSelectLayer: (id: number | null) => void;
  wmsOverlays: WmsOverlayState[];
  wfsOverlays: WfsOverlayState[];
};

function addLayerSource(map: maplibregl.Map, layers: RasterLayerItem[]) {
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

function applySelection(map: maplibregl.Map, selectedId: number | null) {
  if (!map.getLayer(SELECTED_LINE_LAYER_ID)) {
    return;
  }

  map.setFilter(SELECTED_LINE_LAYER_ID, [
    "==",
    ["get", "id"],
    selectedId ?? -1,
  ]);

  map.setPaintProperty(FILL_LAYER_ID, "fill-opacity", [
    "case",
    ["==", ["get", "id"], selectedId ?? -1],
    0.35,
    0.18,
  ]);
}

function wmsSourceId(layerName: string) {
  return `${WMS_SOURCE_PREFIX}${layerName}`;
}

function wmsLayerId(layerName: string) {
  return `${WMS_SOURCE_PREFIX}layer-${layerName}`;
}

function removeWmsOverlay(map: maplibregl.Map, layerName: string) {
  const sourceId = wmsSourceId(layerName);
  const rasterLayerId = wmsLayerId(layerName);
  if (map.getLayer(rasterLayerId)) {
    map.removeLayer(rasterLayerId);
  }
  if (map.getSource(sourceId)) {
    map.removeSource(sourceId);
  }
}

function removeWfsOverlay(map: maplibregl.Map, overlayId: string) {
  const sourceId = `${WFS_SOURCE_PREFIX}${overlayId}`;
  const circleLayerId = `${WFS_LAYER_PREFIX}${overlayId}`;
  if (map.getLayer(circleLayerId)) {
    map.removeLayer(circleLayerId);
  }
  if (map.getSource(sourceId)) {
    map.removeSource(sourceId);
  }
}

function syncWmsOverlays(map: maplibregl.Map, overlays: WmsOverlayState[]) {
  const activeVisible = new Set(
    overlays.filter((overlay) => overlay.visible).map((overlay) => overlay.layerName),
  );

  const existing = (map.getStyle().layers ?? [])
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
      const beforeId = map.getLayer(FILL_LAYER_ID) ? FILL_LAYER_ID : undefined;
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
    } else if (map.getLayer(rasterLayerId)) {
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
  const activeVisible = new Set(
    overlays.filter((overlay) => overlay.visible).map((overlay) => overlay.id),
  );

  const existing = (map.getStyle().layers ?? [])
    .map((layer) => layer.id)
    .filter((id) => id.startsWith(WFS_LAYER_PREFIX))
    .map((id) => id.slice(WFS_LAYER_PREFIX.length));

  for (const overlayId of existing) {
    if (!activeVisible.has(overlayId)) {
      removeWfsOverlay(map, overlayId);
    }
  }

  for (const overlay of overlays) {
    if (signal.aborted || !isMapAlive(map)) {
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
      if (!response.ok || signal.aborted || !isMapAlive(map)) {
        continue;
      }
      const data = await response.json();
      if (signal.aborted || !isMapAlive(map)) {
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

function bindFootprintInteractivity(
  map: maplibregl.Map,
  onSelect: (id: number | null) => void,
) {
  if (!map.getLayer(FILL_LAYER_ID)) {
    return;
  }

  map.on("click", FILL_LAYER_ID, (event) => {
    const rawId = event.features?.[0]?.properties?.id;
    const id = typeof rawId === "number" ? rawId : Number(rawId);
    if (!Number.isNaN(id)) {
      onSelect(id);
    }
  });

  map.on("mouseenter", FILL_LAYER_ID, () => {
    map.getCanvas().style.cursor = "pointer";
  });

  map.on("mouseleave", FILL_LAYER_ID, () => {
    map.getCanvas().style.cursor = "";
  });
}

export function LayersMap({
  layers,
  selectedId,
  onSelectLayer,
  wmsOverlays,
  wfsOverlays,
}: LayersMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const layersRef = useRef(layers);
  const selectedIdRef = useRef(selectedId);
  const onSelectRef = useRef(onSelectLayer);
  const wfsAbortRef = useRef<AbortController | null>(null);
  const [mapError, setMapError] = useState<string | null>(null);
  const [mapReady, setMapReady] = useState(false);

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
    const container = containerRef.current;
    if (!container || mapRef.current) {
      return;
    }

    configureMapLibreWorker();

    const map = new maplibregl.Map({
      container,
      style: MAP_STYLE,
      center: [24.0, 41.35],
      zoom: 8,
    });

    map.addControl(new maplibregl.NavigationControl(), "top-right");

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

    map.on("load", () => {
      if (!isMapAlive(map)) {
        return;
      }
      map.resize();
      map.fitBounds(fitBoundsCoords(PILOT_MAP_BOUNDS), {
        padding: 48,
        duration: 0,
      });
      addLayerSource(map, layersRef.current);
      applySelection(map, selectedIdRef.current);
      bindFootprintInteractivity(map, (id) => onSelectRef.current(id));
      setMapError(null);
      setMapReady(true);
    });

    mapRef.current = map;

    return () => {
      wfsAbortRef.current?.abort();
      wfsAbortRef.current = null;
      map.remove();
      mapRef.current = null;
      setMapReady(false);
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!isMapAlive(map) || !map.isStyleLoaded()) {
      return;
    }

    addLayerSource(map, layers);
    applySelection(map, selectedId);
  }, [layers, selectedId, mapReady]);

  useEffect(() => {
    const map = mapRef.current;
    if (!isMapAlive(map) || !mapReady || !map.isStyleLoaded()) {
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
    if (!isMapAlive(map) || !mapReady || !map.isStyleLoaded()) {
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

  return (
    <div className="relative h-full min-h-[420px] w-full overflow-hidden rounded-lg border border-border bg-muted">
      <div ref={containerRef} className="maplibre-layer-host absolute inset-0" />
      {mapError ? (
        <div className="absolute inset-x-3 top-3 z-10 rounded-md border border-destructive/40 bg-background/95 px-3 py-2 text-sm text-destructive shadow-sm">
          {mapError}
        </div>
      ) : null}
      <div className="pointer-events-none absolute bottom-3 left-3 rounded-md bg-background/90 px-3 py-2 text-xs shadow-sm backdrop-blur">
        <p className="font-medium">Indicator legend</p>
        <ul className="mt-1 space-y-0.5">
          {Object.entries(INDICATOR_COLORS).map(([key, color]) => (
            <li key={key} className="flex items-center gap-2 capitalize">
              <span
                className="inline-block size-2.5 rounded-full"
                style={{ backgroundColor: color }}
              />
              {key}
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
