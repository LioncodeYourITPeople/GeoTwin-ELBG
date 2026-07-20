"""Linked Data Event Streams (LDES) for Sentinel / Copernicus feeds.

Minimal TREE-fragmented JSON-LD over existing Garage STAC sidecars and
PostGIS indicator rasters — no triple store.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from urllib.parse import quote

from catalog.dcat import CatalogSettings, get_catalog_settings

LDES_NS = "https://w3id.org/ldes#"
TREE_NS = "https://w3id.org/tree#"

LDES_CONTEXT: dict[str, Any] = {
    "ldes": LDES_NS,
    "tree": TREE_NS,
    "dct": "http://purl.org/dc/terms/",
    "xsd": "http://www.w3.org/2001/XMLSchema#",
    "geotwin": "https://geotwin.local/vocab/",
}

DATASET_SENTINEL_STAC = "geotwin-sentinel-stac"
DATASET_SENTINEL_INDICATORS = "geotwin-sentinel-indicators"
PREFIX_SENTINEL_STAC = "pipelines/sentinel"
PREFIX_SENTINEL_COG = "pipelines/sentinel/cog"

_TIMESTAMP_RE = re.compile(
    r"(?P<ts>\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}(?:\.\d+)?(?:[+-]\d{2}-\d{2}|Z)?)"
    r"(?:\.json)?$",
)


@dataclass(frozen=True, slots=True)
class LdesMember:
    """One temporal event in an LDES view."""

    member_id: str
    created: datetime | None
    is_version_of: str
    title: str
    storage_key: str | None = None
    public_url: str | None = None
    extra: dict[str, Any] | None = None


def _base_url(settings: CatalogSettings | None = None) -> str:
    return (settings or get_catalog_settings()).api_public_url.rstrip("/")


def stream_iri(stream_id: str, *, settings: CatalogSettings | None = None) -> str:
    return f"{_base_url(settings)}/api/open/ldes/{stream_id}"


def node_iri(
    stream_id: str,
    member_id: str,
    *,
    settings: CatalogSettings | None = None,
) -> str:
    return f"{stream_iri(stream_id, settings=settings)}/nodes/{quote(member_id, safe='')}"


def dataset_iri(dataset_id: str) -> str:
    return f"https://geotwin.local/datasets/{dataset_id}"


def member_id_from_storage_key(key: str) -> str:
    """Stable member id from a Garage object key."""
    slug = key.strip("/").replace("/", "-")
    if slug.endswith(".json"):
        slug = slug[: -len(".json")]
    elif slug.endswith(".tif"):
        slug = slug[: -len(".tif")]
    return slug


def parse_timestamp_from_key(key: str) -> datetime | None:
    """Best-effort parse of sidecar keys like ``.../2025-06-01T12-00-00Z.json``."""
    match = _TIMESTAMP_RE.search(key)
    if not match:
        return None
    raw = match.group("ts")
    # Sidecar writer replaces ':' with '-' in ISO timestamps.
    candidate = raw
    if "T" in candidate:
        date_part, time_part = candidate.split("T", 1)
        # Restore HH-MM-SS → HH:MM:SS (first two hyphens in time)
        parts = time_part.split("-")
        if len(parts) >= 3 and parts[0].isdigit() and parts[1].isdigit():
            restored = f"{parts[0]}:{parts[1]}:{'-'.join(parts[2:])}"
            candidate = f"{date_part}T{restored}"
    try:
        return datetime.fromisoformat(candidate.replace("Z", "+00:00"))
    except ValueError:
        return None


def list_available_streams(*, settings: CatalogSettings | None = None) -> dict[str, Any]:
    """Index of published LDES views."""
    cfg = settings or get_catalog_settings()
    return {
        "@context": LDES_CONTEXT,
        "@type": "geotwin:LdesIndex",
        "dct:title": "GeoTwin Linked Data Event Streams",
        "dct:description": (
            "TREE-fragmented LDES views over Sentinel STAC sidecars and "
            "openEO indicator rasters."
        ),
        "geotwin:stream": [
            {
                "@id": stream_iri("sentinel", settings=cfg),
                "dct:title": "Sentinel STAC catalog events",
                "geotwin:datasetId": DATASET_SENTINEL_STAC,
                "geotwin:backingStore": "garage",
                "geotwin:storagePrefix": PREFIX_SENTINEL_STAC,
            },
            {
                "@id": stream_iri("indicators", settings=cfg),
                "dct:title": "Sentinel environmental indicator rasters",
                "geotwin:datasetId": DATASET_SENTINEL_INDICATORS,
                "geotwin:backingStore": "postgis",
                "geotwin:storagePrefix": PREFIX_SENTINEL_COG,
            },
        ],
    }


def _member_node(
    stream_id: str,
    member: LdesMember,
    *,
    settings: CatalogSettings | None = None,
) -> dict[str, Any]:
    node: dict[str, Any] = {
        "@id": node_iri(stream_id, member.member_id, settings=settings),
        "@type": "tree:Member",
        "dct:title": member.title,
        "dct:isVersionOf": {"@id": member.is_version_of},
        "geotwin:memberId": member.member_id,
    }
    if member.created is not None:
        node["dct:created"] = {
            "@type": "xsd:dateTime",
            "@value": member.created.isoformat(),
        }
    if member.storage_key:
        node["geotwin:storageKey"] = member.storage_key
    if member.public_url:
        node["geotwin:publicUrl"] = member.public_url
    if member.extra:
        for key, value in member.extra.items():
            node[key] = value
    return node


def build_event_stream(
    stream_id: str,
    *,
    title: str,
    description: str,
    dataset_id: str,
    members: list[LdesMember],
    settings: CatalogSettings | None = None,
    after: datetime | None = None,
    remaining: bool = False,
) -> dict[str, Any]:
    """Build an ``ldes:EventStream`` / ``tree:Node`` view document."""
    cfg = settings or get_catalog_settings()
    stream_id_url = stream_iri(stream_id, settings=cfg)
    sorted_members = sorted(
        members,
        key=lambda m: m.created or datetime.min,
        reverse=True,
    )
    if after is not None:
        sorted_members = [
            m for m in sorted_members if m.created is not None and m.created > after
        ]

    payload: dict[str, Any] = {
        "@context": LDES_CONTEXT,
        "@id": stream_id_url,
        "@type": ["ldes:EventStream", "tree:Node"],
        "dct:title": title,
        "dct:description": description,
        "dct:isPartOf": {"@id": dataset_iri(dataset_id)},
        "ldes:timestampPath": {"@id": "dct:created"},
        "ldes:versionOfPath": {"@id": "dct:isVersionOf"},
        "tree:viewDescription": {
            "@type": "tree:ViewDescription",
            "dct:title": f"{title} (chronological)",
        },
        "tree:member": [
            _member_node(stream_id, member, settings=cfg) for member in sorted_members
        ],
        "geotwin:memberCount": len(sorted_members),
        "geotwin:datasetId": dataset_id,
    }

    relations: list[dict[str, Any]] = []
    if after is not None:
        relations.append(
            {
                "@type": "tree:GreaterThanRelation",
                "tree:path": {"@id": "dct:created"},
                "tree:value": {
                    "@type": "xsd:dateTime",
                    "@value": after.isoformat(),
                },
                "tree:node": {"@id": stream_id_url},
            },
        )
    if remaining and sorted_members:
        oldest = min(
            (m.created for m in sorted_members if m.created is not None),
            default=None,
        )
        if oldest is not None:
            relations.append(
                {
                    "@type": "tree:LessThanOrEqualToRelation",
                    "tree:path": {"@id": "dct:created"},
                    "tree:value": {
                        "@type": "xsd:dateTime",
                        "@value": oldest.isoformat(),
                    },
                    "tree:node": {
                        "@id": f"{stream_id_url}?before={quote(oldest.isoformat())}",
                    },
                },
            )
    if relations:
        payload["tree:relation"] = relations
    return payload


def build_member_document(
    stream_id: str,
    member: LdesMember,
    *,
    settings: CatalogSettings | None = None,
) -> dict[str, Any]:
    """Single TREE member node document."""
    cfg = settings or get_catalog_settings()
    node = _member_node(stream_id, member, settings=cfg)
    return {
        "@context": LDES_CONTEXT,
        **node,
        "tree:view": {"@id": stream_iri(stream_id, settings=cfg)},
    }


def members_from_garage_objects(
    objects: list[Any],
    *,
    dataset_id: str = DATASET_SENTINEL_STAC,
    json_only: bool = True,
) -> list[LdesMember]:
    """Map Garage ``StoredObjectMetadata``-like objects to LDES members."""
    members: list[LdesMember] = []
    for obj in objects:
        key = getattr(obj, "key", None) or (obj.get("key") if isinstance(obj, dict) else None)
        if not key:
            continue
        if json_only and not str(key).endswith(".json"):
            continue
        public_url = getattr(obj, "public_url", None)
        if public_url is None and isinstance(obj, dict):
            public_url = obj.get("public_url")
        created = parse_timestamp_from_key(str(key))
        member_id = member_id_from_storage_key(str(key))
        members.append(
            LdesMember(
                member_id=member_id,
                created=created,
                is_version_of=dataset_iri(dataset_id),
                title=f"STAC sidecar {member_id}",
                storage_key=str(key),
                public_url=public_url,
            ),
        )
    return members


def members_from_raster_layers(
    layers: list[Any],
    *,
    dataset_id: str = DATASET_SENTINEL_INDICATORS,
) -> list[LdesMember]:
    """Map ``EnvironmentalRasterLayer`` rows to LDES members."""
    members: list[LdesMember] = []
    for layer in layers:
        layer_id = getattr(layer, "id")
        indicator = getattr(layer, "indicator")
        pilot = getattr(layer, "pilot_region")
        observed_at = getattr(layer, "observed_at")
        storage_key = getattr(layer, "storage_key", None)
        public_url = getattr(layer, "public_url", None)
        member_id = f"indicator-{layer_id}"
        members.append(
            LdesMember(
                member_id=member_id,
                created=observed_at,
                is_version_of=dataset_iri(dataset_id),
                title=f"{indicator} / {pilot} @ {observed_at.isoformat()}",
                storage_key=storage_key,
                public_url=public_url,
                extra={
                    "geotwin:indicator": indicator,
                    "geotwin:pilotRegion": pilot,
                    "geotwin:layerId": layer_id,
                    "geotwin:layerApi": (
                        f"{_base_url()}/api/open/layers"
                    ),
                },
            ),
        )
    return members
