"use client";

import { useEffect, useMemo, useRef } from "react";
import maplibregl from "maplibre-gl";

import { getBasemapStyle } from "@/lib/map-config";
import {
  isPointInPilotBbox,
  pilotBboxAspectRatio,
  pilotBboxCenter,
  pilotBboxFitBounds,
  pilotBboxPolygon,
} from "@/lib/pilot-bounds";
import type { PilotRealm } from "@/lib/pilots";
import type { MunicipalPoi } from "@/lib/municipal-pois";

import "maplibre-gl/dist/maplibre-gl.css";

const PILOT_BBOX_SOURCE = "pilot-bbox";
const PILOT_BBOX_FILL = "pilot-bbox-fill";
const PILOT_BBOX_LINE = "pilot-bbox-line";

const FIT_PADDING: maplibregl.PaddingOptions = {
  top: 8,
  bottom: 8,
  left: 8,
  right: 44,
};

function fitPilotExtent(map: maplibregl.Map, pilot: PilotRealm) {
  const bounds = pilotBboxFitBounds(pilot);
  map.fitBounds(bounds, { padding: FIT_PADDING, duration: 0 });
  map.setMinZoom(map.getZoom());
}

type PoiPickerMapProps = {
  pilot: PilotRealm;
  latitude: number | null;
  longitude: number | null;
  onPick: (longitude: number, latitude: number) => void;
  existing: MunicipalPoi[];
  interactive?: boolean;
};

function addPilotBboxLayers(map: maplibregl.Map, pilot: PilotRealm) {
  const data: GeoJSON.FeatureCollection = {
    type: "FeatureCollection",
    features: [pilotBboxPolygon(pilot)],
  };
  if (map.getSource(PILOT_BBOX_SOURCE)) {
    (map.getSource(PILOT_BBOX_SOURCE) as maplibregl.GeoJSONSource).setData(data);
    return;
  }
  map.addSource(PILOT_BBOX_SOURCE, { type: "geojson", data });
  map.addLayer({
    id: PILOT_BBOX_FILL,
    type: "fill",
    source: PILOT_BBOX_SOURCE,
    paint: {
      "fill-color": "#2563eb",
      "fill-opacity": 0.08,
    },
  });
  map.addLayer({
    id: PILOT_BBOX_LINE,
    type: "line",
    source: PILOT_BBOX_SOURCE,
    paint: {
      "line-color": "#2563eb",
      "line-width": 2,
    },
  });
}

export function PoiPickerMap({
  pilot,
  latitude,
  longitude,
  onPick,
  existing,
  interactive = true,
}: PoiPickerMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const markerRef = useRef<maplibregl.Marker | null>(null);
  const pilotRef = useRef(pilot);
  const onPickRef = useRef(onPick);
  const positionRef = useRef<{ longitude: number; latitude: number } | null>(null);

  const aspectRatio = useMemo(() => pilotBboxAspectRatio(pilot), [pilot]);

  useEffect(() => {
    pilotRef.current = pilot;
    onPickRef.current = onPick;
  }, [pilot, onPick]);

  useEffect(() => {
    if (longitude != null && latitude != null) {
      positionRef.current = { longitude, latitude };
    }
  }, [longitude, latitude]);

  useEffect(() => {
    const container = containerRef.current;
    if (!container || mapRef.current) {
      return;
    }
    const bounds = pilotBboxFitBounds(pilot);
    const [centerLng, centerLat] = pilotBboxCenter(pilot);
    const map = new maplibregl.Map({
      container,
      style: getBasemapStyle("positron"),
      center: [centerLng, centerLat],
      zoom: 9,
      maxBounds: bounds,
    });
    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
    mapRef.current = map;

    const onMapReady = () => {
      addPilotBboxLayers(map, pilotRef.current);
      fitPilotExtent(map, pilotRef.current);
    };

    if (map.isStyleLoaded()) {
      onMapReady();
    } else {
      map.once("load", onMapReady);
    }

    if (interactive) {
      map.on("click", (event) => {
        const { lng, lat } = event.lngLat;
        if (!isPointInPilotBbox(pilotRef.current, lng, lat)) {
          return;
        }
        onPickRef.current(lng, lat);
      });
    }

    const resizeObserver = new ResizeObserver(() => {
      map.resize();
      if (map.isStyleLoaded()) {
        fitPilotExtent(map, pilotRef.current);
      }
    });
    resizeObserver.observe(container);

    return () => {
      resizeObserver.disconnect();
      markerRef.current?.remove();
      markerRef.current = null;
      map.remove();
      mapRef.current = null;
    };
  }, [pilot, interactive]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) {
      return;
    }
    const sourceId = "existing-pois";
    const layerId = "existing-pois-circles";
    const fc: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: existing
        .filter((poi) => poi.longitude != null && poi.latitude != null)
        .map((poi) => ({
          type: "Feature",
          geometry: {
            type: "Point",
            coordinates: [poi.longitude as number, poi.latitude as number],
          },
          properties: { name: poi.name },
        })),
    };

    const setup = () => {
      if (map.getSource(sourceId)) {
        (map.getSource(sourceId) as maplibregl.GeoJSONSource).setData(fc);
        return;
      }
      map.addSource(sourceId, { type: "geojson", data: fc });
      map.addLayer({
        id: layerId,
        type: "circle",
        source: sourceId,
        paint: {
          "circle-radius": 6,
          "circle-color": "#64748b",
          "circle-stroke-width": 1,
          "circle-stroke-color": "#f8fafc",
        },
      });
    };

    if (map.isStyleLoaded()) {
      setup();
    } else {
      map.once("load", setup);
    }
  }, [existing]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || longitude == null || latitude == null) {
      markerRef.current?.remove();
      markerRef.current = null;
      return;
    }

    const onDragEnd = () => {
      const marker = markerRef.current;
      if (!marker) {
        return;
      }
      const { lng, lat } = marker.getLngLat();
      if (!isPointInPilotBbox(pilotRef.current, lng, lat)) {
        const last = positionRef.current;
        if (last) {
          marker.setLngLat([last.longitude, last.latitude]);
        }
        return;
      }
      onPickRef.current(lng, lat);
    };

    if (!markerRef.current) {
      markerRef.current = new maplibregl.Marker({
        color: "#dc2626",
        draggable: interactive,
      });
      markerRef.current.on("dragend", onDragEnd);
    } else {
      markerRef.current.setDraggable(interactive);
    }
    markerRef.current.setLngLat([longitude, latitude]).addTo(map);
  }, [longitude, latitude, interactive]);

  return (
    <div
      ref={containerRef}
      className="w-full min-h-[28rem] max-h-[70vh] overflow-hidden rounded-md border border-border"
      style={{ aspectRatio }}
      role="presentation"
    />
  );
}