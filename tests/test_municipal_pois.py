"""Tests for municipal PointOfInterest CRUD."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from auth.keycloak_roles import ROLE_ADMIN, ROLE_MUNICIPAL_EMPLOYEE
from auth.models import User
from broker.extensions import DataSource, FacilityType
from broker.municipal_poi import (
    MunicipalPoiCsvError,
    assert_coordinates_in_pilot,
    assert_user_pilot,
    build_municipal_poi_entity,
    entity_matches_allowed_pilots,
    is_municipal_managed_entity,
    municipal_poi_summary,
    format_municipal_pois_csv,
    parse_municipal_poi_csv,
    pilot_case_from_entity,
)
from broker.smart_models import is_municipal_poi_entity_id
from app.dependencies.database import get_async_session
from app.dependencies.roles import RequireOperator
from app.main import app

NESTOS_LON, NESTOS_LAT = 24.7, 41.13
SANDANSKI_LON, SANDANSKI_LAT = 23.25, 41.55
OUTSIDE_LON, OUTSIDE_LAT = 22.0, 41.0


def _user(
    *roles: str,
    pilot_case: str | None = None,
) -> User:
    claims: dict[str, object] = {}
    if pilot_case:
        claims["pilotCase"] = pilot_case
    return User(
        sub="test-user",
        username="demo",
        roles=frozenset(roles),
        claims=claims,
    )


def test_format_municipal_pois_csv_round_trips_through_parser() -> None:
    summaries = [
        {
            "name": "Alpha",
            "facility_type": "school",
            "longitude": 24.7,
            "latitude": 41.13,
        },
    ]
    csv_text = format_municipal_pois_csv(summaries)
    rows = parse_municipal_poi_csv(csv_text)
    assert rows[0].name == "Alpha"
    assert rows[0].facility_type == "school"


def test_export_municipal_pois_csv_endpoint() -> None:
    user = _user(ROLE_MUNICIPAL_EMPLOYEE, pilot_case="nestos")

    def override_user() -> User:
        return user

    app.dependency_overrides[RequireOperator] = override_user
    app.dependency_overrides[get_async_session] = _mock_session
    try:
        entity = build_municipal_poi_entity(
            pilot_case="nestos",
            name="Export me",
            facility_type=FacilityType.PARK,
            longitude=NESTOS_LON,
            latitude=NESTOS_LAT,
            local_id="export-1",
        )
        with patch(
            "app.routers.municipal_pois.list_municipal_pois",
            AsyncMock(return_value=[municipal_poi_summary(entity)]),
        ):
            client = TestClient(app)
            response = client.get("/api/municipal/pois/export")
        assert response.status_code == 200
        assert "text/csv" in response.headers["content-type"]
        assert "Export me" in response.text
        assert "park" in response.text
    finally:
        app.dependency_overrides.clear()


def test_parse_municipal_poi_csv_accepts_header_aliases() -> None:
    csv_text = "facility name,type,lon,lat\nAlpha school,school,24.7,41.13\n"
    rows = parse_municipal_poi_csv(csv_text)
    assert len(rows) == 1
    assert rows[0].name == "Alpha school"
    assert rows[0].facility_type == "school"
    assert rows[0].line == 2


def test_parse_municipal_poi_csv_rejects_missing_columns() -> None:
    with pytest.raises(MunicipalPoiCsvError, match="must include columns"):
        parse_municipal_poi_csv("name,longitude,latitude\nx,1,2\n")


def test_parse_municipal_poi_csv_rejects_invalid_facility_type() -> None:
    csv_text = "name,facility_type,longitude,latitude\nBad,chapel,24.7,41.13\n"
    with pytest.raises(MunicipalPoiCsvError, match="invalid facility_type") as exc:
        parse_municipal_poi_csv(csv_text)
    assert "school" in str(exc.value)
    assert "hospital" in str(exc.value)


def test_parse_municipal_poi_csv_skips_comment_rows() -> None:
    csv_text = (
        "name,facility_type,longitude,latitude\n"
        "# notes only,school,24.7,41.13\n"
        "Real school,school,24.7,41.13\n"
    )
    rows = parse_municipal_poi_csv(csv_text)
    assert len(rows) == 1
    assert rows[0].name == "Real school"


def test_municipal_poi_entity_id_uses_geotwin_municipal_prefix() -> None:
    entity = build_municipal_poi_entity(
        pilot_case="nestos",
        name="Demo school",
        facility_type=FacilityType.SCHOOL,
        longitude=NESTOS_LON,
        latitude=NESTOS_LAT,
        local_id="abc-123",
    )
    entity_id = str(entity["id"])
    assert is_municipal_poi_entity_id(entity_id)
    assert ":GeoTwin:municipal:nestos:abc-123" in entity_id
    assert entity["dataSource"]["value"] == DataSource.MUNICIPAL.value


def test_bbox_rejection_outside_pilot() -> None:
    with pytest.raises(ValueError, match="outside"):
        assert_coordinates_in_pilot(OUTSIDE_LON, OUTSIDE_LAT, "nestos")


def test_municipal_user_cannot_target_peer_pilot() -> None:
    user = _user(ROLE_MUNICIPAL_EMPLOYEE, pilot_case="nestos")
    with pytest.raises(ValueError, match="not in your scope"):
        assert_user_pilot(user, "sandanski")


def test_pilot_case_from_municipal_urn_when_attrs_omitted() -> None:
    entity = {
        "id": "urn:ngsi-ld:PointOfInterest:GeoTwin:municipal:nestos:abc-123",
        "type": "PointOfInterest",
    }
    assert pilot_case_from_entity(entity) == "nestos"
    assert entity_matches_allowed_pilots(entity, ("nestos",))
    summary = municipal_poi_summary(
        {**entity, "name": {"type": "Property", "value": "School A"}},
    )
    assert summary["pilot_case"] == "nestos"
    assert summary["name"] == "School A"


def test_is_municipal_managed_rejects_pipeline_poi_without_marker() -> None:
    entity = {
        "id": "urn:ngsi-ld:PointOfInterest:GeoTwin:local:eea-station-1",
        "type": "PointOfInterest",
        "dataSource": {"type": "Property", "value": "eea"},
    }
    assert is_municipal_managed_entity(entity) is False


async def _mock_session():
    session = AsyncMock()
    yield session


def test_import_municipal_pois_from_csv_service_counts_rows() -> None:
    import asyncio

    from app.municipal_pois import import_municipal_pois_from_csv, MunicipalPoiServiceError

    user = _user(ROLE_MUNICIPAL_EMPLOYEE, pilot_case="nestos")
    csv_body = "name,facility_type,longitude,latitude\nA,school,24.7,41.13\nB,hospital,24.71,41.14\n"
    summary = municipal_poi_summary(
        build_municipal_poi_entity(
            pilot_case="nestos",
            name="A",
            facility_type=FacilityType.SCHOOL,
            longitude=NESTOS_LON,
            latitude=NESTOS_LAT,
            local_id="bulk-a",
        ),
    )

    async def _run() -> dict:
        session = AsyncMock()
        with (
            patch("app.municipal_pois.broker_is_configured", return_value=True),
            patch("app.municipal_pois.create_entity", AsyncMock(return_value=None)),
            patch(
                "app.municipal_pois.create_municipal_poi",
                AsyncMock(side_effect=[summary, MunicipalPoiServiceError("broker unavailable")]),
            ),
        ):
            return await import_municipal_pois_from_csv(session, user, csv_body)

    result = asyncio.run(_run())
    assert result["created"] == 1
    assert result["failed"] == 1


def test_import_municipal_pois_csv_endpoint() -> None:
    user = _user(ROLE_MUNICIPAL_EMPLOYEE, pilot_case="nestos")
    csv_body = "name,facility_type,longitude,latitude\nImport school,school,24.7,41.13\n"

    def override_user() -> User:
        return user

    app.dependency_overrides[RequireOperator] = override_user
    app.dependency_overrides[get_async_session] = _mock_session
    try:
        summary = municipal_poi_summary(
            build_municipal_poi_entity(
                pilot_case="nestos",
                name="Import school",
                facility_type=FacilityType.SCHOOL,
                longitude=NESTOS_LON,
                latitude=NESTOS_LAT,
            ),
        )
        with patch(
            "app.routers.municipal_pois.import_municipal_pois_from_csv",
            AsyncMock(
                return_value={
                    "created": 1,
                    "failed": 0,
                    "rows": [
                        {
                            "line": 2,
                            "name": "Import school",
                            "status": "created",
                            "entity_id": summary["entity_id"],
                            "error": None,
                        },
                    ],
                },
            ),
        ):
            client = TestClient(app)
            response = client.post(
                "/api/municipal/pois/import",
                files={"file": ("facilities.csv", csv_body, "text/csv")},
            )
        assert response.status_code == 200
        payload = response.json()
        assert payload["created"] == 1
        assert payload["failed"] == 0
    finally:
        app.dependency_overrides.clear()


def test_get_municipal_pois_uses_historization_payloads() -> None:
    user = _user(ROLE_MUNICIPAL_EMPLOYEE, pilot_case="nestos")
    entity = build_municipal_poi_entity(
        pilot_case="nestos",
        name="Listed school",
        facility_type=FacilityType.SCHOOL,
        longitude=NESTOS_LON,
        latitude=NESTOS_LAT,
        local_id="list-test-1",
    )

    def override_user() -> User:
        return user

    app.dependency_overrides[RequireOperator] = override_user
    app.dependency_overrides[get_async_session] = _mock_session
    try:
        with (
            patch(
                "app.municipal_pois.list_latest_entity_payloads",
                AsyncMock(return_value=[entity]),
            ),
            patch("app.municipal_pois.broker_is_configured", return_value=False),
        ):
            client = TestClient(app)
            response = client.get("/api/municipal/pois")
        assert response.status_code == 200
        payload = response.json()
        assert payload["total"] == 1
        assert payload["items"][0]["name"] == "Listed school"
    finally:
        app.dependency_overrides.clear()


def test_create_rejects_coordinates_outside_home_pilot_bbox() -> None:
    user = _user(ROLE_MUNICIPAL_EMPLOYEE, pilot_case="nestos")

    def override_user() -> User:
        return user

    app.dependency_overrides[RequireOperator] = override_user
    app.dependency_overrides[get_async_session] = _mock_session
    try:
        with patch("app.municipal_pois.broker_is_configured", return_value=True):
            client = TestClient(app)
            response = client.post(
                "/api/municipal/pois",
                json={
                    "name": "Sandanski site",
                    "facility_type": "school",
                    "longitude": SANDANSKI_LON,
                    "latitude": SANDANSKI_LAT,
                },
            )
        assert response.status_code == 400
        assert "outside" in response.json()["detail"].lower()
    finally:
        app.dependency_overrides.clear()


def test_admin_creates_only_in_home_municipality_mock_broker() -> None:
    user = _user(ROLE_ADMIN, pilot_case="nestos")
    create_mock = AsyncMock(return_value=None)
    record_mock = AsyncMock(return_value=None)
    upsert_mock = AsyncMock(return_value=True)

    def override_user() -> User:
        return user

    app.dependency_overrides[RequireOperator] = override_user
    app.dependency_overrides[get_async_session] = _mock_session
    try:
        with (
            patch("app.municipal_pois.broker_is_configured", return_value=True),
            patch("app.municipal_pois.create_entity", create_mock),
            patch("app.municipal_pois.record_entity_observation", record_mock),
            patch("app.municipal_pois.upsert_entity_location", upsert_mock),
        ):
            client = TestClient(app)
            response = client.post(
                "/api/municipal/pois",
                json={
                    "name": "Nestos hospital",
                    "facility_type": "hospital",
                    "longitude": NESTOS_LON,
                    "latitude": NESTOS_LAT,
                },
            )
            assert response.status_code == 201, response.text
            assert ":GeoTwin:municipal:nestos:" in response.json()["entity_id"]

            response_peer = client.post(
                "/api/municipal/pois",
                json={
                    "name": "Sandanski hospital",
                    "facility_type": "hospital",
                    "longitude": SANDANSKI_LON,
                    "latitude": SANDANSKI_LAT,
                },
            )
            assert response_peer.status_code == 400
            assert "outside" in response_peer.json()["detail"].lower()
    finally:
        app.dependency_overrides.clear()


def test_patch_rejects_non_municipal_entity() -> None:
    user = _user(ROLE_MUNICIPAL_EMPLOYEE, pilot_case="nestos")
    eea_entity = {
        "id": "urn:ngsi-ld:PointOfInterest:GeoTwin:local:monitor-1",
        "type": "PointOfInterest",
        "pilotCase": {"type": "Property", "value": "nestos"},
        "dataSource": {"type": "Property", "value": "eea"},
        "name": {"type": "Property", "value": "EEA station"},
        "location": {
            "type": "GeoProperty",
            "value": {"type": "Point", "coordinates": [NESTOS_LON, NESTOS_LAT]},
        },
    }
    get_mock = AsyncMock(return_value=eea_entity)

    def override_user() -> User:
        return user

    app.dependency_overrides[RequireOperator] = override_user
    app.dependency_overrides[get_async_session] = _mock_session
    try:
        with (
            patch("app.municipal_pois.broker_is_configured", return_value=True),
            patch("app.municipal_pois.get_entity", get_mock),
        ):
            client = TestClient(app)
            response = client.patch(
                "/api/municipal/pois/some-local-id",
                json={"name": "Renamed"},
            )
        assert response.status_code == 404
        assert "municipal" in response.json()["detail"].lower()
    finally:
        app.dependency_overrides.clear()


def test_create_rejects_coordinates_outside_pilot_bbox() -> None:
    user = _user(ROLE_MUNICIPAL_EMPLOYEE, pilot_case="nestos")

    def override_user() -> User:
        return user

    app.dependency_overrides[RequireOperator] = override_user
    app.dependency_overrides[get_async_session] = _mock_session
    try:
        with patch("app.municipal_pois.broker_is_configured", return_value=True):
            client = TestClient(app)
            response = client.post(
                "/api/municipal/pois",
                json={
                    "name": "Out of bounds",
                    "facility_type": "school",
                    "longitude": OUTSIDE_LON,
                    "latitude": OUTSIDE_LAT,
                },
            )
        assert response.status_code == 400
        assert "outside" in response.json()["detail"].lower()
    finally:
        app.dependency_overrides.clear()