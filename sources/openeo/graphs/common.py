"""Shared openEO process graph building blocks."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from sources.models import GeoBBox, TimeRange
from sources.openeo.models import OpenEoProcessGraph


def default_time_range(*, composite_days: int) -> TimeRange:
    end = datetime.now(UTC)
    start = end - timedelta(days=composite_days)
    return TimeRange(start=start, end=end)


def spatial_extent(bbox: GeoBBox) -> dict[str, float]:
    return {
        "west": bbox.west,
        "south": bbox.south,
        "east": bbox.east,
        "north": bbox.north,
    }


def temporal_extent(time_range: TimeRange) -> list[str]:
    start = time_range.start.date().isoformat()
    end = time_range.end.date().isoformat()
    return [start, end]


def load_collection_node(
    node_id: str,
    *,
    collection_id: str,
    bbox: GeoBBox,
    time_range: TimeRange,
    bands: list[str],
    max_cloud_cover: float | None = None,
) -> dict[str, Any]:
    arguments: dict[str, Any] = {
        "id": collection_id,
        "spatial_extent": spatial_extent(bbox),
        "temporal_extent": temporal_extent(time_range),
        "bands": bands,
    }
    if max_cloud_cover is not None:
        arguments["max_cloud_cover"] = max_cloud_cover
    return {
        node_id: {
            "process_id": "load_collection",
            "arguments": arguments,
        },
    }


def mask_scl_nodes(
    *,
    data_node: str,
    spectral_bands: list[str],
    clear_values: list[int] | tuple[int, ...] | None = None,
    prefix: str = "scl",
) -> tuple[dict[str, Any], str]:
    """Build a CDSE-valid SCL clear-sky mask subgraph.

    Cloudy / invalid SCL pixels are nulled on ``data_node``, then SCL is dropped
    so only ``spectral_bands`` remain. Returns ``(nodes, output_node_id)``.

    Clear classes default to vegetation (4), not vegetated (5), water (6),
    unclassified (7). Snow (11) is treated as invalid for moisture/flood indices.

    CDSE dry-run fails on cube-level ``or`` of ``apply(eq)`` results
    (``Datatype unknown``). Instead: reduce SCL to a scalar band, then a single
    ``apply(array_contains)`` for clear classes.
    """
    from sources.openeo.collections import S2_BAND_SCL, S2_SCL_CLEAR_VALUES

    kept = tuple(int(v) for v in (clear_values if clear_values is not None else S2_SCL_CLEAR_VALUES))
    if not kept:
        raise ValueError("clear_values must not be empty")

    nodes: dict[str, Any] = {}
    scl_band = f"{prefix}_band"
    cloud_id = f"{prefix}_cloud"
    masked_id = f"{prefix}_masked"
    spectral_id = f"{prefix}_spectral"

    # Drop bands dimension; keep boolean logic inside one apply callback.
    # Cube-level ``or`` / ``not`` fail CDSE dry-run with ``Datatype unknown``.
    nodes.update(band_node(scl_band, data_node=data_node, band=S2_BAND_SCL))
    nodes[cloud_id] = {
        "process_id": "apply",
        "arguments": {
            "data": {"from_node": scl_band},
            "process": {
                "process_graph": {
                    "in_clear": {
                        "process_id": "array_contains",
                        "arguments": {
                            "data": list(kept),
                            "value": {"from_parameter": "x"},
                        },
                    },
                    "is_cloud": {
                        "process_id": "not",
                        "arguments": {"x": {"from_node": "in_clear"}},
                        "result": True,
                    },
                },
            },
        },
    }
    nodes[masked_id] = {
        "process_id": "mask",
        "arguments": {
            "data": {"from_node": data_node},
            "mask": {"from_node": cloud_id},
        },
    }
    nodes.update(
        filter_bands_node(spectral_id, data_node=masked_id, bands=list(spectral_bands)),
    )
    return nodes, spectral_id


def mask_scl_node(
    node_id: str,
    *,
    data_node: str,
    scl_node: str,
    clear_values: list[int],
) -> dict[str, Any]:
    """Deprecated single-node helper — prefer :func:`mask_scl_nodes`.

    Kept for import compatibility; builds an incomplete mask argument and should
    not be used in new graphs.
    """
    del node_id, data_node, scl_node, clear_values
    raise RuntimeError(
        "mask_scl_node is deprecated; use mask_scl_nodes() for CDSE-valid SCL masking",
    )


def _callback_reducer(process_id: str) -> dict[str, Any]:
    """openEO callback process graph for reduce_dimension / aggregate reducers."""
    return {
        "process_graph": {
            f"{process_id}1": {
                "process_id": process_id,
                "arguments": {"data": {"from_parameter": "data"}},
                "result": True,
            },
        },
    }


def reduce_temporal_node(
    node_id: str,
    *,
    data_node: str,
    reducer: str = "median",
    dimension: str = "t",
) -> dict[str, Any]:
    """Collapse the temporal dimension (CDSE uses ``t``)."""
    return {
        node_id: {
            "process_id": "reduce_dimension",
            "arguments": {
                "data": {"from_node": data_node},
                "dimension": dimension,
                "reducer": _callback_reducer(reducer),
            },
        },
    }


def aggregate_temporal_node(
    node_id: str,
    *,
    data_node: str,
    reducer: str,
) -> dict[str, Any]:
    """Backward-compatible alias — CDSE expects ``reduce_dimension`` over ``t``."""
    return reduce_temporal_node(node_id, data_node=data_node, reducer=reducer)


def band_node(
    node_id: str,
    *,
    data_node: str,
    band: str,
) -> dict[str, Any]:
    """Select a single band label (openEO ``.band()`` equivalent)."""
    return {
        node_id: {
            "process_id": "reduce_dimension",
            "arguments": {
                "data": {"from_node": data_node},
                "dimension": "bands",
                "reducer": {
                    "process_graph": {
                        "arrayelement1": {
                            "process_id": "array_element",
                            "arguments": {
                                "data": {"from_parameter": "data"},
                                "label": band,
                            },
                            "result": True,
                        },
                    },
                },
            },
        },
    }


def ndvi_node(
    node_id: str,
    *,
    data_node: str,
    nir: str = "B08",
    red: str = "B04",
) -> dict[str, Any]:
    return {
        node_id: {
            "process_id": "ndvi",
            "arguments": {
                "data": {"from_node": data_node},
                "nir": nir,
                "red": red,
            },
        },
    }


def normalized_difference_node(
    node_id: str,
    *,
    x_node: str,
    y_node: str,
) -> dict[str, Any]:
    return {
        node_id: {
            "process_id": "normalized_difference",
            "arguments": {
                "x": {"from_node": x_node},
                "y": {"from_node": y_node},
            },
        },
    }


def apply_formula_node(
    node_id: str,
    *,
    data_node: str,
    formula: str,
) -> dict[str, Any]:
    """Deprecated helper kept for callers; prefer ``ndvi_node`` / band math."""
    return {
        node_id: {
            "process_id": "apply",
            "arguments": {
                "data": {"from_node": data_node},
                "process": "formula",
                "formula": formula,
            },
        },
    }


def save_result_node(
    node_id: str,
    *,
    data_node: str,
    format: str = "GTiff",
    options: dict[str, Any] | None = None,
) -> dict[str, Any]:
    opts: dict[str, Any] = {
        "tiled": True,
        "compress": "deflate",
    }
    if options:
        opts.update(options)
    return {
        node_id: {
            "process_id": "save_result",
            "arguments": {
                "data": {"from_node": data_node},
                "format": format,
                "options": opts,
            },
            # openEO requires exactly one result node in the process graph.
            "result": True,
        },
    }


def export_ard_node(node_id: str, *, data_node: str) -> dict[str, Any]:
    """COG-friendly GeoTIFF export (overviews may be added in pipeline post-step)."""
    return save_result_node(node_id, data_node=data_node)


def resample_spatial_node(
    node_id: str,
    *,
    data_node: str,
    crs: str,
    resolution_m: int,
    method: str = "bilinear",
) -> dict[str, Any]:
    return {
        node_id: {
            "process_id": "resample_spatial",
            "arguments": {
                "data": {"from_node": data_node},
                "projection": crs,
                "resolution": [float(resolution_m), float(resolution_m)],
                "method": method,
            },
        },
    }


def sar_backscatter_node(
    node_id: str,
    *,
    data_node: str,
    coefficient: str = "sigma0-ellipsoid",
    elevation_model: str = "COPERNICUS_30",
    noise_removal: bool = True,
) -> dict[str, Any]:
    """Apply immediately after ``load_collection`` on SENTINEL1_GRD.

    CDSE Orfeo ``sar_backscatter`` performs thermal-noise removal (when enabled),
    σ⁰ calibration, and DEM terrain correction. Speckle filters such as Refined
    Lee are not a predefined CDSE process; temporal median compositing is used
    instead.
    """
    return {
        node_id: {
            "process_id": "sar_backscatter",
            "arguments": {
                "data": {"from_node": data_node},
                "coefficient": coefficient,
                "elevation_model": elevation_model,
                "noise_removal": bool(noise_removal),
            },
        },
    }


def filter_bands_node(
    node_id: str,
    *,
    data_node: str,
    bands: list[str],
) -> dict[str, Any]:
    return {
        node_id: {
            "process_id": "filter_bands",
            "arguments": {
                "data": {"from_node": data_node},
                "bands": bands,
            },
        },
    }


def merge_graph(*parts: dict[str, Any]) -> dict[str, Any]:
    graph: dict[str, Any] = {}
    for part in parts:
        graph.update(part)
    return graph


def build_graph(nodes: dict[str, Any]) -> OpenEoProcessGraph:
    return OpenEoProcessGraph(graph=nodes)
