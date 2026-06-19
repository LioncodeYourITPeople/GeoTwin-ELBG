from __future__ import annotations

import xml.etree.ElementTree as ET
from typing import Any

from sources.client import create_http_client, get_json, raise_for_response
from sources.config import EurostatSettings, get_eurostat_settings
from sources.eurostat.models import EurostatDataset, EurostatObservation
from sources.exceptions import SourceNotConfiguredError

SOURCE_NAME = "Eurostat"
_PING_DATASET = "nama_10_gdp"
_PING_TIME = "2019"
_SDMX_STRUCTURE_NS = "http://www.sdmx.org/resources/sdmxml/schemas/v2_1/structure"
_SDMX_COMMON_NS = "http://www.sdmx.org/resources/sdmxml/schemas/v2_1/common"
_XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"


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


def _parse_sdmx_dataflows(xml_text: str) -> list[dict[str, Any]]:
    root = ET.fromstring(xml_text)
    dataflows: list[dict[str, Any]] = []
    for elem in root.iter(f"{{{_SDMX_STRUCTURE_NS}}}Dataflow"):
        code = elem.get("id")
        if not code:
            continue

        label: str | None = None
        for name in elem.findall(f"{{{_SDMX_COMMON_NS}}}Name"):
            if name.get(_XML_LANG) == "en":
                label = (name.text or "").strip() or None
                break
        if label is None:
            for name in elem.findall(f"{{{_SDMX_COMMON_NS}}}Name"):
                text = (name.text or "").strip()
                if text:
                    label = text
                    break

        dataflows.append({"id": code, "label": label})
    return dataflows


async def search_datasets(
    query: str,
    *,
    limit: int = 20,
    settings: EurostatSettings | None = None,
) -> list[EurostatDataset]:
    cfg = settings or get_eurostat_settings()
    _require_configured(cfg)

    async with create_http_client(base_url=cfg.sdmx_base_url, timeout=cfg.timeout) as client:
        response = await client.get(
            "/dataflow/ESTAT/all/latest",
            params={"detail": "allstubs"},
        )
        raise_for_response(response, source_name=SOURCE_NAME)
        dataflows = _parse_sdmx_dataflows(response.text)

    datasets: list[EurostatDataset] = []
    query_lower = query.lower()
    for item in dataflows:
        code = item.get("id")
        label = item.get("label")
        if not code:
            continue
        haystack = f"{code} {label or ''}".lower()
        if query_lower in haystack:
            datasets.append(
                EurostatDataset(
                    code=str(code),
                    label=str(label) if label else None,
                ),
            )
        if len(datasets) >= limit:
            break
    return datasets


async def ping_eurostat(settings: EurostatSettings | None = None) -> None:
    cfg = settings or get_eurostat_settings()
    _require_configured(cfg)

    async with create_http_client(base_url=cfg.base_url, timeout=cfg.timeout) as client:
        await get_json(
            client,
            f"/data/{_PING_DATASET}",
            source_name=SOURCE_NAME,
            params={
                "format": "JSON",
                "lang": "EN",
                "time": _PING_TIME,
            },
        )
