"use client";

import dynamic from "next/dynamic";
import { useCallback, useEffect, useMemo, useState } from "react";
import { ExternalLink, Layers, LoaderCircle, RefreshCw } from "lucide-react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { INDICATOR_COLORS } from "@/lib/layer-geojson";
import type { RasterLayerItem, RasterLayerListResponse } from "@/lib/layer-types";
import { cn } from "@/lib/utils";

const LayersMap = dynamic(
  () =>
    import("@/components/map/layers-map").then((module) => module.LayersMap),
  {
    ssr: false,
    loading: () => (
      <div className="flex h-full min-h-[420px] items-center justify-center rounded-lg border border-border bg-muted text-sm text-muted-foreground">
        Loading map…
      </div>
    ),
  },
);

type LayersMapPanelProps = {
  initialLayers: RasterLayerItem[];
};

const INDICATORS = ["all", "ndvi", "no2", "aerosol", "lst"] as const;
const REGIONS = ["all", "nestos", "sandanski"] as const;

function formatDate(value: string) {
  return new Date(value).toLocaleDateString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

function LayerListItem({
  layer,
  selected,
  onSelect,
}: {
  layer: RasterLayerItem;
  selected: boolean;
  onSelect: () => void;
}) {
  const color = INDICATOR_COLORS[layer.indicator] ?? "#2563eb";

  return (
    <button
      type="button"
      onClick={onSelect}
      className={cn(
        "w-full rounded-lg border px-3 py-2 text-left transition-colors",
        selected
          ? "border-primary bg-primary/5"
          : "border-border/70 hover:bg-muted/50",
      )}
    >
      <div className="flex items-center gap-2">
        <span
          className="inline-block size-2.5 shrink-0 rounded-full"
          style={{ backgroundColor: color }}
        />
        <span className="font-medium capitalize">{layer.indicator}</span>
        <span className="text-xs text-muted-foreground">#{layer.id}</span>
      </div>
      <p className="mt-1 text-sm text-muted-foreground capitalize">
        {layer.pilot_region} · composite {formatDate(layer.composite_end)}
      </p>
      {typeof layer.stats.mean === "number" ? (
        <p className="text-xs text-muted-foreground">
          mean {layer.stats.mean.toFixed(3)}
          {layer.stats.valid_pixel_pct != null
            ? ` · ${layer.stats.valid_pixel_pct}% valid`
            : null}
        </p>
      ) : null}
    </button>
  );
}

export function LayersMapPanel({ initialLayers }: LayersMapPanelProps) {
  const [layers, setLayers] = useState(initialLayers);
  const [selectedId, setSelectedId] = useState<number | null>(
    initialLayers[0]?.id ?? null,
  );
  const [indicatorFilter, setIndicatorFilter] =
    useState<(typeof INDICATORS)[number]>("all");
  const [regionFilter, setRegionFilter] =
    useState<(typeof REGIONS)[number]>("all");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const filteredLayers = useMemo(() => {
    return layers.filter((layer) => {
      if (indicatorFilter !== "all" && layer.indicator !== indicatorFilter) {
        return false;
      }
      if (regionFilter !== "all" && layer.pilot_region !== regionFilter) {
        return false;
      }
      return true;
    });
  }, [indicatorFilter, layers, regionFilter]);

  const selectedLayer =
    filteredLayers.find((layer) => layer.id === selectedId) ??
    layers.find((layer) => layer.id === selectedId) ??
    null;

  const refreshLayers = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (indicatorFilter !== "all") {
        params.set("indicator", indicatorFilter);
      }
      if (regionFilter !== "all") {
        params.set("pilot_region", regionFilter);
      }
      const query = params.toString();
      const response = await fetch(
        `/api/backend/api/layers${query ? `?${query}` : ""}`,
        { cache: "no-store" },
      );
      if (!response.ok) {
        throw new Error(`Failed to load layers (${response.status})`);
      }
      const payload = (await response.json()) as RasterLayerListResponse;
      setLayers(payload.items);
      setSelectedId((current) => {
        if (payload.items.length === 0) {
          return null;
        }
        if (current != null && payload.items.some((item) => item.id === current)) {
          return current;
        }
        return payload.items[0].id;
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load layers");
    } finally {
      setLoading(false);
    }
  }, [indicatorFilter, regionFilter]);

  useEffect(() => {
    void refreshLayers();
  }, [refreshLayers]);

  return (
    <div className="space-y-4">
      <div className="space-y-1">
        <h1 className="text-2xl font-semibold tracking-tight">
          Environmental layers
        </h1>
        <p className="text-muted-foreground">
          Sentinel-derived indicator composites from openEO — NDVI, NO₂, aerosol,
          and LST footprints across pilot regions.
        </p>
      </div>

      {error ? (
        <Alert variant="destructive">
          <AlertTitle>Could not load layers</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}

      <div className="grid gap-4 lg:grid-cols-[320px_minmax(0,1fr)] lg:items-start">
        <Card className="border-border/70">
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between gap-2">
              <div>
                <CardTitle className="flex items-center gap-2 text-base">
                  <Layers className="size-4" />
                  Layer catalog
                </CardTitle>
                <CardDescription>
                  {filteredLayers.length} layer
                  {filteredLayers.length === 1 ? "" : "s"} shown
                </CardDescription>
              </div>
              <Button
                variant="outline"
                size="sm"
                onClick={() => void refreshLayers()}
                disabled={loading}
              >
                {loading ? (
                  <LoaderCircle className="size-4 animate-spin" />
                ) : (
                  <RefreshCw className="size-4" />
                )}
                Refresh
              </Button>
            </div>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-2 gap-2">
              <label className="space-y-1 text-xs">
                <span className="text-muted-foreground">Indicator</span>
                <select
                  className="w-full rounded-md border border-input bg-background px-2 py-1.5 text-sm"
                  value={indicatorFilter}
                  onChange={(event) =>
                    setIndicatorFilter(
                      event.target.value as (typeof INDICATORS)[number],
                    )
                  }
                >
                  {INDICATORS.map((value) => (
                    <option key={value} value={value}>
                      {value}
                    </option>
                  ))}
                </select>
              </label>
              <label className="space-y-1 text-xs">
                <span className="text-muted-foreground">Region</span>
                <select
                  className="w-full rounded-md border border-input bg-background px-2 py-1.5 text-sm"
                  value={regionFilter}
                  onChange={(event) =>
                    setRegionFilter(
                      event.target.value as (typeof REGIONS)[number],
                    )
                  }
                >
                  {REGIONS.map((value) => (
                    <option key={value} value={value}>
                      {value}
                    </option>
                  ))}
                </select>
              </label>
            </div>

            {filteredLayers.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                No layers match the current filters. Run{" "}
                <code className="rounded bg-muted px-1 py-0.5 text-xs">
                  make pipelines.sentinel-openeo
                </code>{" "}
                to generate mock composites.
              </p>
            ) : (
              <div className="max-h-[52vh] space-y-2 overflow-y-auto pr-1">
                {filteredLayers.map((layer) => (
                  <LayerListItem
                    key={layer.id}
                    layer={layer}
                    selected={layer.id === selectedId}
                    onSelect={() => setSelectedId(layer.id)}
                  />
                ))}
              </div>
            )}

            {selectedLayer ? (
              <div className="rounded-lg border border-border/70 bg-muted/30 p-3 text-sm">
                <p className="font-medium capitalize">
                  {selectedLayer.indicator} · {selectedLayer.pilot_region}
                </p>
                <p className="mt-1 text-muted-foreground">
                  {formatDate(selectedLayer.composite_start)} –{" "}
                  {formatDate(selectedLayer.composite_end)}
                </p>
                <p className="mt-2 font-mono text-xs text-muted-foreground break-all">
                  {selectedLayer.storage_key}
                </p>
                {selectedLayer.public_url ? (
                  <a
                    href={selectedLayer.public_url}
                    target="_blank"
                    rel="noreferrer"
                    className="mt-2 inline-flex items-center gap-1 text-primary underline-offset-4 hover:underline"
                  >
                    Open COG in Garage
                    <ExternalLink className="size-3.5" />
                  </a>
                ) : null}
              </div>
            ) : null}
          </CardContent>
        </Card>

        <div className="h-[min(72vh,720px)]">
          <LayersMap
            layers={filteredLayers}
            selectedId={selectedId}
            onSelectLayer={setSelectedId}
          />
        </div>
      </div>
    </div>
  );
}
