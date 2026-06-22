export type LayerBbox = {
  west: number;
  south: number;
  east: number;
  north: number;
};

export type RasterLayerStats = {
  min?: number;
  max?: number;
  mean?: number;
  std?: number;
  valid_pixel_pct?: number;
  width?: number;
  height?: number;
  bbox?: LayerBbox;
};

export type RasterLayerItem = {
  id: number;
  indicator: string;
  pilot_region: string;
  observed_at: string;
  composite_start: string;
  composite_end: string;
  storage_key: string;
  public_url: string | null;
  crs: string;
  stats: RasterLayerStats;
  source_job_id: string | null;
  created_at: string;
};

export type RasterLayerListResponse = {
  items: RasterLayerItem[];
};

export type RasterLayerBBoxFeature = {
  id: number;
  type: "Feature";
  geometry: GeoJSON.Polygon;
  properties: {
    indicator: string;
    pilotRegion: string;
    publicUrl: string | null;
  };
};
