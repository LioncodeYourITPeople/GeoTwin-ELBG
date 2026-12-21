export type MapGeometryKind = "line" | "polygon" | "point";

export type MapLayerItem = {
  id: string;
  title: string;
  kind: "vector_reference" | "vector_points" | "raster_cog";
  group: string;
  pilot_region?: string | null;
  geometry?: MapGeometryKind | null;
  geojson_url?: string;
  tiles_url_template?: string;
};

export type MapLayerListResponse = {
  layer_groups: Array<{
    id: string;
    title: string;
    layers: string[];
  }>;
  items: MapLayerItem[];
  total: number;
};

export type VectorOverlayConfig = {
  layerId: string;
  geometry: MapGeometryKind;
  visible: boolean;
  /** When true and the layer supports it, render a MapLibre heatmap under point circles. */
  heatmap?: boolean;
  /** AQ station symbology / heatmap property (aq_observations only). */
  aqMetric?: "pm25" | "no2" | "pm10" | "o3";
};

export type RasterTileOverlayConfig = {
  layerId: number;
  visible: boolean;
  opacity: number;
  bounds?: [number, number, number, number];
};
