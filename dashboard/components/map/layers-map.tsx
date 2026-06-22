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

function syncWmsOverlays(map: maplibregl.Map, overlays: WmsOverlayState[]) {
  for (const overlay of overlays) {
    const sourceId = wmsSourceId(overlay.layerName);
    const rasterLayerId = wmsLayerId(overlay.layerName);

    if (!overlay.visible) {
      if (map.getLayer(rasterLayerId)) {
        map.removeLayer(rasterLayerId);
      }
      if (map.getSource(sourceId)) {
        map.removeSource(sourceId);
      }
      continue;
    }

    if (!map.getSource(sourceId)) {
      map.addSource(sourceId, {
        type: "raster",
        tiles: [buildWmsTileUrl(overlay.layerName)],
        tileSize: 256,
      });
      map.addLayer(
        {
          id: rasterLayerId,
          type: "raster",
          source: sourceId,
          paint: {
            "raster-opacity": overlay.opacity,
          },
        },
        FILL_LAYER_ID,
      );
    } else if (map.getLayer(rasterLayerId)) {
      map.setPaintProperty(rasterLayerId, "raster-opacity", overlay.opacity);
      map.setLayoutProperty(rasterLayerId, "visibility", "visible");
    }
  }
}

async function syncWfsOverlays(map: maplibregl.Map, overlays: WfsOverlayState[]) {
  for (const overlay of overlays) {
    const sourceId = `${WFS_SOURCE_PREFIX}${overlay.id}`;
    const circleLayerId = `${WFS_LAYER_PREFIX}${overlay.id}`;

    if (!overlay.visible) {
      if (map.getLayer(circleLayerId)) {
        map.removeLayer(circleLayerId);
      }
      if (map.getSource(sourceId)) {
        map.removeSource(sourceId);
      }
      continue;
    }

    if (!map.getSource(sourceId)) {
      const response = await fetch(buildWfsGeoJsonUrl(overlay.typename));
      if (!response.ok) {
        continue;
      }
      const data = await response.json();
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
    }
  }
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
      setMapError(message);
    });

    map.on("load", () => {
      map.resize();
      map.fitBounds(fitBoundsCoords(PILOT_MAP_BOUNDS), {
        padding: 48,
        duration: 0,
      });
      addLayerSource(map, layersRef.current);
      applySelection(map, selectedIdRef.current);
      setMapError(null);
      setMapReady(true);
    });

    map.on("click", FILL_LAYER_ID, (event) => {
      const rawId = event.features?.[0]?.properties?.id;
      const id = typeof rawId === "number" ? rawId : Number(rawId);
      if (!Number.isNaN(id)) {
        onSelectRef.current(id);
      }
    });

    map.on("mouseenter", FILL_LAYER_ID, () => {
      map.getCanvas().style.cursor = "pointer";
    });

    map.on("mouseleave", FILL_LAYER_ID, () => {
      map.getCanvas().style.cursor = "";
    });

    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
      setMapReady(false);
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !map.isStyleLoaded()) {
      return;
    }

    addLayerSource(map, layers);
    applySelection(map, selectedId);
  }, [layers, selectedId]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) {
      return;
    }
    syncWmsOverlays(map, wmsOverlays);
  }, [mapReady, wmsOverlays]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) {
      return;
    }
    void syncWfsOverlays(map, wfsOverlays);
  }, [mapReady, wfsOverlays]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || selectedId === null) {
      return;
    }

    const layer = layers.find((item) => item.id === selectedId);
    const bbox = layer?.stats.bbox;
    if (!bbox) {
      return;
    }

    const zoomToSelection = () => {
      map.fitBounds(fitBoundsCoords(bbox), { padding: 56, duration: 600 });
    };

    if (map.isStyleLoaded()) {
      zoomToSelection();
    } else {
      map.once("load", zoomToSelection);
    }
  }, [layers, selectedId]);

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
