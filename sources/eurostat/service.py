from __future__ import annotations

from typing import Any

from sources.client import create_http_client, get_json
from sources.config import EurostatSettings, get_eurostat_settings
from sources.eurostat.models import EurostatDataset, EurostatObservation
from sources.exceptions import SourceNotConfiguredError

SOURCE_NAME = "Eurostat"


def eurostat_is_configured(settings: EurostatSettings | None = None) -> bool:
    return (settings or get_eurostat_settings()).is_configured


def _require_configured(settings: EurostatSettings) -> None:
    if not settings.is_configured:
        raise SourceNotConfiguredError("Eurostat is not configured (set EUROSTAT_BASE_URL)")


async def get_dataset(
    dataset_code: str,
    *,
    filters: dict[str, str] | None = None,
    settings: EurostatSettings | None = None,
) -> EurostatObservation:
    cfg = settings or get_eurostat_settings()
    _require_configured(cfg)

    params = {"format": "JSON", "lang": "EN"}
    if filters:
        params.update(filters)

    async with create_http_client(base_url=cfg.base_url, timeout=cfg.timeout) as client:
        payload = await get_json(
            client,
            f"/data/{dataset_code}",
            source_name=SOURCE_NAME,
            params=params,
        )

    return _parse_dataset_payload(dataset_code, payload)


def _parse_dataset_payload(dataset_code: str, payload: Any) -> EurostatObservation:
    if not isinstance(payload, dict):
        return EurostatObservation(dataset=dataset_code, raw={})

    dimensions: dict[str, list[str]] = {}
    dim_ids = payload.get("id") or {}
    dim_sizes = payload.get("size") or {}
    dim_meta = payload.get("dimension") or {}
    for dim_name, size in dim_sizes.items():
        meta = dim_meta.get(dim_name) or {}
        category = meta.get("category") or {}
        labels = category.get("label") or {}
        index = category.get("index") or {}
        ordered = sorted(index.items(), key=lambda item: item[1])
        dimensions[dim_name] = [labels.get(key, key) for key, _ in ordered]
        if not dimensions[dim_name]:
            dimensions[dim_name] = [str(i) for i in range(int(size))]

    values: dict[str, float | int | str | None] = {}
    raw_values = payload.get("value") or {}
    if isinstance(raw_values, dict):
        for key, value in raw_values.items():
            values[str(key)] = value

    return EurostatObservation(
        dataset=dataset_code,
        dimensions=dimensions,
        values=values,
        raw=payload,
    )


async def search_datasets(
    query: str,
    *,
    limit: int = 20,
    settings: EurostatSettings | None = None,
) -> list[EurostatDataset]:
    cfg = settings or get_eurostat_settings()
    _require_configured(cfg)

    async with create_http_client(base_url=cfg.base_url, timeout=cfg.timeout) as client:
        payload = await get_json(
            client,
            "/dataflow/ESTAT/all",
            source_name=SOURCE_NAME,
            params={"format": "JSON", "lang": "EN"},
        )

    datasets: list[EurostatDataset] = []
    query_lower = query.lower()
    for item in _iter_dataflows(payload):
        code = item.get("id") or item.get("code")
        label = item.get("label") or item.get("name")
        if not code:
            continue
        haystack = f"{code} {label or ''}".lower()
        if query_lower in haystack:
            datasets.append(
                EurostatDataset(
                    code=str(code),
                    label=str(label) if label else None,
                    updated=item.get("updated"),
                ),
            )
        if len(datasets) >= limit:
            break
    return datasets


def _iter_dataflows(payload: Any) -> list[dict[str, Any]]:
    if not isinstance(payload, dict):
        return []
    for key in ("dataflows", "dataflow", "data"):
        value = payload.get(key)
        if isinstance(value, list):
            return [item for item in value if isinstance(item, dict)]
        if isinstance(value, dict):
            return [value]
    return []


async def ping_eurostat(settings: EurostatSettings | None = None) -> None:
    cfg = settings or get_eurostat_settings()
    _require_configured(cfg)

    async with create_http_client(base_url=cfg.base_url, timeout=cfg.timeout) as client:
        await get_json(
            client,
            "/dataflow/ESTAT/all",
            source_name=SOURCE_NAME,
            params={"format": "JSON", "lang": "EN", "detail": "referencepartial"},
        )
