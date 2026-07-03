"use client";

import { useEffect, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import maplibregl from "maplibre-gl";

import {
  buildImpactFeatureCollection,
  PILOT_MAP_BOUNDS,
} from "@/lib/scenario-geo";
import type { ImpactSummary } from "@/lib/scenario-types";
import { getBasemapStyle } from "@/lib/map-config";
import { formatDelta } from "@/lib/scenario-utils";

import "maplibre-gl/dist/maplibre-gl.css";

type ScenarioResultsMapProps = {
  impacts: ImpactSummary[];
  scenarioName?: string;
};

const SOURCE_ID = "scenario-impacts";
const CIRCLE_LAYER_ID = "scenario-impacts-circles";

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
  const popupContextRef = useRef({ scenarioName, t });
  const horizons = availableHorizons(impacts);
  const [selectedHorizon, setSelectedHorizon] = useState<number | null>(null);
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

      const popup = new maplibregl.Popup({ closeButton: false, offset: 12 });
      map.on("mouseenter", CIRCLE_LAYER_ID, (event) => {
        map.getCanvas().style.cursor = "pointer";
        const feature = event.features?.[0];
        if (!feature?.properties) {
          return;
        }
        const props = feature.properties;
        const { scenarioName: name, t: translate } = popupContextRef.current;
        popup
          .setLngLat(event.lngLat)
          .setHTML(
            `<div style="font-size:12px;line-height:1.4">
              <strong>${props.municipality}</strong><br/>
              ${name ? `${name}<br/>` : ""}
              ${translate("horizon_label")} ${props.horizon_hours}h<br/>
              PM2.5: ${props.baseline_pm25 ?? "—"} → ${props.scenario_pm25 ?? "—"}<br/>
              ${translate("delta_pm25")}: ${formatDelta(Number(props.delta_pm25))}<br/>
              ${translate("trend")}: ${props.trend}
            </div>`,
          )
          .addTo(map);
      });
      map.on("mouseleave", CIRCLE_LAYER_ID, () => {
        map.getCanvas().style.cursor = "";
        popup.remove();
      });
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
  }, [impacts, horizonHours]);

  if (impacts.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">{t('map_no_impacts')}</p>
    );
  }

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-xs font-medium text-muted-foreground">{t('horizon_label')}</span>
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
      </div>
      <div
        ref={containerRef}
        className="h-64 w-full overflow-hidden rounded-lg border border-border/70"
      />
      <p className="text-xs text-muted-foreground">
        {t('map_footnote')}
      </p>
    </div>
  );
}
