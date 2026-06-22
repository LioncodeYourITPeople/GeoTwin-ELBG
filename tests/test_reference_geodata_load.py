from __future__ import annotations

from shapely.geometry import LineString, Point, Polygon


def test_vector_record_geometry_helpers():
    geometry = {
        "type": "LineString",
        "coordinates": [[24.6, 41.1], [24.7, 41.2]],
    }
    geom = LineString(geometry["coordinates"])
    assert geom.length > 0


def test_scorpio_location_record_point():
    longitude = 24.65
    latitude = 41.12
    point = Point(longitude, latitude)
    assert point.x == 24.65


def test_landuse_polygon_mock():
    polygon = Polygon([(24.55, 41.05), (24.85, 41.05), (24.85, 41.25), (24.55, 41.25)])
    assert polygon.area > 0
