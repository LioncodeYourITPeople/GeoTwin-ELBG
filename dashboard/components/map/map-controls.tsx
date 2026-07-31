"use client";

import {
  Crosshair,
  Layers,
  Maximize2,
  Minimize2,
  RotateCcw,
  Settings2,
  X,
} from "lucide-react";
import { useState, type CSSProperties, type ReactNode } from "react";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import {
  BASEMAP_PRESETS,
  type MapDisplaySettings,
} from "@/lib/map-config";
import type { IndicatorMeta } from "@/lib/layer-indicators";
import { cn } from "@/lib/utils";

type MapControlsProps = {
  display: MapDisplaySettings;
  onDisplayChange: (patch: Partial<MapDisplaySettings>) => void;
  onResetView: () => void;
  isFullscreen: boolean;
  onToggleFullscreen: () => void;
  belowToolbar?: ReactNode;
};

export function MapControls({
  display,
  onDisplayChange,
  onResetView,
  isFullscreen,
  onToggleFullscreen,
  belowToolbar,
}: MapControlsProps) {
  const [showSettings, setShowSettings] = useState(false);
  const t = useTranslations("map");

  return (
    <div className="pointer-events-auto absolute left-3 top-3 z-20 flex flex-col items-start gap-2">
      <div className="flex items-center gap-1 rounded-lg border border-border/80 bg-background/95 p-1 shadow-sm backdrop-blur">
        <Button
          type="button"
          variant="ghost"
          size="sm"
          className="h-8 px-2"
          onClick={onResetView}
          title={t("reset_view_title")}
        >
          <RotateCcw className="size-4" />
          <span className="sr-only">{t("reset_view")}</span>
        </Button>
        <Button
          type="button"
          variant="ghost"
          size="sm"
          className="h-8 px-2"
          onClick={onToggleFullscreen}
          title={isFullscreen ? t("exit_fullscreen") : t("fullscreen")}
        >
          {isFullscreen ? (
            <Minimize2 className="size-4" />
          ) : (
            <Maximize2 className="size-4" />
          )}
          <span className="sr-only">
            {isFullscreen ? t("exit_fullscreen") : t("fullscreen")}
          </span>
        </Button>
        <Button
          type="button"
          variant={showSettings ? "secondary" : "ghost"}
          size="sm"
          className="h-8 px-2"
          onClick={() => setShowSettings((open) => !open)}
          title={t("map_settings_title")}
        >
          <Settings2 className="size-4" />
          <span className="sr-only">{t("map_settings")}</span>
        </Button>
      </div>

      {belowToolbar}

      {showSettings ? (
        <div className="w-72 rounded-lg border border-border/80 bg-background/95 p-3 shadow-md backdrop-blur">
          <p className="flex items-center gap-2 text-sm font-medium">
            <Layers className="size-4" />
            {t("map_display")}
          </p>

          <div className="mt-3 space-y-3">
            <label className="block space-y-1.5 text-xs">
              <span className="text-muted-foreground">{t("basemap")}</span>
              <select
                className="w-full rounded-md border border-input bg-background px-2 py-1.5 text-sm"
                value={display.basemapId}
                onChange={(event) =>
                  onDisplayChange({ basemapId: event.target.value })
                }
              >
                {BASEMAP_PRESETS.map((preset) => (
                  <option key={preset.id} value={preset.id}>
                    {preset.label}
                  </option>
                ))}
              </select>
            </label>

            <div className="space-y-2 rounded-md border border-border/60 p-2.5">
              <p className="text-xs font-medium">{t("layer_footprints")}</p>
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={display.showFootprints}
                  onChange={(event) =>
                    onDisplayChange({ showFootprints: event.target.checked })
                  }
                />
                {t("show_footprints")}
              </label>
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={display.showFootprintFill}
                  disabled={!display.showFootprints}
                  onChange={(event) =>
                    onDisplayChange({ showFootprintFill: event.target.checked })
                  }
                />
                {t("fill")}
              </label>
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={display.showFootprintLines}
                  disabled={!display.showFootprints}
                  onChange={(event) =>
                    onDisplayChange({ showFootprintLines: event.target.checked })
                  }
                />
                {t("outlines")}
              </label>
              <label className="block space-y-1 text-xs">
                <span className="text-muted-foreground">
                  {t("fill_opacity", { pct: Math.round(display.footprintFillOpacity * 100) })}
                </span>
                <input
                  type="range"
                  min={0.05}
                  max={0.6}
                  step={0.01}
                  value={display.footprintFillOpacity}
                  disabled={!display.showFootprints || !display.showFootprintFill}
                  onChange={(event) =>
                    onDisplayChange({
                      footprintFillOpacity: Number(event.target.value),
                    })
                  }
                  className="w-full"
                />
              </label>
              <label className="block space-y-1 text-xs">
                <span className="text-muted-foreground">
                  {t("line_width", { px: display.footprintLineWidth.toFixed(1) })}
                </span>
                <input
                  type="range"
                  min={0.5}
                  max={4}
                  step={0.25}
                  value={display.footprintLineWidth}
                  disabled={!display.showFootprints || !display.showFootprintLines}
                  onChange={(event) =>
                    onDisplayChange({
                      footprintLineWidth: Number(event.target.value),
                    })
                  }
                  className="w-full"
                />
              </label>
            </div>

            <div className="space-y-2 rounded-md border border-border/60 p-2.5">
              <p className="text-xs font-medium">{t("overlays")}</p>
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={display.showLegend}
                  onChange={(event) =>
                    onDisplayChange({ showLegend: event.target.checked })
                  }
                />
                {t("indicator_legend")}
              </label>
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={display.showCoordinates}
                  onChange={(event) =>
                    onDisplayChange({ showCoordinates: event.target.checked })
                  }
                />
                {t("cursor_coordinates")}
              </label>
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={display.showScale}
                  onChange={(event) =>
                    onDisplayChange({ showScale: event.target.checked })
                  }
                />
                {t("scale_bar")}
              </label>
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={display.showLayerInfo}
                  onChange={(event) =>
                    onDisplayChange({ showLayerInfo: event.target.checked })
                  }
                />
                {t("layer_summary")}
              </label>
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={display.showHoverInfo}
                  onChange={(event) =>
                    onDisplayChange({ showHoverInfo: event.target.checked })
                  }
                />
                {t("footprint_hover")}
              </label>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}

type CollapsibleMapInfoBoxProps = {
  visible: boolean;
  onVisibleChange: (visible: boolean) => void;
  collapsedLabel: string;
  collapsedIcon?: ReactNode;
  className?: string;
  style?: CSSProperties;
  showRestoreButton?: boolean;
  children: ReactNode;
};

export function CollapsibleMapInfoBox({
  visible,
  onVisibleChange,
  collapsedLabel,
  collapsedIcon,
  className,
  style,
  showRestoreButton = true,
  children,
}: CollapsibleMapInfoBoxProps) {
  const tCommon = useTranslations("common");

  if (!visible) {
    if (!showRestoreButton) {
      return null;
    }

    return (
      <button
        type="button"
        onClick={() => onVisibleChange(true)}
        className={cn(
          "pointer-events-auto flex size-8 shrink-0 items-center justify-center rounded-md border border-border/70",
          "bg-background/90 shadow-sm backdrop-blur",
          "text-muted-foreground transition-colors hover:bg-muted/80 hover:text-foreground",
        )}
        style={style}
        title={collapsedLabel}
        aria-label={collapsedLabel}
      >
        {collapsedIcon}
        <span className="sr-only">{collapsedLabel}</span>
      </button>
    );
  }

  return (
    <div className={cn("group relative", className)} style={style}>
      {children}
      <button
        type="button"
        onClick={() => onVisibleChange(false)}
        className={cn(
          "absolute -right-1.5 -top-1.5 flex size-5 items-center justify-center rounded-full",
          "border border-border/70 bg-background text-muted-foreground shadow-sm",
          "opacity-80 transition-opacity hover:bg-muted hover:text-foreground hover:opacity-100",
        )}
        title="Hide"
        aria-label={tCommon("hide")}
      >
        <X className="size-3" />
      </button>
    </div>
  );
}

type MapScaleBarProps = {
  zoom: number;
  lat: number;
  visible: boolean;
};

function niceScaleMeters(maxMeters: number): number {
  if (maxMeters <= 0) {
    return 0;
  }

  const magnitude = Math.pow(10, Math.floor(Math.log10(maxMeters)));
  const digit = maxMeters / magnitude;

  if (digit >= 5) {
    return 5 * magnitude;
  }
  if (digit >= 2) {
    return 2 * magnitude;
  }
  return magnitude;
}

function formatScaleDistance(meters: number): string {
  if (meters >= 1000) {
    const km = meters / 1000;
    return Number.isInteger(km) ? `${km} km` : `${km.toFixed(1)} km`;
  }
  return `${Math.round(meters)} m`;
}

function getScaleBarMetrics(
  maxWidthPx: number,
  zoom: number,
  lat: number,
): { width: number; label: string } {
  const latRad = (lat * Math.PI) / 180;
  const metersPerPixel =
    (40075016.686 * Math.cos(latRad)) / (512 * Math.pow(2, zoom));
  const distance = niceScaleMeters(metersPerPixel * maxWidthPx);

  return {
    width: distance / metersPerPixel,
    label: formatScaleDistance(distance),
  };
}

export function MapScaleBar({ zoom, lat, visible }: MapScaleBarProps) {
  if (!visible) {
    return null;
  }

  const { width, label } = getScaleBarMetrics(120, zoom, lat);

  return (
    <div
      className={cn(
        "rounded-md border border-border/70 bg-background/90 px-2.5 py-1.5 text-xs shadow-sm backdrop-blur",
      )}
    >
      <div
        className="h-0.5 rounded-full bg-foreground/60"
        style={{ width: `${width}px` }}
      />
      <p className="mt-1 text-muted-foreground">{label}</p>
    </div>
  );
}

type MapLegendProps = {
  items: Record<string, string>;
  visible: boolean;
};

export function MapLegend({ items, visible }: MapLegendProps) {
  const t = useTranslations("map");
  if (!visible) {
    return null;
  }

  return (
    <div className="rounded-md border border-border/70 bg-background/90 px-3 py-2 text-xs shadow-sm backdrop-blur">
      <p className="font-medium">{t("legend")}</p>
      <ul className="mt-1 space-y-0.5">
        {Object.entries(items).map(([key, color]) => (
          <li key={key} className="flex items-center gap-2 capitalize">
            <span
              className="inline-block size-2.5 rounded-full"
              style={{ backgroundColor: color }}
            />
            {key}
          </li>
        ))}
      </ul>
    </div>
  );
}

type RasterIndicatorLegendProps = {
  meta: IndicatorMeta;
  visible: boolean;
};

export function RasterIndicatorLegend({
  meta,
  visible,
}: RasterIndicatorLegendProps) {
  if (!visible) {
    return null;
  }

  const gradient = meta.legendStops
    .map((stop) => stop.color)
    .join(", ");

  return (
    <div className="max-w-[220px] rounded-md border border-border/70 bg-background/90 px-3 py-2 text-xs shadow-sm backdrop-blur">
      <p className="font-medium">{meta.shortLabel} scale</p>
      <p className="mt-0.5 text-[0.65rem] text-muted-foreground">{meta.unit}</p>
      <div
        className="mt-2 h-2.5 w-full rounded-full"
        style={{
          background: `linear-gradient(to right, ${gradient})`,
        }}
      />
      <ul className="mt-1.5 space-y-0.5 text-muted-foreground">
        {meta.legendStops.map((stop) => (
          <li key={stop.label} className="flex items-center gap-2">
            <span
              className="inline-block size-2 shrink-0 rounded-sm"
              style={{ backgroundColor: stop.color }}
            />
            <span>{stop.label}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

type MapInfoHudProps = {
  legend: Record<string, string>;
  indicatorMeta?: IndicatorMeta | null;
  showRasterLegend?: boolean;
  showRoadLegend?: boolean;
  display: MapDisplaySettings;
  viewZoom: number;
  viewLat: number;
  cursorLng: number | null;
  cursorLat: number | null;
  cursorZoom: number | null;
};

export function RoadClassLegend({ visible }: { visible: boolean }) {
  const t = useTranslations("map");
  if (!visible) {
    return null;
  }

  const items = [
    { label: t("road_motorway"), color: "#c92a2a" },
    { label: t("road_primary"), color: "#f08c00" },
    { label: t("road_secondary"), color: "#fcc419" },
    { label: t("road_local"), color: "#868e96" },
  ];

  return (
    <div className="rounded-md border border-border/70 bg-background/90 px-3 py-2 text-xs shadow-sm backdrop-blur">
      <p className="font-medium">{t("overlay_roads")}</p>
      <ul className="mt-1 space-y-0.5">
        {items.map((item) => (
          <li key={item.label} className="flex items-center gap-2">
            <span
              className="inline-block h-0.5 w-4 rounded-full"
              style={{ backgroundColor: item.color }}
            />
            {item.label}
          </li>
        ))}
      </ul>
    </div>
  );
}

export function MapInfoHud({
  legend,
  indicatorMeta = null,
  showRasterLegend = false,
  showRoadLegend = false,
  display,
  viewZoom,
  viewLat,
  cursorLng,
  cursorLat,
  cursorZoom,
}: MapInfoHudProps) {
  const showLeftHud =
    display.showScale ||
    display.showLegend ||
    (showRasterLegend && indicatorMeta != null) ||
    showRoadLegend;

  return (
    <>
      {showLeftHud ? (
        <div className="pointer-events-none absolute bottom-3 left-3 z-10 flex max-w-[220px] flex-col items-start gap-2">
          <MapScaleBar zoom={viewZoom} lat={viewLat} visible={display.showScale} />
          {showRasterLegend && indicatorMeta ? (
            <RasterIndicatorLegend meta={indicatorMeta} visible={display.showLegend} />
          ) : (
            <MapLegend items={legend} visible={display.showLegend} />
          )}
          <RoadClassLegend visible={showRoadLegend && display.showLegend} />
        </div>
      ) : null}

      <MapCoordinateReadout
        lng={cursorLng}
        lat={cursorLat}
        zoom={cursorZoom}
        visible={display.showCoordinates}
      />
    </>
  );
}

type MapCoordinateReadoutProps = {
  lng: number | null;
  lat: number | null;
  zoom: number | null;
  visible: boolean;
};

export function MapCoordinateReadout({
  lng,
  lat,
  zoom,
  visible,
}: MapCoordinateReadoutProps) {
  if (!visible || lng === null || lat === null) {
    return null;
  }

  return (
    <div
      className={cn(
        "pointer-events-none absolute bottom-3 left-1/2 z-10 -translate-x-1/2 rounded-md",
        "border border-border/70 bg-background/90 px-2.5 py-1.5 font-mono text-xs shadow-sm backdrop-blur",
      )}
    >
      <Crosshair className="mr-1.5 inline size-3 text-muted-foreground" />
      {lng.toFixed(5)}, {lat.toFixed(5)}
      {zoom !== null ? (
        <span className="ml-2 text-muted-foreground">z{zoom.toFixed(1)}</span>
      ) : null}
    </div>
  );
}
