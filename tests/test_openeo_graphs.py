from sources.openeo.graphs.aerosol import build_aerosol_graph
from sources.openeo.graphs.lst import build_lst_graph
from sources.openeo.graphs.ndvi import build_ndvi_graph
from sources.openeo.graphs.no2 import build_no2_graph
from sources.models import GeoBBox


def test_all_indicator_graphs_include_save_result() -> None:
    bbox = GeoBBox(west=23.15, south=41.50, east=23.40, north=41.65)
    builders = [
        build_ndvi_graph,
        build_no2_graph,
        build_aerosol_graph,
        build_lst_graph,
    ]
    for builder in builders:
        graph = builder(bbox, composite_days=14)
        assert "export" in graph.graph
        assert graph.graph["export"]["process_id"] == "save_result"
        assert graph.graph["export"].get("result") is True


def test_ndvi_graph_masks_and_composites() -> None:
    bbox = GeoBBox(west=24.55, south=41.05, east=24.85, north=41.25)
    graph = build_ndvi_graph(bbox, composite_days=7)
    nodes = graph.graph
    assert "scl_band" in nodes
    assert nodes["scl_band"]["process_id"] == "reduce_dimension"
    assert "scl_cloud" in nodes
    assert nodes["scl_cloud"]["process_id"] == "apply"
    assert "scl_masked" in nodes
    assert "index" in nodes
    assert nodes["index"]["process_id"] == "ndvi"
    assert "composite" in nodes
    assert nodes["composite"]["process_id"] == "reduce_dimension"


def test_no2_and_aerosol_use_cdse_collection_ids() -> None:
    bbox = GeoBBox(west=24.55, south=41.05, east=24.85, north=41.25)
    no2 = build_no2_graph(bbox, composite_days=7).graph["load"]["arguments"]
    aerosol = build_aerosol_graph(bbox, composite_days=7).graph["load"]["arguments"]
    assert no2["id"] == "SENTINEL_5P_L2"
    assert no2["bands"] == ["NO2"]
    assert "max_cloud_cover" not in no2
    assert aerosol["id"] == "SENTINEL3_SYN_L2_AOD"
    assert aerosol["bands"] == ["AOD_550"]
    assert "max_cloud_cover" not in aerosol
