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

export function facilityMarkerRadius(deltaPm25: number): number {
  return Math.min(14, 5 + Math.abs(deltaPm25) * 1.5);
}

/** Prefer model site coordinates; fall back to pilot municipality centroids. */
export function resolveImpactCoordinates(
  impact: ImpactSummary,
): { lon: number; lat: number; municipality: string } | null {
  const centroid = PILOT_CENTROIDS.find(
    (pilot) => pilot.pilot_case === impact.pilot_case,
  );
  const municipality = centroid?.municipality ?? impact.pilot_case;
  if (
    typeof impact.longitude === "number" &&
    typeof impact.latitude === "number" &&
    Number.isFinite(impact.longitude) &&
    Number.isFinite(impact.latitude)
  ) {
    return {
      lon: impact.longitude,
      lat: impact.latitude,
      municipality,
    };
  }
  if (!centroid) {
    return null;
  }
  return {
    lon: centroid.lon,
    lat: centroid.lat,
    municipality: centroid.municipality,
  };
}

function impactProperties(
  impact: ImpactSummary | undefined,
  horizonHours: number,
  pilotCase: string,
  municipality: string,
) {
  const delta = impact?.delta_pm25 ?? 0;
  return {
    pilot_case: pilotCase,
    municipality,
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
  };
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

  const features: Feature<Point>[] = [];
  const seen = new Set<string>();

  for (const impact of byPilot.values()) {
    const coords = resolveImpactCoordinates(impact);
    if (!coords) {
      continue;
    }
    seen.add(impact.pilot_case);
    features.push({
      type: "Feature",
      geometry: {
        type: "Point",
        coordinates: [coords.lon, coords.lat],
      },
      properties: impactProperties(
        impact,
        horizonHours,
        impact.pilot_case,
        coords.municipality,
      ),
    });
  }

  // Keep empty pilot markers for pilots without horizon impacts so the map still shows context.
  for (const pilot of PILOT_CENTROIDS) {
    if (seen.has(pilot.pilot_case)) {
      continue;
    }
    features.push({
      type: "Feature",
      geometry: {
        type: "Point",
        coordinates: [pilot.lon, pilot.lat],
      },
      properties: impactProperties(
        undefined,
        horizonHours,
        pilot.pilot_case,
        pilot.municipality,
      ),
    });
  }

  return { type: "FeatureCollection", features };
}

/**
 * Attribute pilot-level scenario deltas onto vulnerable-facility POIs
 * (neighbourhood-scale display until true downscaling exists).
 */
export function buildFacilityImpactFeatureCollection(
  facilities: FeatureCollection,
  impacts: ImpactSummary[],
  horizonHours: number,
): FeatureCollection<Point> {
  const byPilot = new Map(
    impactsForHorizon(impacts, horizonHours).map((impact) => [
      impact.pilot_case,
      impact,
    ]),
  );

  const features: Feature<Point>[] = [];
  for (const feature of facilities.features) {
    if (feature.geometry?.type !== "Point") {
      continue;
    }
    const props = feature.properties ?? {};
    const pilotCase =
      typeof props.pilot_region === "string"
        ? props.pilot_region
        : typeof props.pilot_case === "string"
          ? props.pilot_case
          : null;
    if (!pilotCase) {
      continue;
    }
    const impact = byPilot.get(pilotCase);
    if (!impact) {
      continue;
    }
    const delta = impact.delta_pm25;
    const entityType =
      typeof props.entity_type === "string" ? props.entity_type : "facility";
    const entityId =
      typeof props.entity_id === "string" ? props.entity_id : null;
    features.push({
      type: "Feature",
      geometry: feature.geometry,
      properties: {
        pilot_case: pilotCase,
        entity_type: entityType,
        entity_id: entityId,
        vulnerability_score: props.vulnerability_score ?? null,
        horizon_hours: horizonHours,
        baseline_pm25: impact.baseline_pm25,
        scenario_pm25: impact.scenario_pm25,
        delta_pm25: delta,
        delta_no2: impact.delta_no2,
        trend: impact.trend,
        marker_color: deltaColor(delta),
        marker_radius: facilityMarkerRadius(delta),
        attributed: true,
      },
    });
  }

  return { type: "FeatureCollection", features };
}
