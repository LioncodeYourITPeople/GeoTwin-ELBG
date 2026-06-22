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


def test_ndvi_graph_masks_and_composites() -> None:
    bbox = GeoBBox(west=24.55, south=41.05, east=24.85, north=41.25)
    graph = build_ndvi_graph(bbox, composite_days=7)
    nodes = graph.graph
    assert "masked" in nodes
    assert "composite" in nodes
    assert nodes["composite"]["process_id"] == "aggregate_temporal"
