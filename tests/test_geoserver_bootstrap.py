from __future__ import annotations

from pathlib import Path

from catalog.dcat import Distribution, DistributionKind, resolve_distribution_url
from catalog.ogc import load_ogc_registry


REPO_ROOT = Path(__file__).resolve().parents[1]


def test_ogc_layers_yaml_structure():
    registry = load_ogc_registry(REPO_ROOT / "catalog" / "ogc_layers.yaml")
    assert registry.wms_path.startswith("/geoserver/")
    names = {layer.name for layer in registry.layers}
    assert "sentinel_ndvi_nestos" in names


def test_geoserver_bootstrap_style_files_exist():
    styles_dir = REPO_ROOT / "docker" / "geoserver" / "styles"
    expected = [
        "sentinel_ndvi.sld",
        "sentinel_no2.sld",
        "landuse_corine.sld",
        "poi_vulnerability.sld",
    ]
    for filename in expected:
        assert (styles_dir / filename).is_file()


def test_catalog_wms_distribution_url():
    dist = Distribution(
        id="test-wms",
        title="Test WMS",
        format="WMS",
        media_type="image/png",
        kind=DistributionKind.WMS,
        geoserver_layer="nestos_landuse",
    )
    url = resolve_distribution_url(dist)
    assert "/api/open/ogc/wms" in url
    assert "geotwin:nestos_landuse" in url


def test_catalog_wfs_distribution_url():
    dist = Distribution(
        id="test-wfs",
        title="Test WFS",
        format="WFS",
        media_type="application/json",
        kind=DistributionKind.WFS,
        geoserver_layer="poi_vulnerability",
        typename="geotwin:poi_vulnerability",
    )
    url = resolve_distribution_url(dist)
    assert "GetFeature" in url
    assert "poi_vulnerability" in url


def test_geoserver_bootstrap_uses_sld_content_type(monkeypatch):
    from scripts import geoserver_bootstrap

    captured: dict[str, str] = {}

    class FakeResponse:
        status_code = 201
        text = ""

    class FakeClient:
        def get(self, path: str) -> FakeResponse:
            response = FakeResponse()
            response.status_code = 404
            return response

        def request(self, method: str, path: str, *, content: str | None = None, headers=None):
            captured["method"] = method
            captured["path"] = path
            if headers:
                captured["content_type"] = headers.get("Content-Type", "")
            return FakeResponse()

        def close(self) -> None:
            return None

    monkeypatch.setattr(geoserver_bootstrap, "httpx", type("M", (), {"Client": lambda **_: FakeClient()}))
    bootstrap = geoserver_bootstrap.GeoServerBootstrap()
    bootstrap.ensure_style("sentinel_ndvi")
    assert captured["content_type"] == geoserver_bootstrap.SLD_CONTENT_TYPE
    assert "styles?name=sentinel_ndvi" in captured["path"]
