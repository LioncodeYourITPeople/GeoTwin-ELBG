import pytest

from pipelines.nodes.sentinel_openeo.transform_raster import mock_raster_bytes, validate_raster_bytes


def test_mock_raster_validates() -> None:
    data = mock_raster_bytes(value=0.55)
    metadata = validate_raster_bytes(
        data,
        indicator="ndvi",
        pilot_region="nestos",
        expected_bbox=(24.55, 41.05, 24.85, 41.25),
    )
    assert metadata.valid
    assert metadata.stats["mean"] == pytest.approx(0.55, rel=1e-3)


def test_validate_rejects_empty_bytes() -> None:
    metadata = validate_raster_bytes(
        b"not-a-tiff",
        indicator="ndvi",
        pilot_region="nestos",
    )
    assert not metadata.valid
    assert metadata.errors
