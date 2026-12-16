"use client";

import { useEffect, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import maplibregl from "maplibre-gl";

import {
  buildFacilityImpactFeatureCollection,
  buildImpactFeatureCollection,
  PILOT_MAP_BOUNDS,
} from "@/lib/scenario-geo";
import type { ImpactSummary } from "@/lib/scenario-types";
import { getBasemapStyle } from "@/lib/map-config";
import { buildVectorGeoJsonUrl } from "@/lib/map-layers";
import { formatDelta } from "@/lib/scenario-utils";

import "maplibre-gl/dist/maplibre-gl.css";

type ScenarioResultsMapProps = {
  impacts: ImpactSummary[];
  scenarioName?: string;
};

const SOURCE_ID = "scenario-impacts";
const CIRCLE_LAYER_ID = "scenario-impacts-circles";
const FACILITY_SOURCE_ID = "scenario-facilities";
const FACILITY_LAYER_ID = "scenario-facilities-circles";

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

function availableHorizons(impacts: ImpactSummary[]): number[] {
  const horizons = [...new Set(impacts.map((impact) => impact.horizon_hours))];
  return horizons.sort((a, b) => a - b);
}

export function ScenarioResultsMap({
  impacts,
  scenarioName,
}: ScenarioResultsMapProps) {
  const t = useTranslations("scenarios");
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const facilityGeoJsonRef = useRef<GeoJSON.FeatureCollection | null>(null);
  const popupContextRef = useRef({ scenarioName, t });
  const horizons = availableHorizons(impacts);
  const [selectedHorizon, setSelectedHorizon] = useState<number | null>(null);
  const [showFacilities, setShowFacilities] = useState(true);
  const horizonHours = selectedHorizon ?? horizons[0] ?? 48;

  useEffect(() => {
    popupContextRef.current = { scenarioName, t };
  }, [scenarioName, t]);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) {
      return;
    }
    configureMapLibreWorker();
    const map = new maplibregl.Map({
      container: containerRef.current,
      style: getBasemapStyle("positron"),
      bounds: [
        [PILOT_MAP_BOUNDS[0], PILOT_MAP_BOUNDS[1]],
        [PILOT_MAP_BOUNDS[2], PILOT_MAP_BOUNDS[3]],
      ],
      fitBoundsOptions: { padding: 40 },
    });
    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
    mapRef.current = map;

    map.on("load", () => {
      map.addSource(SOURCE_ID, {
        type: "geojson",
        data: buildImpactFeatureCollection(impacts, horizonHours),
      });
      map.addLayer({
        id: CIRCLE_LAYER_ID,
        type: "circle",
        source: SOURCE_ID,
        paint: {
          "circle-radius": ["get", "marker_radius"],
          "circle-color": ["get", "marker_color"],
          "circle-opacity": 0.75,
          "circle-stroke-width": 1.5,
          "circle-stroke-color": "#ffffff",
        },
      });

      map.addSource(FACILITY_SOURCE_ID, {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      });
      map.addLayer({
        id: FACILITY_LAYER_ID,
        type: "circle",
        source: FACILITY_SOURCE_ID,
        paint: {
          "circle-radius": ["get", "marker_radius"],
          "circle-color": ["get", "marker_color"],
          "circle-opacity": 0.85,
          "circle-stroke-width": 1,
          "circle-stroke-color": "#1f2937",
        },
        layout: {
          visibility: "visible",
        },
      });

      const popup = new maplibregl.Popup({ closeButton: false, offset: 12 });

      const showImpactPopup = (
        event: maplibregl.MapLayerMouseEvent,
        kind: "pilot" | "facility",
      ) => {
        map.getCanvas().style.cursor = "pointer";
        const feature = event.features?.[0];
        if (!feature?.properties) {
          return;
        }
        const props = feature.properties;
        const { scenarioName: name, t: translate } = popupContextRef.current;
        const title =
          kind === "facility"
            ? `${props.entity_type ?? "Facility"} (${props.pilot_case})`
            : String(props.municipality ?? props.pilot_case);
        const attribution =
          kind === "facility"
            ? `<br/><em style="color:#64748b">${translate("map_facility_attributed")}</em>`
            : "";
        popup
          .setLngLat(event.lngLat)
          .setHTML(
            `<div style="font-size:12px;line-height:1.4">
              <strong>${title}</strong><br/>
              ${name ? `${name}<br/>` : ""}
              ${translate("horizon_label")} ${props.horizon_hours}h<br/>
              PM2.5: ${props.baseline_pm25 ?? "—"} → ${props.scenario_pm25 ?? "—"}<br/>
              PM10: ${props.baseline_pm10 ?? "—"} → ${props.scenario_pm10 ?? "—"}<br/>
              O₃: ${props.baseline_o3 ?? "—"} → ${props.scenario_o3 ?? "—"}<br/>
              ${translate("delta_pm25")}: ${formatDelta(Number(props.delta_pm25))}<br/>
              ${translate("delta_pm10")}: ${formatDelta(Number(props.delta_pm10 ?? 0))}<br/>
              ${translate("delta_o3")}: ${formatDelta(Number(props.delta_o3 ?? 0))}<br/>
              ${translate("trend")}: ${props.trend}
              ${attribution}
            </div>`,
          )
          .addTo(map);
      };

      map.on("mouseenter", CIRCLE_LAYER_ID, (event) => {
        showImpactPopup(event, "pilot");
      });
      map.on("mouseleave", CIRCLE_LAYER_ID, () => {
        map.getCanvas().style.cursor = "";
        popup.remove();
      });
      map.on("mouseenter", FACILITY_LAYER_ID, (event) => {
        showImpactPopup(event, "facility");
      });
      map.on("mouseleave", FACILITY_LAYER_ID, () => {
        map.getCanvas().style.cursor = "";
        popup.remove();
      });

      void (async () => {
        try {
          const response = await fetch(
            buildVectorGeoJsonUrl("poi_vulnerability"),
            { cache: "no-store" },
          );
          if (!response.ok) {
            return;
          }
          const data = (await response.json()) as GeoJSON.FeatureCollection;
          facilityGeoJsonRef.current = data;
          const source = map.getSource(FACILITY_SOURCE_ID) as
            | maplibregl.GeoJSONSource
            | undefined;
          source?.setData(
            buildFacilityImpactFeatureCollection(data, impacts, horizonHours),
          );
        } catch {
          // Facility overlay is optional; pilot markers still work.
        }
      })();
    });

    return () => {
      map.remove();
      mapRef.current = null;
    };
    // Map initializes once; impact data updates via the effect below.
    // eslint-disable-next-line react-hooks/exhaustive-deps -- mount-only map setup
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !map.isStyleLoaded()) {
      return;
    }
    const source = map.getSource(SOURCE_ID) as maplibregl.GeoJSONSource | undefined;
    source?.setData(buildImpactFeatureCollection(impacts, horizonHours));

    const facilitySource = map.getSource(FACILITY_SOURCE_ID) as
      | maplibregl.GeoJSONSource
      | undefined;
    if (facilityGeoJsonRef.current) {
      facilitySource?.setData(
        buildFacilityImpactFeatureCollection(
          facilityGeoJsonRef.current,
          impacts,
          horizonHours,
        ),
      );
    }
  }, [impacts, horizonHours]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !map.isStyleLoaded() || !map.getLayer(FACILITY_LAYER_ID)) {
      return;
    }
    map.setLayoutProperty(
      FACILITY_LAYER_ID,
      "visibility",
      showFacilities ? "visible" : "none",
    );
  }, [showFacilities]);

  if (impacts.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">{t("map_no_impacts")}</p>
    );
  }

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-xs font-medium text-muted-foreground">
          {t("horizon_label")}
        </span>
        {horizons.map((horizon) => (
          <button
            key={horizon}
            type="button"
            onClick={() => setSelectedHorizon(horizon)}
            className={`rounded-full border px-2.5 py-1 text-xs ${
              horizonHours === horizon
                ? "border-primary bg-primary/10 text-primary"
                : "border-border text-muted-foreground"
            }`}
          >
            {horizon}h
          </button>
        ))}
        <label className="ml-auto flex items-center gap-1.5 text-xs text-muted-foreground">
          <input
            type="checkbox"
            checked={showFacilities}
            onChange={(event) => setShowFacilities(event.target.checked)}
          />
          {t("map_show_facilities")}
        </label>
      </div>
      <div
        ref={containerRef}
        className="h-64 w-full overflow-hidden rounded-lg border border-border/70"
      />
      <p className="text-xs text-muted-foreground">{t("map_footnote")}</p>
    </div>
  );
}
