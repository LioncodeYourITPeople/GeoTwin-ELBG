"use client";

import dynamic from "next/dynamic";
import { useCallback, useEffect, useMemo, useState } from "react";
import { ExternalLink, Layers, LoaderCircle, RefreshCw } from "lucide-react";
import { useTranslations } from "next-intl";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { AiNoticeBanner } from "@/components/compliance/ai-notice-banner";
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
  referenceVectorLayersForRegion,
  vectorLayerGeometry,
} from "@/lib/map-layers";
import type { MapLayerItem } from "@/lib/map-layer-types";
import { cn } from "@/lib/utils";
import { LINK_HIGHLIGHT, SELECTED_LIST_ITEM } from "@/lib/theme-highlights";

import type {
  RasterTileOverlayState,
  VectorOverlayState,
} from "@/components/map/layers-map";

function MapLoadingFallback() {
  const t = useTranslations("map");
  return (
    <div className="flex h-full min-h-[420px] items-center justify-center rounded-lg border border-border bg-muted text-sm text-muted-foreground">
      {t("loading_map")}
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
  initialLayers?: RasterLayerItem[];
  initialMapLayers?: MapLayerItem[];
  pageTitle?: string;
  pageDescription?: string;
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
            {t("composite_periods")}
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
          <span className="text-muted-foreground">{t("composite_ending")} </span>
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
            <dt className="text-muted-foreground">{t("regional_mean")}</dt>
            <dd className="font-medium">
              {formatIndicatorValue(layer.indicator, layer.stats.mean)}
            </dd>
          </div>
        ) : null}
        {typeof layer.stats.min === "number" ? (
          <div>
            <dt className="text-muted-foreground">{t("minimum")}</dt>
            <dd>{formatIndicatorValue(layer.indicator, layer.stats.min)}</dd>
          </div>
        ) : null}
        {typeof layer.stats.max === "number" ? (
          <div>
            <dt className="text-muted-foreground">{t("maximum")}</dt>
            <dd>{formatIndicatorValue(layer.indicator, layer.stats.max)}</dd>
          </div>
        ) : null}
        {layer.stats.valid_pixel_pct != null ? (
          <div>
            <dt className="text-muted-foreground">{t("valid_coverage")}</dt>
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
          {t("open_cog")}
          <ExternalLink className="size-3.5" />
        </a>
      ) : null}
    </div>
  );
}

export function LayersMapPanel({
  initialLayers = [],
  initialMapLayers = [],
  pageTitle,
  pageDescription,
}: LayersMapPanelProps) {
  const t = useTranslations("map");
  const [layers, setLayers] = useState<RasterLayerItem[]>(initialLayers);
  const [mapLayers] = useState(initialMapLayers);
  const [showReferenceOverlays, setShowReferenceOverlays] = useState(true);
  const [showRasterOverlay, setShowRasterOverlay] = useState(true);
  const [showVulnerabilityWfs, setShowVulnerabilityWfs] = useState(true);
  const [showAqWfs, setShowAqWfs] = useState(false);
  const [showAqHeatmap, setShowAqHeatmap] = useState(false);
  const [rasterOpacity, setRasterOpacity] = useState(0.8);
  const [selectedId, setSelectedId] = useState<number | null>(
    initialLayers[0]?.id ?? null,
  );
  const [indicatorFilter, setIndicatorFilter] =
    useState<(typeof INDICATORS)[number]>("all");
  const [regionFilter, setRegionFilter] =
    useState<(typeof REGIONS)[number]>("all");
  const [loading, setLoading] = useState(initialLayers.length === 0);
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

  const vectorOverlays = useMemo((): VectorOverlayState[] => {
    const overlays: VectorOverlayState[] = [];

    if (showReferenceOverlays && selectedLayer) {
      for (const layerId of referenceVectorLayersForRegion(
        selectedLayer.pilot_region,
      )) {
        overlays.push({
          layerId,
          geometry: vectorLayerGeometry(layerId),
          visible: true,
        });
      }
    }

    if (showVulnerabilityWfs) {
      overlays.push({
        layerId: "poi_vulnerability",
        geometry: "point",
        visible: true,
      });
    }
    if (showAqWfs) {
      overlays.push({
        layerId: "aq_observations",
        geometry: "point",
        visible: true,
        heatmap: showAqHeatmap,
      });
    }

    return overlays;
  }, [selectedLayer, showAqHeatmap, showAqWfs, showReferenceOverlays, showVulnerabilityWfs]);

  const rasterTileOverlay = useMemo((): RasterTileOverlayState | null => {
    if (!showRasterOverlay || !selectedLayer) {
      return null;
    }
    return {
      layerId: selectedLayer.id,
      visible: true,
      opacity: rasterOpacity,
    };
  }, [rasterOpacity, selectedLayer, showRasterOverlay]);

  const fetchLayerCatalog = useCallback(async (): Promise<RasterLayerItem[]> => {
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
    return payload.items;
  }, [indicatorFilter, regionFilter]);

  const applyLayerCatalog = useCallback((items: RasterLayerItem[]) => {
    setLayers(items);
    setSelectedId((current) => {
      if (items.length === 0) {
        return null;
      }
      if (current != null && items.some((item) => item.id === current)) {
        return current;
      }
      return items[0].id;
    });
  }, []);

  const refreshLayers = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const items = await fetchLayerCatalog();
      applyLayerCatalog(items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load layers");
    } finally {
      setLoading(false);
    }
  }, [applyLayerCatalog, fetchLayerCatalog]);

  useEffect(() => {
    if (initialLayers.length > 0) {
      return;
    }
    let cancelled = false;
    void (async () => {
      try {
        const items = await fetchLayerCatalog();
        if (cancelled) {
          return;
        }
        applyLayerCatalog(items);
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load layers");
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    })();
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- load catalog once on mount
  }, []);

  return (
    <div className="space-y-6">
      <PageHeader
        icon={Layers}
        title={pageTitle ?? t("page_title_environmental")}
        description={pageDescription ?? t("page_desc_environmental")}
      />

      <AiNoticeBanner feature="map" />

      {error ? (
        <Alert variant="destructive">
          <AlertTitle>{t("load_error")}</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}

      {!showRasterOverlay && selectedLayer ? (
        <Alert>
          <AlertTitle>{t("raster_overlay_off")}</AlertTitle>
          <AlertDescription>{t("raster_overlay_off_desc")}</AlertDescription>
        </Alert>
      ) : null}

      <div className="grid gap-4 lg:grid-cols-[320px_minmax(0,1fr)] lg:items-start">
        <Card className="border-border/70">
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between gap-2">
              <div>
                <CardTitle className="flex items-center gap-2 text-base">
                  <Layers className="size-4" />
                  {t("layer_catalog")}
                </CardTitle>
                <CardDescription>
                  {t("layer_catalog_desc_indicators", {
                    count: layerGroups.length,
                  })}
                  {" · "}
                  {t("layer_catalog_desc_composites", {
                    count: filteredLayers.length,
                  })}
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
                {t("refresh_layers")}
              </Button>
            </div>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-2 gap-2">
              <label className="space-y-1 text-xs">
                <span className="text-muted-foreground">{t("filter_by_indicator")}</span>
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
                        ? t("all_indicators")
                        : (getIndicatorMeta(value)?.shortLabel ?? value)}
                    </option>
                  ))}
                </select>
              </label>
              <label className="space-y-1 text-xs">
                <span className="text-muted-foreground">{t("filter_by_region")}</span>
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
                      {value === "all" ? t("all_regions") : value}
                    </option>
                  ))}
                </select>
              </label>
            </div>

            <div className="space-y-2 rounded-lg border border-border/70 p-3">
              <p className="text-sm font-medium">{t("map_overlays")}</p>
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={showRasterOverlay}
                  onChange={(event) => setShowRasterOverlay(event.target.checked)}
                />
                {t("show_raster")}
              </label>
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={showReferenceOverlays}
                  onChange={(event) => setShowReferenceOverlays(event.target.checked)}
                />
                {t("show_reference")}
              </label>
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={showVulnerabilityWfs}
                  onChange={(event) => setShowVulnerabilityWfs(event.target.checked)}
                />
                {t("show_vulnerability")}
              </label>
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={showAqWfs}
                  onChange={(event) => {
                    const on = event.target.checked;
                    setShowAqWfs(on);
                    if (!on) {
                      setShowAqHeatmap(false);
                    }
                  }}
                />
                {t("show_stations")}
              </label>
              <label className="flex items-center gap-2 text-sm pl-6">
                <input
                  type="checkbox"
                  checked={showAqHeatmap}
                  disabled={!showAqWfs}
                  onChange={(event) => setShowAqHeatmap(event.target.checked)}
                />
                {t("show_aq_heatmap")}
              </label>
              <label className="block space-y-1 text-xs">
                <span className="text-muted-foreground">{t("raster_opacity")}</span>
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
              {mapLayers.length > 0 ? (
                <p className="text-xs text-muted-foreground">
                  {mapLayers.length} {t("map_layers_registered")}
                </p>
              ) : null}
            </div>

            {layerGroups.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                {t("no_layers_match")}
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

        <div
          className="h-[min(78vh,780px)] min-h-[480px]"
          role="region"
          aria-label={t("map_view")}
        >
          <LayersMap
            layers={footprintLayers}
            selectedLayer={selectedLayer}
            selectedId={effectiveSelectedId}
            onSelectLayer={setSelectedId}
            vectorOverlays={vectorOverlays}
            aqHeatmapEnabled={showAqWfs && showAqHeatmap}
            rasterTileOverlay={rasterTileOverlay}
            showRasterLegend={showRasterOverlay}
            indicatorMeta={selectedIndicatorMeta}
          />
        </div>
      </div>
    </div>
  );
}