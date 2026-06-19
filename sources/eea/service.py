from __future__ import annotations

from typing import Any

from sources.client import create_http_client, get_json, post_json
from sources.config import EeaSettings, get_eea_settings
from sources.eea.models import EeaAirQualityStation, EeaQueryResult
from sources.exceptions import SourceNotConfiguredError
from sources.models import GeoBBox

SOURCE_NAME = "EEA"


def eea_is_configured(settings: EeaSettings | None = None) -> bool:
    return (settings or get_eea_settings()).is_configured


def _require_configured(settings: EeaSettings) -> None:
    if not settings.is_configured:
        raise SourceNotConfiguredError("EEA is not configured (set EEA_BASE_URL)")


def _spo_to_station(item: dict[str, Any]) -> EeaAirQualityStation:
    local_id = str(item.get("localid") or item.get("localId") or "")
    station_id = local_id or str(item.get("pk") or "")
    return EeaAirQualityStation(
        station_id=station_id,
        name=local_id or None,
        attributes=item,
    )


async def _resolve_countries(
    client: Any,
    *,
    countries: list[str] | None,
) -> list[str]:
    if countries:
        return countries

    payload = await get_json(client, "/Country", source_name=SOURCE_NAME)
    if not isinstance(payload, list):
        return []

    codes: list[str] = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        code = item.get("countryCode") or item.get("country_code")
        if code:
            codes.append(str(code))
    return codes


async def query_air_quality_stations(
    bbox: GeoBBox,
    *,
    countries: list[str] | None = None,
    limit: int = 100,
    settings: EeaSettings | None = None,
) -> EeaQueryResult:
    del bbox  # The downloads API lists stations by country, not spatial bbox.
    cfg = settings or get_eea_settings()
    _require_configured(cfg)

    async with create_http_client(base_url=cfg.base_url, timeout=cfg.timeout) as client:
        country_codes = await _resolve_countries(client, countries=countries)
        payload = await post_json(
            client,
            "/City/GetCountryCitySpos",
            source_name=SOURCE_NAME,
            json={
                "countries": country_codes,
                "dataset": cfg.default_dataset,
            },
        )

    items = payload if isinstance(payload, list) else []
    stations = [
        _spo_to_station(item)
        for item in items
        if isinstance(item, dict)
    ][:limit]
    return EeaQueryResult(
        stations=stations,
        exceeded_transfer_limit=len(items) > limit,
    )


async def ping_eea(settings: EeaSettings | None = None) -> None:
    cfg = settings or get_eea_settings()
    _require_configured(cfg)

    async with create_http_client(base_url=cfg.base_url, timeout=cfg.timeout) as client:
        await get_json(client, "/Country", source_name=SOURCE_NAME)
