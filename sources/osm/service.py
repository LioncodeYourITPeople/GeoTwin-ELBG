from __future__ import annotations

from typing import Any

from sources.client import (
    create_http_client,
    get_json,
    parse_json_response,
    post_json,
    raise_for_response,
)
from sources.config import OsmSettings, get_http_retry_settings, get_osm_settings
from sources.exceptions import SourceNotConfiguredError
from sources.models import GeoBBox
from sources.osm.models import OsmElement, OsmGeocodeResult, OsmQueryResult
from sources.retry import with_retry

SOURCE_NAME = "OpenStreetMap"


def osm_is_configured(settings: OsmSettings | None = None) -> bool:
    return (settings or get_osm_settings()).is_configured


def _require_configured(settings: OsmSettings) -> None:
    if not settings.is_configured:
        raise SourceNotConfiguredError(
            "OpenStreetMap is not configured (set OSM_OVERPASS_URL and OSM_USER_AGENT)",
        )


def _default_headers(settings: OsmSettings) -> dict[str, str]:
    return {"User-Agent": settings.user_agent}


def _element_from_payload(item: dict[str, Any]) -> OsmElement:
    center = item.get("center") if isinstance(item.get("center"), dict) else {}
    latitude = item.get("lat")
    longitude = item.get("lon")
    if latitude is None:
        latitude = center.get("lat")
    if longitude is None:
        longitude = center.get("lon")

    geometry: list[tuple[float, float]] = []
    raw_geometry = item.get("geometry")
    if isinstance(raw_geometry, list):
        for point in raw_geometry:
            if not isinstance(point, dict):
                continue
            lat = point.get("lat")
            lon = point.get("lon")
            if lat is None or lon is None:
                continue
            geometry.append((float(lon), float(lat)))

    return OsmElement(
        element_type=str(item.get("type") or "unknown"),
        element_id=int(item.get("id") or 0),
        tags={str(k): str(v) for k, v in (item.get("tags") or {}).items()},
        latitude=latitude,
        longitude=longitude,
        nodes=[int(node) for node in item.get("nodes") or [] if node is not None],
        members=[member for member in item.get("members") or [] if isinstance(member, dict)],
        geometry=geometry,
    )


async def overpass_query(
    query: str,
    *,
    settings: OsmSettings | None = None,
) -> OsmQueryResult:
    cfg = settings or get_osm_settings()
    _require_configured(cfg)
    retry = get_http_retry_settings()

    async with create_http_client(timeout=cfg.timeout) as client:
        # Overpass public instances rate-limit aggressively (429).
        async def _overpass_once() -> Any:
            response = await client.post(
                cfg.overpass_url,
                data={"data": query},
                headers=_default_headers(cfg),
            )
            raise_for_response(response, source_name=SOURCE_NAME)
            return parse_json_response(response, source_name=SOURCE_NAME)

        payload = await with_retry(
            _overpass_once,
            max_attempts=max(retry.max_attempts, 8),
            base_delay=max(retry.base_delay, 10.0),
            max_delay=max(retry.max_delay, 120.0),
        )

    elements = [
        _element_from_payload(item)
        for item in payload.get("elements") or []
        if isinstance(item, dict)
    ]
    return OsmQueryResult(elements=elements, remark=payload.get("remark"))


async def fetch_roads_in_bbox(
    bbox: GeoBBox,
    *,
    settings: OsmSettings | None = None,
) -> OsmQueryResult:
    """Fetch highway ways with inline coordinates (`out geom`) for LineString mapping."""
    query = f"""
    [out:json][timeout:90];
    (
      way["highway"~"^(motorway|trunk|primary|secondary|tertiary|unclassified|residential|service|living_street)$"]({bbox.to_overpass_bbox()});
    );
    out geom;
    """
    return await overpass_query(query, settings=settings)


async def fetch_landuse_in_bbox(
    bbox: GeoBBox,
    *,
    settings: OsmSettings | None = None,
) -> OsmQueryResult:
    """Fetch landuse / natural polygons for Corine-proxy reference layers."""
    query = f"""
    [out:json][timeout:120];
    (
      way["landuse"]({bbox.to_overpass_bbox()});
      relation["landuse"]({bbox.to_overpass_bbox()});
      way["natural"~"^(wood|scrub|water|wetland|marsh)$"]({bbox.to_overpass_bbox()});
      relation["natural"~"^(wood|scrub|water|wetland|marsh)$"]({bbox.to_overpass_bbox()});
    );
    out geom;
    """
    return await overpass_query(query, settings=settings)


async def fetch_geometries_in_bbox(
    bbox: GeoBBox,
    *,
    settings: OsmSettings | None = None,
) -> OsmQueryResult:
    """Fetch highway ways and landuse polygons with node coordinates for PostGIS load."""
    query = f"""
    [out:json][timeout:60];
    (
      way["highway"]({bbox.to_overpass_bbox()});
      way["landuse"]({bbox.to_overpass_bbox()});
    );
    out body;
    >;
    out skel qt;
    """
    return await overpass_query(query, settings=settings)


async def fetch_vulnerable_facilities_in_bbox(
    bbox: GeoBBox,
    *,
    settings: OsmSettings | None = None,
) -> OsmQueryResult:
    """Fetch schools, hospitals, and care homes as node/way centers."""
    query = f"""
    [out:json][timeout:60];
    (
      node["amenity"="school"]({bbox.to_overpass_bbox()});
      way["amenity"="school"]({bbox.to_overpass_bbox()});
      node["amenity"="hospital"]({bbox.to_overpass_bbox()});
      way["amenity"="hospital"]({bbox.to_overpass_bbox()});
      node["amenity"="nursing_home"]({bbox.to_overpass_bbox()});
      way["amenity"="nursing_home"]({bbox.to_overpass_bbox()});
      node["social_facility"="nursing_home"]({bbox.to_overpass_bbox()});
    );
    out center tags;
    """
    return await overpass_query(query, settings=settings)


async def geocode(
    query: str,
    *,
    limit: int = 5,
    settings: OsmSettings | None = None,
) -> list[OsmGeocodeResult]:
    cfg = settings or get_osm_settings()
    _require_configured(cfg)

    async with create_http_client(
        base_url=cfg.nominatim_url,
        timeout=cfg.timeout,
        headers=_default_headers(cfg),
    ) as client:
        payload = await get_json(
            client,
            "/search",
            source_name=SOURCE_NAME,
            params={
                "q": query,
                "format": "jsonv2",
                "addressdetails": 1,
                "limit": limit,
            },
        )

    results: list[OsmGeocodeResult] = []
    for item in payload if isinstance(payload, list) else []:
        if not isinstance(item, dict):
            continue
        lat = item.get("lat")
        lon = item.get("lon")
        if lat is None or lon is None:
            continue
        results.append(
            OsmGeocodeResult(
                display_name=str(item.get("display_name") or ""),
                latitude=float(lat),
                longitude=float(lon),
                place_id=item.get("place_id"),
                osm_type=item.get("osm_type"),
                osm_id=item.get("osm_id"),
                boundingbox=[str(v) for v in item.get("boundingbox") or []],
                raw=item,
            ),
        )
    return results


async def reverse_geocode(
    latitude: float,
    longitude: float,
    *,
    settings: OsmSettings | None = None,
) -> OsmGeocodeResult | None:
    cfg = settings or get_osm_settings()
    _require_configured(cfg)

    async with create_http_client(
        base_url=cfg.nominatim_url,
        timeout=cfg.timeout,
        headers=_default_headers(cfg),
    ) as client:
        payload = await get_json(
            client,
            "/reverse",
            source_name=SOURCE_NAME,
            params={
                "lat": latitude,
                "lon": longitude,
                "format": "jsonv2",
            },
        )

    if not isinstance(payload, dict):
        return None
    lat = payload.get("lat")
    lon = payload.get("lon")
    if lat is None or lon is None:
        return None
    return OsmGeocodeResult(
        display_name=str(payload.get("display_name") or ""),
        latitude=float(lat),
        longitude=float(lon),
        place_id=payload.get("place_id"),
        osm_type=payload.get("osm_type"),
        osm_id=payload.get("osm_id"),
        boundingbox=[str(v) for v in payload.get("boundingbox") or []],
        raw=payload,
    )


async def ping_osm(settings: OsmSettings | None = None) -> None:
    await geocode("Nestos Greece", limit=1, settings=settings)
