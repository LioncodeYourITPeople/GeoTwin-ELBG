import type { StyleSpecification } from "maplibre-gl";

export type BasemapPreset = {
  id: string;
  label: string;
  style: string | StyleSpecification;
  description: string;
};

export const BASEMAP_PRESETS: BasemapPreset[] = [
  {
    id: "positron",
    label: "Light",
    style: "https://basemaps.cartocdn.com/gl/positron-gl-style/style.json",
    description: "Minimal light basemap",
  },
  {
    id: "dark",
    label: "Dark",
    style: "https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json",
    description: "Dark basemap for contrast",
  },
  {
    id: "voyager",
    label: "Streets",
    style: "https://basemaps.cartocdn.com/gl/voyager-gl-style/style.json",
    description: "Detailed street map",
  },
  {
    id: "osm",
    label: "OpenStreetMap",
    style: {
      version: 8,
      sources: {
        osm: {
          type: "raster",
          tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
          tileSize: 256,
          attribution: "© OpenStreetMap contributors",
        },
      },
      layers: [
        {
          id: "osm",
          type: "raster",
          source: "osm",
        },
      ],
    },
    description: "Standard OSM tiles",
  },
];

export type MapDisplaySettings = {
  basemapId: string;
  showFootprints: boolean;
  showFootprintFill: boolean;
  showFootprintLines: boolean;
  footprintFillOpacity: number;
  footprintLineWidth: number;
  showLegend: boolean;
  showCoordinates: boolean;
  showScale: boolean;
  showLayerInfo: boolean;
  showHoverInfo: boolean;
};

export const DEFAULT_MAP_DISPLAY: MapDisplaySettings = {
  basemapId: "positron",
  showFootprints: true,
  showFootprintFill: true,
  showFootprintLines: true,
  footprintFillOpacity: 0.22,
  footprintLineWidth: 1.5,
  showLegend: true,
  showCoordinates: true,
  showScale: true,
  showLayerInfo: true,
  showHoverInfo: true,
};

export function getBasemapPreset(id: string): BasemapPreset {
  return (
    BASEMAP_PRESETS.find((preset) => preset.id === id) ?? BASEMAP_PRESETS[0]
  );
}

export function getBasemapStyle(id: string): string | StyleSpecification {
  return getBasemapPreset(id).style;
}
