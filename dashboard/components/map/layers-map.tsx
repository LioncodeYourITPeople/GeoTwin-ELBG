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

import "maplibre-gl/dist/maplibre-gl.css";

const SOURCE_ID = "environmental-layers";
const FILL_LAYER_ID = "environmental-layers-fill";
const LINE_LAYER_ID = "environmental-layers-line";
const SELECTED_LINE_LAYER_ID = "environmental-layers-selected";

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

type LayersMapProps = {
  layers: RasterLayerItem[];
  selectedId: number | null;
  onSelectLayer: (id: number | null) => void;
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

export function LayersMap({ layers, selectedId, onSelectLayer }: LayersMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const layersRef = useRef(layers);
  const selectedIdRef = useRef(selectedId);
  const onSelectRef = useRef(onSelectLayer);
  const [mapError, setMapError] = useState<string | null>(null);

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
