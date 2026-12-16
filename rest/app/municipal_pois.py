"""Service layer for municipal POI CRUD."""

from __future__ import annotations

from typing import Any

from auth.models import User
from auth.pilot_scope import operator_home_pilot
from broker.exceptions import BrokerError
from broker.extensions import FacilityType
from broker.historization import list_latest_entity_payloads, record_entity_observation
from broker.municipal_poi import (
    MunicipalPoiCsvError,
    MunicipalPoiError,
    build_municipal_poi_entity,
    entity_matches_allowed_pilots,
    is_municipal_managed_entity,
    municipal_poi_summary,
    parse_facility_type,
    parse_municipal_poi_csv,
    resolve_entity_id,
)
from broker.schemas import EntityQuery
from broker.scorpio_location_sync import delete_entity_location, upsert_entity_location
from broker.service import (
    broker_is_configured,
    create_entity,
    delete_entity,
    get_entity,
    query_entities,
    update_entity_attributes,
)
from broker.smart_models import build_point_of_interest, municipal_poi_entity_id
from broker.context import ENTITY_TYPE_POINT_OF_INTEREST
from broker.extensions import DataSource, PilotCase
from broker.ngsi_attrs import ngsi_property_value
from broker.validation import validate_entity_or_raise
from sources.municipal_gis.service import baseline_vulnerability_score
from sources.pilot_regions import PILOT_REGIONS
from sqlalchemy.ext.asyncio import AsyncSession

MUNICIPAL_UI_SOURCE = "municipal-ui"
MUNICIPAL_POI_BROKER_Q = 'dataSource=="municipal"'
_MUNICIPAL_POI_PAGE_SIZE = 100
_MUNICIPAL_POI_MAX_PAGES = 20


async def _fetch_municipal_poi_entities() -> list[dict[str, Any]]:
    """Load dashboard-managed POIs from Scorpio (filter + paginate)."""
    collected: list[dict[str, Any]] = []
    offset = 0
    for _ in range(_MUNICIPAL_POI_MAX_PAGES):
        batch = await query_entities(
            EntityQuery(
                type=ENTITY_TYPE_POINT_OF_INTEREST,
                q=MUNICIPAL_POI_BROKER_Q,
                limit=_MUNICIPAL_POI_PAGE_SIZE,
                offset=offset,
            ),
        )
        if not batch:
            break
        collected.extend(batch)
        if len(batch) < _MUNICIPAL_POI_PAGE_SIZE:
            break
        offset += _MUNICIPAL_POI_PAGE_SIZE

    municipal_from_q = [entity for entity in collected if is_municipal_managed_entity(entity)]
    if municipal_from_q:
        return municipal_from_q

    collected = []

    # Some Scorpio builds ignore `q`; scan POI pages and keep municipal-managed rows.
    offset = 0
    for _ in range(_MUNICIPAL_POI_MAX_PAGES):
        batch = await query_entities(
            EntityQuery(
                type=ENTITY_TYPE_POINT_OF_INTEREST,
                limit=_MUNICIPAL_POI_PAGE_SIZE,
                offset=offset,
            ),
        )
        if not batch:
            break
        collected.extend(entity for entity in batch if is_municipal_managed_entity(entity))
        if len(batch) < _MUNICIPAL_POI_PAGE_SIZE:
            break
        offset += _MUNICIPAL_POI_PAGE_SIZE
    return collected


class MunicipalPoiServiceError(RuntimeError):
    """Broker or persistence failure."""


def _facility_type(raw: str) -> FacilityType:
    return parse_facility_type(raw)


def _home_pilot_scope(user: User) -> tuple[str, ...]:
    return (operator_home_pilot(user),)


def _pilot_for_create(user: User) -> str:
    return operator_home_pilot(user)


async def list_municipal_pois(session: AsyncSession, user: User) -> list[dict[str, Any]]:
    allowed = _home_pilot_scope(user)
    items: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    historized = await list_latest_entity_payloads(
        session,
        entity_type=ENTITY_TYPE_POINT_OF_INTEREST,
        source=MUNICIPAL_UI_SOURCE,
        entity_id_contains=":GeoTwin:municipal:",
        pilot_cases=allowed,
    )
    for entity in historized:
        if not is_municipal_managed_entity(entity):
            continue
        if not entity_matches_allowed_pilots(entity, allowed):
            continue
        summary = municipal_poi_summary(entity)
        seen_ids.add(summary["entity_id"])
        items.append(summary)

    if broker_is_configured():
        try:
            entities = await _fetch_municipal_poi_entities()
        except BrokerError as exc:
            if not items:
                raise MunicipalPoiServiceError(str(exc)) from exc
            entities = []
        for entity in entities:
            entity_id = str(entity.get("id") or "")
            if not entity_id or entity_id in seen_ids:
                continue
            if not is_municipal_managed_entity(entity):
                continue
            if not entity_matches_allowed_pilots(entity, allowed):
                continue
            items.append(municipal_poi_summary(entity))
            seen_ids.add(entity_id)

    items.sort(key=lambda row: (row.get("pilot_case") or "", row.get("name") or ""))
    return items


async def get_municipal_poi(user: User, reference: str) -> dict[str, Any]:
    entity = await _load_mutable_entity(user, reference)
    return municipal_poi_summary(entity)


async def create_municipal_poi(
    session: AsyncSession,
    user: User,
    *,
    name: str,
    facility_type: str,
    longitude: float,
    latitude: float,
) -> dict[str, Any]:
    if not broker_is_configured():
        raise MunicipalPoiServiceError("Scorpio broker integration is disabled")

    pilot = _pilot_for_create(user)
    facility = _facility_type(facility_type)
    entity = build_municipal_poi_entity(
        pilot_case=pilot,
        name=name,
        facility_type=facility,
        longitude=longitude,
        latitude=latitude,
    )
    try:
        await create_entity(entity)
    except BrokerError as exc:
        raise MunicipalPoiServiceError(str(exc)) from exc

    await record_entity_observation(session, entity, source=MUNICIPAL_UI_SOURCE, replace_existing=True)
    await upsert_entity_location(session, entity)
    return municipal_poi_summary(entity)


async def import_municipal_pois_from_csv(
    session: AsyncSession,
    user: User,
    csv_text: str,
) -> dict[str, Any]:
    try:
        parsed_rows = parse_municipal_poi_csv(csv_text)
    except MunicipalPoiCsvError as exc:
        raise MunicipalPoiError(str(exc)) from exc

    rows: list[dict[str, Any]] = []
    created = 0
    failed = 0
    for row in parsed_rows:
        try:
            summary = await create_municipal_poi(
                session,
                user,
                name=row.name,
                facility_type=row.facility_type,
                longitude=row.longitude,
                latitude=row.latitude,
            )
            created += 1
            rows.append(
                {
                    "line": row.line,
                    "name": row.name,
                    "status": "created",
                    "entity_id": summary["entity_id"],
                    "error": None,
                },
            )
        except (MunicipalPoiError, MunicipalPoiServiceError) as exc:
            failed += 1
            rows.append(
                {
                    "line": row.line,
                    "name": row.name,
                    "status": "failed",
                    "entity_id": None,
                    "error": str(exc),
                },
            )
    return {"created": created, "failed": failed, "rows": rows}


async def update_municipal_poi(
    session: AsyncSession,
    user: User,
    reference: str,
    *,
    name: str | None,
    facility_type: str | None,
    longitude: float | None,
    latitude: float | None,
) -> dict[str, Any]:
    entity = await _load_mutable_entity(user, reference)
    summary = municipal_poi_summary(entity)
    pilot = summary.get("pilot_case") or operator_home_pilot(user)
    region = next((r for r in PILOT_REGIONS if r.region_id == pilot), None)
    if region is None:
        raise MunicipalPoiError("Could not resolve pilot region")

    new_name = name if name is not None else summary["name"]
    new_facility = _facility_type(facility_type) if facility_type else None
    current_facility_raw = summary.get("facility_type")
    facility = new_facility or (
        _facility_type(str(current_facility_raw)) if current_facility_raw else FacilityType.SCHOOL
    )
    lon = longitude if longitude is not None else summary.get("longitude")
    lat = latitude if latitude is not None else summary.get("latitude")
    if lon is None or lat is None:
        raise MunicipalPoiError("Location is required")

    from broker.municipal_poi import assert_coordinates_in_pilot

    assert_coordinates_in_pilot(float(lon), float(lat), pilot)

    local_id = str(entity.get("id", "")).rsplit(":", maxsplit=1)[-1]
    updated = build_point_of_interest(
        local_id,
        name=new_name.strip(),
        municipality=region.municipality,
        pilot_case=PilotCase(region.pilot_case.value),
        country_code=region.country_code,
        coordinates=(float(lon), float(lat)),
        category="publicBuilding",
        facility_type=facility,
        vulnerability_score=baseline_vulnerability_score(facility),
        data_source=DataSource.MUNICIPAL,
        municipal_managed=True,
    )
    updated["id"] = entity["id"]
    validate_entity_or_raise(updated)

    attrs = {k: v for k, v in updated.items() if k not in {"id", "type", "@context"}}
    try:
        await update_entity_attributes(str(entity["id"]), attrs, entity_type=ENTITY_TYPE_POINT_OF_INTEREST)
    except BrokerError as exc:
        raise MunicipalPoiServiceError(str(exc)) from exc

    await record_entity_observation(session, updated, source=MUNICIPAL_UI_SOURCE, replace_existing=True)
    await upsert_entity_location(session, updated)
    return municipal_poi_summary(updated)


async def delete_municipal_poi(
    session: AsyncSession,
    user: User,
    reference: str,
) -> str:
    entity = await _load_mutable_entity(user, reference)
    entity_id = str(entity["id"])
    try:
        await delete_entity(entity_id, entity_type=ENTITY_TYPE_POINT_OF_INTEREST)
    except BrokerError as exc:
        raise MunicipalPoiServiceError(str(exc)) from exc
    await delete_entity_location(session, entity_id)
    return entity_id


async def _load_mutable_entity(user: User, reference: str) -> dict[str, Any]:
    if not broker_is_configured():
        raise MunicipalPoiServiceError("Scorpio broker integration is disabled")

    allowed = _home_pilot_scope(user)
    entity_id = reference if reference.startswith("urn:") else None
    if entity_id is None and len(allowed) == 1:
        entity_id = municipal_poi_entity_id(allowed[0], reference)
    elif entity_id is None:
        try:
            entity_id = resolve_entity_id(reference)
        except MunicipalPoiError:
            raise MunicipalPoiError("Provide full entity URN or sign in with a single home pilot") from None

    try:
        entity = await get_entity(entity_id, entity_type=ENTITY_TYPE_POINT_OF_INTEREST)
    except BrokerError as exc:
        raise MunicipalPoiServiceError(str(exc)) from exc

    if not is_municipal_managed_entity(entity):
        raise MunicipalPoiError("Entity is not a municipal-managed point of interest")
    if not entity_matches_allowed_pilots(entity, allowed):
        raise MunicipalPoiError("Point of interest is outside your pilot scope")
    return entity