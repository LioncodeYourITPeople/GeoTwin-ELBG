"""Copernicus DEM openEO graph: submit → poll → download → COG → Garage/PostGIS."""

import bonobo

from pipelines.nodes.dem_openeo.extract_dem import extract_dem_jobs
from pipelines.nodes.sentinel_openeo.download_openeo import download_openeo_raster
from pipelines.nodes.sentinel_openeo.load_raster import load_raster_layer
from pipelines.nodes.sentinel_openeo.poll_openeo import poll_openeo_job
from pipelines.nodes.sentinel_openeo.transform_payload import transform_raster_payload


def get_dem_openeo_graph() -> bonobo.Graph:
    return bonobo.Graph(
        extract_dem_jobs,
        poll_openeo_job,
        download_openeo_raster,
        transform_raster_payload,
        load_raster_layer,
    )
