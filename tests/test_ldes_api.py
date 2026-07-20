"""Tests for Linked Data Event Streams (Sentinel / indicators)."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

from catalog.ldes import (
    build_event_stream,
    member_id_from_storage_key,
    members_from_garage_objects,
    members_from_raster_layers,
    parse_timestamp_from_key,
)
from fastapi.testclient import TestClient

from app.main import app


def test_parse_timestamp_from_sidecar_key():
    key = "pipelines/sentinel/sentinel-s2-abc/2025-06-01T12-30-00Z.json"
    parsed = parse_timestamp_from_key(key)
    assert parsed is not None
    assert parsed.year == 2025
    assert parsed.month == 6
    assert parsed.day == 1


def test_member_id_from_storage_key():
    assert (
        member_id_from_storage_key("pipelines/sentinel/foo/bar.json")
        == "pipelines-sentinel-foo-bar"
    )


def test_members_from_garage_objects_skips_non_json():
    objects = [
        SimpleNamespace(
            key="pipelines/sentinel/item/2025-01-01T00-00-00Z.json",
            public_url="http://example/a.json",
        ),
        SimpleNamespace(key="pipelines/sentinel/item/file.tif", public_url=None),
    ]
    members = members_from_garage_objects(objects)
    assert len(members) == 1
    assert members[0].public_url == "http://example/a.json"


def test_build_event_stream_shape():
    members = members_from_garage_objects(
        [
            SimpleNamespace(
                key="pipelines/sentinel/nestos/2025-06-01T00-00-00Z.json",
                public_url="http://garage/x.json",
            ),
        ],
    )
    doc = build_event_stream(
        "sentinel",
        title="Test stream",
        description="desc",
        dataset_id="geotwin-sentinel-stac",
        members=members,
    )
    assert "ldes:EventStream" in doc["@type"]
    assert "tree:Node" in doc["@type"]
    assert doc["geotwin:memberCount"] == 1
    assert doc["tree:member"][0]["@type"] == "tree:Member"
    assert doc["ldes:timestampPath"]["@id"] == "dct:created"


def test_members_from_raster_layers():
    layer = SimpleNamespace(
        id=7,
        indicator="ndvi",
        pilot_region="nestos",
        observed_at=datetime(2025, 6, 1, tzinfo=UTC),
        storage_key="pipelines/sentinel/cog/ndvi/nestos/20250601.tif",
        public_url="http://garage/ndvi.tif",
    )
    members = members_from_raster_layers([layer])
    assert members[0].member_id == "indicator-7"
    assert members[0].extra["geotwin:indicator"] == "ndvi"


def test_ldes_index_api():
    client = TestClient(app)
    response = client.get("/api/open/ldes")
    assert response.status_code == 200
    payload = response.json()
    assert payload["@type"] == "geotwin:LdesIndex"
    assert len(payload["geotwin:stream"]) == 2


def test_ldes_sentinel_empty_when_garage_unavailable(monkeypatch):
    monkeypatch.setattr(
        "app.routers.open_data.garage_is_configured",
        lambda: False,
    )
    client = TestClient(app)
    response = client.get("/api/open/ldes/sentinel")
    assert response.status_code == 200
    payload = response.json()
    assert payload["@type"] == ["ldes:EventStream", "tree:Node"]
    assert payload["geotwin:memberCount"] == 0
    assert payload["tree:member"] == []


def test_ldes_sentinel_with_mocked_objects(monkeypatch):
    monkeypatch.setattr(
        "app.routers.open_data.garage_is_configured",
        lambda: True,
    )
    monkeypatch.setattr(
        "app.routers.open_data.list_objects_by_prefix",
        AsyncMock(
            return_value=[
                SimpleNamespace(
                    key="pipelines/sentinel/item/2025-06-01T00-00-00Z.json",
                    public_url="http://garage/item.json",
                ),
            ],
        ),
    )
    client = TestClient(app)
    response = client.get("/api/open/ldes/sentinel")
    assert response.status_code == 200
    payload = response.json()
    assert payload["geotwin:memberCount"] == 1
    member = payload["tree:member"][0]
    assert member["geotwin:publicUrl"] == "http://garage/item.json"


def test_ldes_sentinel_node_not_found(monkeypatch):
    monkeypatch.setattr(
        "app.routers.open_data.garage_is_configured",
        lambda: True,
    )
    monkeypatch.setattr(
        "app.routers.open_data.list_objects_by_prefix",
        AsyncMock(return_value=[]),
    )
    client = TestClient(app)
    response = client.get("/api/open/ldes/sentinel/nodes/missing")
    assert response.status_code == 404


def test_ldes_indicators_with_mocked_layers(monkeypatch):
    layer = SimpleNamespace(
        id=3,
        indicator="no2",
        pilot_region="sandanski",
        observed_at=datetime(2025, 7, 1, tzinfo=UTC),
        storage_key="pipelines/sentinel/cog/no2/sandanski/20250701.tif",
        public_url="http://garage/no2.tif",
        composite_start=datetime(2025, 6, 24, tzinfo=UTC),
        composite_end=datetime(2025, 7, 1, tzinfo=UTC),
        crs="EPSG:4326",
        stats={},
        source_job_id=None,
        created_at=datetime(2025, 7, 1, tzinfo=UTC),
    )
    monkeypatch.setattr(
        "app.routers.open_data.list_raster_layers",
        AsyncMock(return_value=[layer]),
    )
    client = TestClient(app)
    response = client.get("/api/open/ldes/indicators")
    assert response.status_code == 200
    payload = response.json()
    assert payload["geotwin:datasetId"] == "geotwin-sentinel-indicators"
    assert payload["geotwin:memberCount"] == 1
    assert payload["tree:member"][0]["geotwin:memberId"] == "indicator-3"


def test_catalog_sentinel_distributions_include_ldes():
    client = TestClient(app)
    response = client.get("/api/catalog/datasets/geotwin-sentinel-stac")
    assert response.status_code == 200
    urls = {d["id"]: d["url"] for d in response.json()["distributions"]}
    assert "sentinel-stac-ldes" in urls
    assert urls["sentinel-stac-ldes"].endswith("/api/open/ldes/sentinel")
