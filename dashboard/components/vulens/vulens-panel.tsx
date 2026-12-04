"use client";

import { useEffect, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import maplibregl from "maplibre-gl";

import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { resolveQueuedResult } from "@/lib/job-tracker";
import { PILOT_MAP_BOUNDS } from "@/lib/layer-geojson";
import { getBasemapStyle } from "@/lib/map-config";
import {
  vulensClusterColor,
  vulensClusterFillPaint,
  vulensClusterLinePaint,
} from "@/lib/map-layers";

import "maplibre-gl/dist/maplibre-gl.css";

type VulensCollection = GeoJSON.FeatureCollection & {
  geotwin?: {
    indicator_labels?: Record<string, string>;
    missing_sources?: string[];
    n_cells?: number;
  };
};

type ClusterSummary = {
  label: string;
  higher: string[];
  lower: string[];
};

const SOURCE_ID = "vulens-clusters";
const FILL_ID = "vulens-clusters-fill";
const LINE_ID = "vulens-clusters-line";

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

function clusterSummaries(collection: VulensCollection): ClusterSummary[] {
  const labels = collection.geotwin?.indicator_labels ?? {};
  const seen = new Map<string, ClusterSummary>();
  for (const feature of collection.features) {
    const props = (feature.properties ?? {}) as Record<string, unknown>;
    if (props.cluster_label == null) {
      continue;
    }
    const label = String(props.cluster_label);
    if (seen.has(label)) {
      continue;
    }
    const kpis = (props.kpis ?? {}) as {
      concentrated_vulnerabilities?: string[];
      relative_strengths?: string[];
    };
    const plain = (code: string) => labels[code] ?? code;
    seen.set(label, {
      label,
      higher: (kpis.concentrated_vulnerabilities ?? []).map(plain),
      lower: (kpis.relative_strengths ?? []).map(plain),
    });
  }
  return [...seen.values()].sort(
    (left, right) => Number(left.label) - Number(right.label),
  );
}

function extendBounds(
  bounds: maplibregl.LngLatBounds,
  coordinates: unknown,
): boolean {
  if (!Array.isArray(coordinates) || coordinates.length === 0) {
    return false;
  }
  if (typeof coordinates[0] === "number" && typeof coordinates[1] === "number") {
    bounds.extend([coordinates[0], coordinates[1]]);
    return true;
  }
  return coordinates.some((child) => extendBounds(bounds, child));
}

async function readError(response: Response): Promise<string> {
  const text = await response.text();
  try {
    const parsed = JSON.parse(text) as { detail?: unknown };
    if (typeof parsed.detail === "string" && parsed.detail.trim()) {
      return parsed.detail;
    }
  } catch {
    // The body is not JSON.
  }
  return text.trim() || `Request failed (${response.status})`;
}

export function VulensPanel() {
  const t = useTranslations("vulens");
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const [collection, setCollection] = useState<VulensCollection | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [mapReady, setMapReady] = useState(false);

  useEffect(() => {
    let cancelled = false;
    void fetch("/api/backend/api/ml/models/vulens/clusters", { cache: "no-store" })
      .then(async (response) => {
        if (response.status === 404) {
          return null;
        }
        if (!response.ok) {
          throw new Error(await readError(response));
        }
        return (await response.json()) as VulensCollection;
      })
      .then((payload) => {
        if (!cancelled) {
          setCollection(payload);
        }
      })
      .catch((exc: unknown) => {
        if (!cancelled) {
          setError(exc instanceof Error ? exc.message : String(exc));
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) {
      return;
    }
    configureMapLibreWorker();
    const map = new maplibregl.Map({
      container: containerRef.current,
      style: getBasemapStyle("positron"),
      bounds: [
        [PILOT_MAP_BOUNDS.west, PILOT_MAP_BOUNDS.south],
        [PILOT_MAP_BOUNDS.east, PILOT_MAP_BOUNDS.north],
      ],
      fitBoundsOptions: { padding: 32 },
    });
    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
    map.on("load", () => {
      map.addSource(SOURCE_ID, {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      });
      map.addLayer({
        id: FILL_ID,
        type: "fill",
        source: SOURCE_ID,
        paint: vulensClusterFillPaint() as maplibregl.FillLayerSpecification["paint"],
      });
      map.addLayer({
        id: LINE_ID,
        type: "line",
        source: SOURCE_ID,
        paint: vulensClusterLinePaint() as maplibregl.LineLayerSpecification["paint"],
      });
      setMapReady(true);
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
    if (!mapReady || !map || !collection) {
      return;
    }
    const source = map.getSource(SOURCE_ID) as maplibregl.GeoJSONSource | undefined;
    source?.setData(collection);
    const bounds = new maplibregl.LngLatBounds();
    const hasGeometry = collection.features.some((feature) =>
      extendBounds(
        bounds,
        feature.geometry && "coordinates" in feature.geometry
          ? feature.geometry.coordinates
          : null,
      ),
    );
    if (hasGeometry) {
      map.fitBounds(bounds, { padding: 32, duration: 0 });
    }
  }, [collection, mapReady]);

  async function clusterNeighbourhoods() {
    setRunning(true);
    setError(null);
    try {
      const response = await fetch("/api/backend/api/ml/models/vulens/cluster", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: "{}",
        cache: "no-store",
      });
      if (!response.ok) {
        throw new Error(await readError(response));
      }
      await resolveQueuedResult(await response.json());
      const saved = await fetch("/api/backend/api/ml/models/vulens/clusters", {
        cache: "no-store",
      });
      if (!saved.ok) {
        throw new Error(await readError(saved));
      }
      setCollection((await saved.json()) as VulensCollection);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setRunning(false);
    }
  }

  const summaries = collection ? clusterSummaries(collection) : [];
  const missing = collection?.geotwin?.missing_sources ?? [];
  const cellCount = collection?.geotwin?.n_cells ?? collection?.features.length ?? 0;

  return (
    <div className="mx-auto flex w-full max-w-5xl flex-1 flex-col gap-4 p-6">
      <Card>
        <CardHeader>
          <CardTitle>{t("title")}</CardTitle>
          <CardDescription>{t("description")}</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col items-start gap-4">
          <Button disabled={running} onClick={() => void clusterNeighbourhoods()}>
            {t("cluster")}
          </Button>
          {running ? (
            <p className="text-sm text-muted-foreground">{t("running")}</p>
          ) : null}
          {error ? <p className="text-sm text-destructive">{error}</p> : null}
          <p className="text-sm text-muted-foreground">{t("note")}</p>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("results")}</CardTitle>
          {summaries.length > 0 ? (
            <CardDescription>
              {t("cells", { count: cellCount, clusters: summaries.length })}
            </CardDescription>
          ) : (
            <CardDescription>{t("empty")}</CardDescription>
          )}
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          {missing.length > 0 ? (
            <p className="text-sm text-muted-foreground">
              {t("missing", { sources: missing.join(", ") })}
            </p>
          ) : null}
          <ul className="flex flex-col gap-3">
            {summaries.map((cluster) => (
              <li key={cluster.label} className="flex items-start gap-3 text-sm">
                <span
                  className="mt-1 inline-block size-3 shrink-0 rounded-sm"
                  style={{ backgroundColor: vulensClusterColor(cluster.label) }}
                />
                <span>
                  <span className="font-medium">
                    {t("cluster_label", { label: cluster.label })}
                  </span>
                  <span className="block text-muted-foreground">
                    {t("higher")}: {cluster.higher.join(", ") || "—"}
                  </span>
                  <span className="block text-muted-foreground">
                    {t("lower")}: {cluster.lower.join(", ") || "—"}
                  </span>
                </span>
              </li>
            ))}
          </ul>
          <div
            ref={containerRef}
            className="h-96 w-full overflow-hidden rounded-lg border border-border"
          />
        </CardContent>
      </Card>
    </div>
  );
}
