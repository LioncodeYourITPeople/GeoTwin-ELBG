/** Pipelines that populate PostGIS / Garage for the map API (see docs/platform/Map-Layers.md). */

export type MapLayerPipelineSpec = {
  graph: string;
  /** Cron schedule in UTC (`cron/schedules.py`). */
  scheduleUtc: string;
  layerKind: "vector_reference" | "vector_entities" | "raster";
  makefileTarget: string;
};

export const MAP_LAYER_PIPELINES: MapLayerPipelineSpec[] = [
  {
    graph: "reference_geodata",
    scheduleUtc: "0 3 * * 0",
    layerKind: "vector_reference",
    makefileTarget: "pipelines.reference-geodata",
  },
  {
    graph: "scorpio_to_postgis",
    scheduleUtc: "30 2 * * *",
    layerKind: "vector_entities",
    makefileTarget: "pipelines.scorpio-sync",
  },
  {
    graph: "sentinel_openeo",
    scheduleUtc: "0 5 * * 1",
    layerKind: "raster",
    makefileTarget: "pipelines.sentinel-openeo",
  },
  {
    graph: "dem_openeo",
    scheduleUtc: "0 5 1 * *",
    layerKind: "raster",
    makefileTarget: "pipelines.dem",
  },
];

export const MAP_LAYER_GRAPH_NAMES = new Set(
  MAP_LAYER_PIPELINES.map((entry) => entry.graph),
);