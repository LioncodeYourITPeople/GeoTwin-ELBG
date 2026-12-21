"use client";

import dynamic from "next/dynamic";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  ExternalLink,
  Layers,
  LoaderCircle,
  RefreshCw,
} from "lucide-react";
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
import {
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from "@/components/ui/tabs";
import { INDICATOR_COLORS, layerBbox } from "@/lib/layer-geojson";
import {
  formatIndicatorValue,
  getIndicatorMeta,
  humanizeIndicatorId,
} from "@/lib/layer-indicators";
import type { RasterLayerItem, RasterLayerListResponse } from "@/lib/layer-types";
import {
  AQ_MAP_METRICS,
  referenceVectorLayersForRegion,
  vectorLayerGeometry,
  type AqMapMetric,
  type ReferenceOverlayKind,
} from "@/lib/map-layers";
import type { MapLayerItem, MapLayerListResponse } from "@/lib/map-layer-types";
import { cn } from "@/lib/utils";
import { LINK_HIGHLIGHT, SELECTED_LIST_ITEM } from "@/lib/theme-highlights";

import type {
  RasterTileOverlayState,
  VectorOverlayState,
} from "@/components/map/layers-map";

function MapLoadingFallback() {
  const t = useTranslations("map");
  return (
    <div className="flex h-full min-h-[240px] items-center justify-center rounded-lg border border-border bg-muted text-sm text-muted-foreground">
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

function indicatorLabel(
  indicator: string,
  ti: (key: string) => string,
): string {
  const meta = getIndicatorMeta(indicator);
  if (!meta) {
    return humanizeIndicatorId(indicator);
  }
  return ti(meta.tLabel);
}

function indicatorShortLabel(
  indicator: string,
  ti: (key: string) => string,
): string {
  const meta = getIndicatorMeta(indicator);
  if (!meta) {
    return humanizeIndicatorId(indicator);
  }
  if (meta.tShortLabel) {
    return ti(meta.tShortLabel);
  }
  return meta.shortLabel;
}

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
          <p className="font-medium">{indicatorLabel(indicator, ti)}</p>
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

function LayerDetailCard({
  layer,
  compact = false,
}: {
  layer: RasterLayerItem;
  compact?: boolean;
}) {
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
        <p className="font-medium">{indicatorLabel(layer.indicator, ti)}</p>
      </div>

      <p className="text-muted-foreground capitalize">{layer.pilot_region}</p>

      <p className="text-xs text-muted-foreground">
        {formatDate(layer.composite_start)} – {formatDate(layer.composite_end)}
      </p>

      {meta && !compact ? (
        <>
          <p className="text-xs leading-relaxed text-muted-foreground">
            {ti(meta.tDesc)}
          </p>
          <p className="rounded-md bg-background/80 px-2.5 py-2 text-xs leading-relaxed">
            {ti(meta.tInterpretation)}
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

      {!compact ? (
        <p className="font-mono text-[0.65rem] text-muted-foreground break-all">
          {layer.storage_key}
        </p>
      ) : null}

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

type OverlayTogglesProps = {
  showRasterOverlay: boolean;
  setShowRasterOverlay: (value: boolean) => void;
  showRoads: boolean;
  setShowRoads: (value: boolean) => void;
  showLanduse: boolean;
  setShowLanduse: (value: boolean) => void;
  showBoundaries: boolean;
  setShowBoundaries: (value: boolean) => void;
  showVulnerabilityWfs: boolean;
  setShowVulnerabilityWfs: (value: boolean) => void;
  showAqWfs: boolean;
  setShowAqWfs: (value: boolean) => void;
  showAqHeatmap: boolean;
  setShowAqHeatmap: (value: boolean) => void;
  aqMapMetric: AqMapMetric;
  setAqMapMetric: (value: AqMapMetric) => void;
  rasterOpacity: number;
  setRasterOpacity: (value: number) => void;
  mapLayersCount: number;
  referenceNeedsRegion: boolean;
};

function OverlayToggles({
  showRasterOverlay,
  setShowRasterOverlay,
  showRoads,
  setShowRoads,
  showLanduse,
  setShowLanduse,
  showBoundaries,
  setShowBoundaries,
  showVulnerabilityWfs,
  setShowVulnerabilityWfs,
  showAqWfs,
  setShowAqWfs,
  showAqHeatmap,
  setShowAqHeatmap,
  aqMapMetric,
  setAqMapMetric,
  rasterOpacity,
  setRasterOpacity,
  mapLayersCount,
  referenceNeedsRegion,
}: OverlayTogglesProps) {
  const t = useTranslations("map");

  return (
    <div className="space-y-3">
      <label className="flex items-center gap-2 text-sm">
        <input
          type="checkbox"
          checked={showRasterOverlay}
          onChange={(event) => setShowRasterOverlay(event.target.checked)}
        />
        {t("show_raster")}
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

      <div className="space-y-1.5 border-t border-border/50 pt-3">
        <p className="text-xs font-medium text-muted-foreground">
          {t("reference_overlays")}
        </p>
        <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-2">
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={showRoads}
              onChange={(event) => setShowRoads(event.target.checked)}
            />
            {t("show_roads")}
          </label>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={showLanduse}
              onChange={(event) => setShowLanduse(event.target.checked)}
            />
            {t("show_landuse")}
          </label>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={showBoundaries}
              onChange={(event) => setShowBoundaries(event.target.checked)}
            />
            {t("show_boundaries")}
          </label>
        </div>
        {referenceNeedsRegion ? (
          <p className="text-xs text-amber-700 dark:text-amber-300">
            {t("reference_needs_region")}
          </p>
        ) : null}
      </div>

      <div className="space-y-1.5 border-t border-border/50 pt-3">
        <p className="text-xs font-medium text-muted-foreground">
          {t("observation_overlays")}
        </p>
        <div className="grid grid-cols-1 gap-1.5">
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
          <label className="flex flex-col gap-1 pl-6 text-sm">
            <span className="text-muted-foreground">{t("aq_map_metric")}</span>
            <select
              className="rounded-md border border-input bg-background px-2 py-1 text-sm"
              value={aqMapMetric}
              disabled={!showAqWfs}
              onChange={(event) =>
                setAqMapMetric(event.target.value as AqMapMetric)
              }
            >
              {AQ_MAP_METRICS.map((metric) => (
                <option key={metric} value={metric}>
                  {t(`aq_metric_${metric}`)}
                </option>
              ))}
            </select>
          </label>
        </div>
      </div>

      {mapLayersCount > 0 ? (
        <p className="text-xs text-muted-foreground">
          {mapLayersCount} {t("map_layers_registered")}
        </p>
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
  const ti = useTranslations("indicators");
  const [layers, setLayers] = useState<RasterLayerItem[]>(initialLayers);
  const [mapLayers] = useState(initialMapLayers);
  const [showRoads, setShowRoads] = useState(true);
  const [showLanduse, setShowLanduse] = useState(true);
  const [showBoundaries, setShowBoundaries] = useState(true);
  const [showRasterOverlay, setShowRasterOverlay] = useState(true);
  const [showVulnerabilityWfs, setShowVulnerabilityWfs] = useState(true);
  const [vulensPublished, setVulensPublished] = useState(false);
  const [showAqWfs, setShowAqWfs] = useState(false);
  const [showAqHeatmap, setShowAqHeatmap] = useState(false);
  const [aqMapMetric, setAqMapMetric] = useState<
    "pm25" | "no2" | "pm10" | "o3"
  >("pm25");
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
  const [panelTab, setPanelTab] = useState("layers");

  useEffect(() => {
    let cancelled = false;
    void fetch("/api/open/map/layers", { cache: "no-store" })
      .then((response) => (response.ok ? response.json() : null))
      .then((payload: MapLayerListResponse | null) => {
        if (cancelled || !payload) {
          return;
        }
        setVulensPublished(
          payload.items.some((item) => item.id === "vulens_clusters"),
        );
      })
      .catch(() => {
        if (!cancelled) {
          setVulensPublished(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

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
    const referenceKinds: ReferenceOverlayKind[] = [];
    if (showRoads) {
      referenceKinds.push("roads");
    }
    if (showLanduse) {
      referenceKinds.push("landuse");
    }
    if (showBoundaries) {
      referenceKinds.push("boundaries");
    }

    if (referenceKinds.length > 0 && selectedLayer) {
      for (const layerId of referenceVectorLayersForRegion(
        selectedLayer.pilot_region,
        referenceKinds,
      )) {
        overlays.push({
          layerId,
          geometry: vectorLayerGeometry(layerId),
          visible: true,
        });
      }
    } else if (referenceKinds.length > 0 && regionFilter !== "all") {
      for (const layerId of referenceVectorLayersForRegion(
        regionFilter,
        referenceKinds,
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
      if (vulensPublished) {
        overlays.push({
          layerId: "vulens_clusters",
          geometry: "polygon",
          visible: true,
        });
      }
    }
    if (showAqWfs) {
      overlays.push({
        layerId: "aq_observations",
        geometry: "point",
        visible: true,
        heatmap: showAqHeatmap,
        aqMetric: aqMapMetric,
      });
    }

    return overlays;
  }, [
    aqMapMetric,
    regionFilter,
    selectedLayer,
    showAqHeatmap,
    showAqWfs,
    showBoundaries,
    showLanduse,
    showRoads,
    showVulnerabilityWfs,
    vulensPublished,
  ]);

  const rasterTileOverlay = useMemo((): RasterTileOverlayState | null => {
    if (!showRasterOverlay || !selectedLayer) {
      return null;
    }
    const bbox = layerBbox(selectedLayer);
    return {
      layerId: selectedLayer.id,
      visible: true,
      opacity: rasterOpacity,
      bounds: bbox
        ? [bbox.west, bbox.south, bbox.east, bbox.north]
        : undefined,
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

  const selectLayer = useCallback((id: number) => {
    setSelectedId(id);
    setPanelTab("details");
  }, []);

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-3 overflow-hidden lg:gap-3">
      <div className="shrink-0 space-y-3">
        <PageHeader
          icon={Layers}
          title={pageTitle ?? t("page_title_environmental")}
          description={pageDescription ?? t("page_desc_environmental")}
          actions={
            <Button
              variant="outline"
              size="sm"
              onClick={() => void refreshLayers()}
              disabled={loading}
              className="shrink-0"
            >
              {loading ? (
                <LoaderCircle className="size-4 animate-spin" />
              ) : (
                <RefreshCw className="size-4" />
              )}
              <span className="hidden sm:inline">{t("refresh_layers")}</span>
            </Button>
          }
        />

        <AiNoticeBanner feature="map" variant="inline" className="hidden sm:block" />

        {error ? (
          <Alert variant="destructive">
            <AlertTitle>{t("load_error")}</AlertTitle>
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        ) : null}

        {!showRasterOverlay && selectedLayer ? (
          <Alert className="hidden lg:flex">
            <AlertTitle>{t("raster_overlay_off")}</AlertTitle>
            <AlertDescription>{t("raster_overlay_off_desc")}</AlertDescription>
          </Alert>
        ) : null}
      </div>

      <div className="flex min-h-0 flex-1 flex-col gap-3 overflow-hidden lg:grid lg:grid-cols-[minmax(280px,360px)_minmax(0,1fr)] lg:items-stretch lg:gap-4">
        <aside
          className="order-last min-h-0 lg:order-none lg:h-full lg:overflow-hidden"
        >
          <Card className="flex max-h-[min(70dvh,640px)] flex-col border-border/70 lg:h-full lg:max-h-none">
            <CardHeader className="shrink-0 space-y-3 pb-3">
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <CardTitle className="flex items-center gap-2 text-base">
                    <Layers className="size-4 shrink-0" />
                    {t("layer_catalog")}
                  </CardTitle>
                  <CardDescription className="mt-1">
                    {t("layer_catalog_desc_indicators", {
                      count: layerGroups.length,
                    })}
                    {" · "}
                    {t("layer_catalog_desc_composites", {
                      count: filteredLayers.length,
                    })}
                  </CardDescription>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2">
                <label className="space-y-1 text-xs">
                  <span className="text-muted-foreground">
                    {t("filter_by_indicator")}
                  </span>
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
                          : indicatorShortLabel(value, ti)}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="space-y-1 text-xs">
                  <span className="text-muted-foreground">
                    {t("filter_by_region")}
                  </span>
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
            </CardHeader>

            <CardContent className="flex min-h-0 flex-1 flex-col overflow-hidden pt-0">
              <Tabs
                value={panelTab}
                onValueChange={(value) => {
                  if (typeof value === "string") {
                    setPanelTab(value);
                  }
                }}
                className="flex min-h-0 flex-1 flex-col gap-3 overflow-hidden"
              >
                <TabsList className="grid w-full shrink-0 grid-cols-3">
                  <TabsTrigger value="layers">{t("tab_layers")}</TabsTrigger>
                  <TabsTrigger value="overlays">{t("tab_overlays")}</TabsTrigger>
                  <TabsTrigger value="details">{t("tab_details")}</TabsTrigger>
                </TabsList>

                <TabsContent
                  value="layers"
                  className="min-h-0 flex-1 overflow-y-auto pr-1"
                >
                  {layerGroups.length === 0 ? (
                    <p className="text-sm text-muted-foreground">
                      {t("no_layers_match")}
                    </p>
                  ) : (
                    <div className="space-y-2 pb-2">
                      {layerGroups.map(([groupKey, items]) => (
                        <LayerGroup
                          key={groupKey}
                          groupKey={groupKey}
                          items={items}
                          selectedId={effectiveSelectedId}
                          onSelect={selectLayer}
                        />
                      ))}
                    </div>
                  )}
                </TabsContent>

                <TabsContent
                  value="overlays"
                  className="min-h-0 flex-1 space-y-4 overflow-y-auto pr-1"
                >
                  <OverlayToggles
                    showRasterOverlay={showRasterOverlay}
                    setShowRasterOverlay={setShowRasterOverlay}
                    showRoads={showRoads}
                    setShowRoads={setShowRoads}
                    showLanduse={showLanduse}
                    setShowLanduse={setShowLanduse}
                    showBoundaries={showBoundaries}
                    setShowBoundaries={setShowBoundaries}
                    showVulnerabilityWfs={showVulnerabilityWfs}
                    setShowVulnerabilityWfs={setShowVulnerabilityWfs}
                    showAqWfs={showAqWfs}
                    setShowAqWfs={setShowAqWfs}
                    showAqHeatmap={showAqHeatmap}
                    setShowAqHeatmap={setShowAqHeatmap}
                    aqMapMetric={aqMapMetric}
                    setAqMapMetric={setAqMapMetric}
                    rasterOpacity={rasterOpacity}
                    setRasterOpacity={setRasterOpacity}
                    mapLayersCount={mapLayers.length}
                    referenceNeedsRegion={
                      (showRoads || showLanduse || showBoundaries) &&
                      !selectedLayer &&
                      regionFilter === "all"
                    }
                  />
                </TabsContent>

                <TabsContent
                  value="details"
                  className="min-h-0 flex-1 overflow-y-auto pr-1"
                >
                  {selectedLayer ? (
                    <LayerDetailCard layer={selectedLayer} />
                  ) : (
                    <p className="text-sm text-muted-foreground">
                      {t("select_layer")}
                    </p>
                  )}
                </TabsContent>
              </Tabs>
            </CardContent>
          </Card>
        </aside>

        <div
          className="order-2 min-h-[280px] flex-1 sm:min-h-[360px] lg:order-none lg:min-h-0 lg:overflow-hidden"
          role="region"
          aria-label={t("map_view")}
        >
          <div className="h-[min(58dvh,520px)] sm:h-[min(64dvh,620px)] lg:h-full lg:min-h-0">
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
    </div>
  );
}