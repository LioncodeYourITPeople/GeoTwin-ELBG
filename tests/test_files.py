import pytest

from files.config import GarageSettings, build_garage_web_base_url, build_public_object_url, get_garage_settings
from files.service import garage_is_configured


def test_garage_settings_reads_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GARAGE_BUCKET", "custom-bucket")
    monkeypatch.setenv("GARAGE_ACCESS_KEY", "access")
    monkeypatch.setenv("GARAGE_SECRET_KEY", "secret")
    get_garage_settings.cache_clear()
    settings = GarageSettings()
    assert settings.garage_bucket == "custom-bucket"
    assert settings.is_configured
    get_garage_settings.cache_clear()


def test_garage_is_configured_false_when_incomplete(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GARAGE_ACCESS_KEY", "")
    monkeypatch.setenv("GARAGE_SECRET_KEY", "")
    get_garage_settings.cache_clear()
    settings = GarageSettings()
    assert not garage_is_configured(settings)
    get_garage_settings.cache_clear()


def test_build_public_object_url() -> None:
    settings = GarageSettings(
        garage_web_public_endpoint="http://localhost:3902",
        garage_web_host="geotwin-media.web.garage.localhost",
        garage_bucket="geotwin-media",
    )
    url = build_public_object_url("media/map.png", settings)
    assert url == "http://geotwin-media.web.garage.localhost:3902/media/map.png"


def test_build_garage_web_base_url() -> None:
    settings = GarageSettings(
        garage_web_public_endpoint="http://localhost:3902",
        garage_web_host="geotwin-media.web.garage.localhost",
        garage_bucket="geotwin-media",
    )
    assert build_garage_web_base_url(settings) == (
        "http://geotwin-media.web.garage.localhost:3902/"
    )
