"use client";

import dynamic from "next/dynamic";
import { useCallback, useMemo, useState } from "react";
import { ExternalLink, Layers, LoaderCircle, RefreshCw } from "lucide-react";
import { useTranslations } from "next-intl";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { PageHeader } from "@/components/page-header";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { INDICATOR_COLORS } from "@/lib/layer-geojson";
import {
  formatIndicatorValue,
  getIndicatorMeta,
} from "@/lib/layer-indicators";
import type { RasterLayerItem, RasterLayerListResponse } from "@/lib/layer-types";
import {
  OGC_GROUP_LABELS,
  referenceWmsLayersForRegion,
  sentinelWmsLayerName,
} from "@/lib/ogc-layers";
import type { OgcLayerItem } from "@/lib/ogc-layer-types";
import { cn } from "@/lib/utils";
import { LINK_HIGHLIGHT, SELECTED_LIST_ITEM } from "@/lib/theme-highlights";

import type { WfsOverlayState, WmsOverlayState } from "@/components/map/layers-map";

function MapLoadingFallback() {
  const t = useTranslations("map");
  return (
    <div className="flex h-full min-h-[420px] items-center justify-center rounded-lg border border-border bg-muted text-sm text-muted-foreground">
      {t('loading_map')}
    </div>
  );
}

const LayersMap = dynamic(
  () =>
    import("@/components/map/layers-map").then((module) => module.LayersMap),
  {
    ssr: false,
    loading: MapLoadingFallback,
  },
);

type LayersMapPanelProps = {
  initialLayers: RasterLayerItem[];
  initialOgcLayers?: OgcLayerItem[];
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

function layerGroupKey(layer: RasterLayerItem): string {
  return `${layer.indicator}:${layer.pilot_region}`;
}

function LayerGroup({
  groupKey,
  items,
  selectedId,
  onSelect,
}: {
  groupKey: string;
  items: RasterLayerItem[];
  selectedId: number | null;
  onSelect: (id: number) => void;
}) {
  const t = useTranslations("map");
  const ti = useTranslations("indicators");
  const [indicator, region] = groupKey.split(":");
  const meta = getIndicatorMeta(indicator);
  const color = INDICATOR_COLORS[indicator] ?? "#2563eb";
  const sorted = [...items].sort(
    (a, b) =>
      new Date(b.composite_end).getTime() - new Date(a.composite_end).getTime(),
  );
  const latest = sorted[0];

  return (
    <div className="rounded-lg border border-border/70 p-3">
      <div className="flex items-start gap-2">
        <span
          className="mt-1 inline-block size-2.5 shrink-0 rounded-full"
          style={{ backgroundColor: color }}
        />
        <div className="min-w-0 flex-1">
          <p className="font-medium">{ti(meta?.tLabel ?? indicator)}</p>
          <p className="text-sm capitalize text-muted-foreground">{region}</p>
          {meta ? (
            <p className="mt-1 text-xs text-muted-foreground">{meta.source}</p>
          ) : null}
        </div>
      </div>

      {sorted.length > 1 ? (
        <div className="mt-3 space-y-1">
          <p className="text-xs font-medium text-muted-foreground">
            {t('composite_periods')}
          </p>
          <div className="flex flex-wrap gap-1.5">
            {sorted.map((layer) => {
              const selected = layer.id === selectedId;
              return (
                <button
                  key={layer.id}
                  type="button"
                  onClick={() => onSelect(layer.id)}
                  className={cn(
                    "rounded-md border px-2 py-1 text-xs transition-colors",
                    selected
                      ? "border-primary bg-primary/10 font-medium"
                      : "border-border/70 hover:bg-muted/50",
                  )}
                >
                  {formatDate(layer.composite_end)}
                </button>
              );
            })}
          </div>
        </div>
      ) : latest ? (
        <button
          type="button"
          onClick={() => onSelect(latest.id)}
          className={cn(
            "mt-3 w-full rounded-md border px-2.5 py-2 text-left text-sm transition-colors",
            latest.id === selectedId
              ? SELECTED_LIST_ITEM
              : "border-border/70 hover:bg-muted/50",
          )}
        >
          <span className="text-muted-foreground">{t('composite_ending')} </span>
          {formatDate(latest.composite_end)}
        </button>
      ) : null}
    </div>
  );
}

function LayerDetailCard({ layer }: { layer: RasterLayerItem }) {
  const t = useTranslations("map");
  const ti = useTranslations("indicators");
  const meta = getIndicatorMeta(layer.indicator);
  const color = INDICATOR_COLORS[layer.indicator] ?? "#2563eb";

  return (
    <div className="space-y-3 rounded-lg border border-border/70 bg-muted/30 p-3 text-sm">
      <div className="flex items-center gap-2">
        <span
          className="inline-block size-3 rounded-full"
          style={{ backgroundColor: color }}
        />
        <p className="font-medium">{ti(meta?.tLabel ?? layer.indicator)}</p>
      </div>

      <p className="text-muted-foreground capitalize">{layer.pilot_region}</p>

      <p className="text-xs text-muted-foreground">
        {formatDate(layer.composite_start)} – {formatDate(layer.composite_end)}
      </p>

      {meta ? (
        <>
          <p className="text-xs leading-relaxed text-muted-foreground">
            {meta.description}
          </p>
          <p className="rounded-md bg-background/80 px-2.5 py-2 text-xs leading-relaxed">
            {meta.interpretation}
          </p>
        </>
      ) : null}

      <dl className="grid grid-cols-2 gap-x-3 gap-y-2 text-xs">
        {typeof layer.stats.mean === "number" ? (
          <div>
            <dt className="text-muted-foreground">Regional mean</dt>
            <dd className="font-medium">
              {formatIndicatorValue(layer.indicator, layer.stats.mean)}
            </dd>
          </div>
        ) : null}
        {typeof layer.stats.min === "number" ? (
          <div>
            <dt className="text-muted-foreground">Minimum</dt>
            <dd>{formatIndicatorValue(layer.indicator, layer.stats.min)}</dd>
          </div>
        ) : null}
        {typeof layer.stats.max === "number" ? (
          <div>
            <dt className="text-muted-foreground">Maximum</dt>
            <dd>{formatIndicatorValue(layer.indicator, layer.stats.max)}</dd>
          </div>
        ) : null}
        {layer.stats.valid_pixel_pct != null ? (
          <div>
            <dt className="text-muted-foreground">Valid coverage</dt>
            <dd>{layer.stats.valid_pixel_pct}%</dd>
          </div>
        ) : null}
      </dl>

      <p className="font-mono text-[0.65rem] text-muted-foreground break-all">
        {layer.storage_key}
      </p>

      {layer.public_url ? (
        <a
          href={layer.public_url}
          target="_blank"
          rel="noreferrer"
          className={cn("inline-flex items-center gap-1 text-xs", LINK_HIGHLIGHT)}
        >
          Open raw GeoTIFF (COG)
          <ExternalLink className="size-3.5" />
        </a>
      ) : null}
    </div>
  );
}

export function LayersMapPanel({
  initialLayers,
  initialOgcLayers = [],
}: LayersMapPanelProps) {
  const [layers, setLayers] = useState(initialLayers);
  const [ogcLayers] = useState(initialOgcLayers);
  const [showReferenceOverlays, setShowReferenceOverlays] = useState(true);
  const [showRasterOverlay, setShowRasterOverlay] = useState(true);
  const [showVulnerabilityWfs, setShowVulnerabilityWfs] = useState(false);
  const [showAqWfs, setShowAqWfs] = useState(false);
  const [rasterOpacity, setRasterOpacity] = useState(0.8);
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

  const layerGroups = useMemo(() => {
    const groups = new Map<string, RasterLayerItem[]>();
    for (const layer of filteredLayers) {
      const key = layerGroupKey(layer);
      groups.set(key, [...(groups.get(key) ?? []), layer]);
    }
    return [...groups.entries()].sort(([a], [b]) => a.localeCompare(b));
  }, [filteredLayers]);

  const effectiveSelectedId = useMemo(() => {
    if (
      selectedId != null &&
      filteredLayers.some((layer) => layer.id === selectedId)
    ) {
      return selectedId;
    }
    return filteredLayers[0]?.id ?? null;
  }, [filteredLayers, selectedId]);

  const selectedLayer =
    layers.find((layer) => layer.id === effectiveSelectedId) ?? null;

  const footprintLayers = useMemo(
    () => (selectedLayer ? [selectedLayer] : []),
    [selectedLayer],
  );

  const selectedIndicatorMeta = selectedLayer
    ? getIndicatorMeta(selectedLayer.indicator)
    : null;

  const wmsOverlays = useMemo((): WmsOverlayState[] => {
    const overlays: WmsOverlayState[] = [];

    if (showReferenceOverlays && selectedLayer) {
      for (const layerName of referenceWmsLayersForRegion(
        selectedLayer.pilot_region,
      )) {
        overlays.push({
          layerName,
          visible: true,
          opacity: 0.55,
        });
      }
    }

    if (showRasterOverlay && selectedLayer) {
      const sentinelLayer = sentinelWmsLayerName(
        selectedLayer.indicator,
        selectedLayer.pilot_region,
      );
      if (sentinelLayer) {
        overlays.push({
          layerName: sentinelLayer,
          visible: true,
          opacity: rasterOpacity,
        });
      }
    }

    return overlays;
  }, [rasterOpacity, selectedLayer, showRasterOverlay, showReferenceOverlays]);

  const wfsOverlays = useMemo((): WfsOverlayState[] => {
    const overlays: WfsOverlayState[] = [];
    if (showVulnerabilityWfs) {
      overlays.push({
        id: "poi_vulnerability",
        typename: "geotwin:poi_vulnerability",
        visible: true,
      });
    }
    if (showAqWfs) {
      overlays.push({
        id: "aq_observations",
        typename: "geotwin:aq_observations",
        visible: true,
      });
    }
    return overlays;
  }, [showAqWfs, showVulnerabilityWfs]);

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
        const detail = await response.text();
        throw new Error(
          detail.slice(0, 200) || `Failed to load layers (${response.status})`,
        );
      }
      const contentType = response.headers.get("content-type") ?? "";
      if (!contentType.includes("application/json")) {
        const detail = await response.text();
        throw new Error(
          detail.slice(0, 200) || "Layer catalog returned a non-JSON response",
        );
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

  return (
    <div className="space-y-6">
      <PageHeader
        icon={Layers}
        title="Environmental layers"
        description="Pick an indicator and composite period from the catalog. The map shows the actual Sentinel raster for the selected layer, with regional reference context underneath. Summary statistics describe the whole pilot area — use the color scale on the map to see spatial variation."
      />

      {error ? (
        <Alert variant="destructive">
          <AlertTitle>Could not load layers</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}

      {!showRasterOverlay && selectedLayer ? (
        <Alert>
          <AlertTitle>Raster overlay is off</AlertTitle>
          <AlertDescription>
            Turn on &quot;Show indicator raster&quot; below to see the spatial
            pattern instead of only the data extent outline.
          </AlertDescription>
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
                  {layerGroups.length} indicator
                  {layerGroups.length === 1 ? "" : "s"} · {filteredLayers.length}{" "}
                  composite{filteredLayers.length === 1 ? "" : "s"}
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
                      {value === "all"
                        ? "All indicators"
                        : (getIndicatorMeta(value)?.shortLabel ?? value)}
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
                      {value === "all" ? "All regions" : value}
                    </option>
                  ))}
                </select>
              </label>
            </div>

            <div className="space-y-2 rounded-lg border border-border/70 p-3">
              <p className="text-sm font-medium">Map overlays</p>
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={showRasterOverlay}
                  onChange={(event) => setShowRasterOverlay(event.target.checked)}
                />
                Show indicator raster (WMS)
              </label>
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={showReferenceOverlays}
                  onChange={(event) => setShowReferenceOverlays(event.target.checked)}
                />
                Regional reference (roads, land use, boundaries)
              </label>
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={showVulnerabilityWfs}
                  onChange={(event) => setShowVulnerabilityWfs(event.target.checked)}
                />
                Vulnerability facilities (WFS)
              </label>
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={showAqWfs}
                  onChange={(event) => setShowAqWfs(event.target.checked)}
                />
                Air quality stations (WFS)
              </label>
              <label className="block space-y-1 text-xs">
                <span className="text-muted-foreground">Raster opacity</span>
                <input
                  type="range"
                  min={0.2}
                  max={1}
                  step={0.05}
                  value={rasterOpacity}
                  disabled={!showRasterOverlay}
                  onChange={(event) => setRasterOpacity(Number(event.target.value))}
                  className="w-full"
                />
              </label>
              {ogcLayers.length > 0 ? (
                <p className="text-xs text-muted-foreground">
                  {ogcLayers.length} OGC layers registered
                  {Object.keys(OGC_GROUP_LABELS).length > 0 ? " (GeoServer)" : ""}
                </p>
              ) : null}
            </div>

            {layerGroups.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                No layers match the current filters. Run{" "}
                <code className="rounded bg-muted px-1 py-0.5 text-xs">
                  make pipelines.sentinel-openeo
                </code>{" "}
                to generate composites.
              </p>
            ) : (
              <div className="max-h-[36vh] space-y-2 overflow-y-auto pr-1">
                {layerGroups.map(([groupKey, items]) => (
                  <LayerGroup
                    key={groupKey}
                    groupKey={groupKey}
                    items={items}
                    selectedId={effectiveSelectedId}
                    onSelect={setSelectedId}
                  />
                ))}
              </div>
            )}

            {selectedLayer ? (
              <LayerDetailCard layer={selectedLayer} />
            ) : null}
          </CardContent>
        </Card>

        <div className="h-[min(78vh,780px)] min-h-[480px]">
          <LayersMap
            layers={footprintLayers}
            selectedLayer={selectedLayer}
            selectedId={effectiveSelectedId}
            onSelectLayer={setSelectedId}
            wmsOverlays={wmsOverlays}
            wfsOverlays={wfsOverlays}
            showRasterLegend={showRasterOverlay}
            indicatorMeta={selectedIndicatorMeta}
          />
        </div>
      </div>
    </div>
  );
}
