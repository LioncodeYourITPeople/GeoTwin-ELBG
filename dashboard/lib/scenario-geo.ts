/** GeoJSON helpers for scenario impact map symbology. */

import type { Feature, FeatureCollection, Point } from "geojson";

import type { ImpactSummary } from "@/lib/scenario-types";

export type PilotCentroid = {
  pilot_case: string;
  municipality: string;
  lon: number;
  lat: number;
};

/** Pilot municipality centroids derived from sources/pilot_regions.py bboxes. */
export const PILOT_CENTROIDS: PilotCentroid[] = [
  {
    pilot_case: "nestos",
    municipality: "Nestos",
    lon: (24.55 + 24.85) / 2,
    lat: (41.05 + 41.25) / 2,
  },
  {
    pilot_case: "sandanski",
    municipality: "Sandanski",
    lon: (23.15 + 23.4) / 2,
    lat: (41.5 + 41.65) / 2,
  },
];

export const PILOT_MAP_BOUNDS: [number, number, number, number] = [
  23.0,
  41.0,
  25.0,
  41.7,
];

export function impactsForHorizon(
  impacts: ImpactSummary[],
  horizonHours: number,
): ImpactSummary[] {
  return impacts.filter((impact) => impact.horizon_hours === horizonHours);
}

export function deltaColor(deltaPm25: number): string {
  if (deltaPm25 <= -0.5) {
    return "#16a34a";
  }
  if (deltaPm25 >= 0.5) {
    return "#dc2626";
  }
  return "#6b7280";
}

export function markerRadius(deltaPm25: number): number {
  return Math.min(28, 10 + Math.abs(deltaPm25) * 3);
}

export function buildImpactFeatureCollection(
  impacts: ImpactSummary[],
  horizonHours: number,
): FeatureCollection<Point> {
  const byPilot = new Map(
    impactsForHorizon(impacts, horizonHours).map((impact) => [
      impact.pilot_case,
      impact,
    ]),
  );

  const features: Feature<Point>[] = PILOT_CENTROIDS.map((pilot) => {
    const impact = byPilot.get(pilot.pilot_case);
    const delta = impact?.delta_pm25 ?? 0;
    return {
      type: "Feature",
      geometry: {
        type: "Point",
        coordinates: [pilot.lon, pilot.lat],
      },
      properties: {
        pilot_case: pilot.pilot_case,
        municipality: pilot.municipality,
        horizon_hours: horizonHours,
        baseline_pm25: impact?.baseline_pm25 ?? null,
        scenario_pm25: impact?.scenario_pm25 ?? null,
        delta_pm25: impact?.delta_pm25 ?? null,
        delta_no2: impact?.delta_no2 ?? null,
        trend: impact?.trend ?? "unchanged",
        baseline_risk_level: impact?.baseline_risk_level ?? null,
        scenario_risk_level: impact?.scenario_risk_level ?? null,
        marker_color: deltaColor(delta),
        marker_radius: markerRadius(delta),
      },
    };
  });

  return { type: "FeatureCollection", features };
}
