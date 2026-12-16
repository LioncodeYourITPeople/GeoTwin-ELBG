import type { PilotRealm } from "@/lib/pilots";

export type PilotBbox = {
  west: number;
  south: number;
  east: number;
  north: number;
};

export const PILOT_BBOX: Record<PilotRealm, PilotBbox> = {
  nestos: { west: 24.55, south: 41.05, east: 24.85, north: 41.25 },
  sandanski: { west: 23.15, south: 41.5, east: 23.4, north: 41.65 },
};

export function pilotBboxCenter(pilot: PilotRealm): [number, number] {
  const box = PILOT_BBOX[pilot];
  return [(box.west + box.east) / 2, (box.south + box.north) / 2];
}

export function pilotBboxFitBounds(pilot: PilotRealm): [[number, number], [number, number]] {
  const box = PILOT_BBOX[pilot];
  return [
    [box.west, box.south],
    [box.east, box.north],
  ];
}

/** Width / height for CSS `aspect-ratio` (approximate Web Mercator). */
export function pilotBboxAspectRatio(pilot: PilotRealm): number {
  const box = PILOT_BBOX[pilot];
  const lonSpan = box.east - box.west;
  const latSpan = box.north - box.south;
  const midLat = ((box.south + box.north) / 2) * (Math.PI / 180);
  const latSpanMercator = latSpan * Math.cos(midLat);
  if (latSpanMercator <= 0) {
    return 1;
  }
  return lonSpan / latSpanMercator;
}

export function isPointInPilotBbox(
  pilot: PilotRealm,
  longitude: number,
  latitude: number,
): boolean {
  const box = PILOT_BBOX[pilot];
  return (
    box.west <= longitude &&
    longitude <= box.east &&
    box.south <= latitude &&
    latitude <= box.north
  );
}

export function pilotBboxPolygon(pilot: PilotRealm): GeoJSON.Feature<GeoJSON.Polygon> {
  const { west, south, east, north } = PILOT_BBOX[pilot];
  return {
    type: "Feature",
    properties: { pilot },
    geometry: {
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
    },
  };
}