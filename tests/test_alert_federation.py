"""Tests for cross-border alert federation."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sharing.federation import (
    FEDERATED_SOURCE,
    _build_federated_entity,
    _federated_entity_id,
    _recent_federated_entity_ids,
    federate_alert,
    federated_alert_record,
    federated_entity_id_for_dedup,
    notify_peer_pilot_users,
    parse_federated_entity_id,
    peer_pilot,
)


# ---------------------------------------------------------------------------
# peer_pilot mapping
# ---------------------------------------------------------------------------

class TestPeerPilot:
    def test_nestos_to_sandanski(self) -> None:
        assert peer_pilot("nestos") == "sandanski"

    def test_sandanski_to_nestos(self) -> None:
        assert peer_pilot("sandanski") == "nestos"

    def test_case_insensitive(self) -> None:
        assert peer_pilot("Nestos") == "sandanski"
        assert peer_pilot("SANDANSKI") == "nestos"

    def test_unknown_pilot_raises(self) -> None:
        with pytest.raises(ValueError, match="Unknown pilot case"):
            peer_pilot("unknown")

    def test_whitespace_stripped(self) -> None:
        assert peer_pilot("  nestos  ") == "sandanski"


# ---------------------------------------------------------------------------
# Entity ID construction + parsing
# ---------------------------------------------------------------------------

class TestFederatedEntityId:
    def test_entity_id_format(self) -> None:
        eid = federated_entity_id_for_dedup("nestos", "sandanski")
        assert eid == (
            "urn:ngsi-ld:AirQualityObserved:GeoTwin:local:"
            "alert-federated-nestos-to-sandanski"
        )

    def test_bidirectional(self) -> None:
        eid = federated_entity_id_for_dedup("sandanski", "nestos")
        assert eid == (
            "urn:ngsi-ld:AirQualityObserved:GeoTwin:local:"
            "alert-federated-sandanski-to-nestos"
        )


class TestParseFederatedEntityId:
    def test_parse_nestos_to_sandanski(self) -> None:
        eid = "urn:ngsi-ld:AirQualityObserved:GeoTwin:local:alert-federated-nestos-to-sandanski"
        result = parse_federated_entity_id(eid)
        assert result == ("nestos", "sandanski")

    def test_parse_sandanski_to_nestos(self) -> None:
        eid = "urn:ngsi-ld:AirQualityObserved:GeoTwin:local:alert-federated-sandanski-to-nestos"
        result = parse_federated_entity_id(eid)
        assert result == ("sandanski", "nestos")

    def test_local_entity_returns_none(self) -> None:
        eid = "urn:ngsi-ld:AirQualityObserved:GeoTwin:local:alert-nestos"
        result = parse_federated_entity_id(eid)
        assert result is None

    def test_non_matching_entity_returns_none(self) -> None:
        eid = "urn:ngsi-ld:AirQualityObserved:GeoTwin:local:station-001"
        result = parse_federated_entity_id(eid)
        assert result is None


# ---------------------------------------------------------------------------
# Payload provenance fields
# ---------------------------------------------------------------------------

class TestFederatedEntityPayload:
    @staticmethod
    def _breach(**overrides: Any) -> MagicMock:
        breach = MagicMock()
        breach.pilot_case = overrides.get("pilot_case", "nestos")
        breach.pollutant = overrides.get("pollutant", "pm25")
        breach.value = overrides.get("value", 48.0)
        breach.threshold = overrides.get("threshold", 35.0)
        breach.risk_level = overrides.get("risk_level", "high")
        breach.source = overrides.get("source", "lstm-forecast")
        breach.municipality = overrides.get("municipality", "Nestos")
        breach.country_code = overrides.get("country_code", "GR")
        breach.longitude = overrides.get("longitude", 24.692)
        breach.latitude = overrides.get("latitude", 41.129)
        breach.observed_at = overrides.get(
            "observed_at", datetime(2026, 7, 17, 6, 0, tzinfo=UTC),
        )
        breach.shap_attribution = overrides.get("shap_attribution", None)
        return breach

    def test_pilot_case_set_to_peer(self) -> None:
        """NGSI pilotCase must be the peer (visibility) pilot, not origin."""
        breach = self._breach(pilot_case="nestos")
        entity = _build_federated_entity(breach, "nestos", "sandanski")
        assert entity["pilotCase"]["value"] == "sandanski"

    def test_origin_pilot_preserved(self) -> None:
        breach = self._breach(pilot_case="nestos")
        entity = _build_federated_entity(breach, "nestos", "sandanski")
        assert entity["originPilot"]["value"] == "nestos"
        assert entity["federationKind"]["value"] == "federated"

    def test_entity_id_not_overwriting_local(self) -> None:
        breach = self._breach()
        entity = _build_federated_entity(breach, "nestos", "sandanski")
        assert entity["id"] != "urn:ngsi-ld:AirQualityObserved:GeoTwin:local:alert-nestos"
        assert "federated-nestos-to-sandanski" in entity["id"]

    def test_pollutant_value_captured(self) -> None:
        breach = self._breach(pollutant="no2", value=55.3)
        entity = _build_federated_entity(breach, "nestos", "sandanski")
        assert entity["thresholdBreached"]["value"] == "no2"

    def test_federated_from_references_origin(self) -> None:
        breach = self._breach(pilot_case="sandanski")
        entity = _build_federated_entity(breach, "sandanski", "nestos")
        assert entity["federatedFrom"]["value"] == "alert-sandanski"

    def test_source_is_forecast(self) -> None:
        breach = self._breach(source="random-forest")
        entity = _build_federated_entity(breach, "nestos", "sandanski")
        assert entity["alertSource"]["value"] == "random-forest"


# ---------------------------------------------------------------------------
# Federated alert record helper
# ---------------------------------------------------------------------------

class TestFederatedAlertRecord:
    def test_record_fields(self) -> None:
        breach = MagicMock()
        breach.pilot_case = "nestos"
        breach.pollutant = "pm25"
        breach.risk_level = "high"
        breach.value = 48.0
        breach.threshold = 35.0
        breach.source = "lstm-forecast"
        breach.observed_at = datetime(2026, 7, 17, 6, 0, tzinfo=UTC)

        record = federated_alert_record(breach, "nestos", "sandanski")
        assert record["pilot_case"] == "sandanski"
        assert record["origin_pilot"] == "nestos"
        assert record["federation_kind"] == "federated"
        assert record["pollutant"] == "pm25"
        assert record["risk_level"] == "high"


# ---------------------------------------------------------------------------
# FEDERATED_SOURCE constant
# ---------------------------------------------------------------------------

class TestFederatedSource:
    def test_source_value(self) -> None:
        assert FEDERATED_SOURCE == "ml-inference-alert-federated"

    def test_source_differs_from_local(self) -> None:
        from ml.inference.alerts import ALERT_SOURCE
        assert FEDERATED_SOURCE != ALERT_SOURCE


# ---------------------------------------------------------------------------
# Dedup check (mocked DB)
# ---------------------------------------------------------------------------

class TestRecentFederatedDedup:
    @patch("ml.data.async_bridge.run_async", return_value=False)
    def test_returns_false_when_no_existing(self, mock_run: MagicMock) -> None:
        result = _recent_federated_entity_ids("test-id", dedup_hours=6)
        assert result is False

    @patch("ml.data.async_bridge.run_async", return_value=True)
    def test_returns_true_when_existing(self, mock_run: MagicMock) -> None:
        result = _recent_federated_entity_ids("test-id", dedup_hours=6)
        assert result is True


# ---------------------------------------------------------------------------
# Bug 1: No nested asyncio.run — federate_alert persists successfully
# ---------------------------------------------------------------------------

class TestFederateAlertNoNestedLoop:
    @pytest.mark.asyncio
    async def test_federate_alert_persists_entity(self) -> None:
        """federate_alert must use await, not run_async, to avoid nested loops."""
        breach = MagicMock()
        breach.pilot_case = "nestos"
        breach.pollutant = "pm25"
        breach.value = 48.0
        breach.threshold = 35.0
        breach.risk_level = "high"
        breach.source = "lstm-forecast"
        breach.municipality = "Nestos"
        breach.country_code = "GR"
        breach.longitude = 24.692
        breach.latitude = 41.129
        breach.observed_at = datetime(2026, 7, 17, 6, 0, tzinfo=UTC)

        with (
            patch("sharing.federation._recent_federated_entity_ids", return_value=False),
            patch("sharing.federation._persist_federated", new_callable=AsyncMock) as mock_persist,
        ):
            result = await federate_alert(breach, dedup_hours=6)
            assert result is True
            mock_persist.assert_called_once()
            entity_arg = mock_persist.call_args[0][0]
            assert entity_arg["originPilot"]["value"] == "nestos"
            assert entity_arg["pilotCase"]["value"] == "sandanski"

    @pytest.mark.asyncio
    async def test_federate_alert_dedup_skips(self) -> None:
        breach = MagicMock()
        breach.pilot_case = "nestos"

        with patch("sharing.federation._recent_federated_entity_ids", return_value=True):
            result = await federate_alert(breach, dedup_hours=6)
            assert result is False

    @pytest.mark.asyncio
    async def test_federate_alert_unknown_pilot_skips(self) -> None:
        breach = MagicMock()
        breach.pilot_case = "unknown"

        result = await federate_alert(breach, dedup_hours=6)
        assert result is False

    @pytest.mark.asyncio
    async def test_federate_alert_passes_dedup_hours(self) -> None:
        """dedup_hours parameter is forwarded, not hardcoded."""
        breach = MagicMock()
        breach.pilot_case = "nestos"

        with patch("sharing.federation._recent_federated_entity_ids", return_value=True) as mock_dedup:
            await federate_alert(breach, dedup_hours=12)
            mock_dedup.assert_called_once_with(
                _federated_entity_id("nestos", "sandanski"),
                dedup_hours=12,
            )


# ---------------------------------------------------------------------------
# Bug 2: Parser — federated history row yields correct visibility pilot
# ---------------------------------------------------------------------------

class TestAlertRecordFromHistoryRow:
    @staticmethod
    def _make_row(
        *,
        source: str = "ml-inference-alert",
        entity_id: str = "urn:ngsi-ld:AirQualityObserved:GeoTwin:local:alert-nestos",
        payload: dict[str, Any] | None = None,
    ) -> MagicMock:
        row = MagicMock()
        row.source = source
        row.entity_id = entity_id
        row.payload = payload or {}
        row.observed_at = datetime(2026, 7, 17, 6, 0, tzinfo=UTC)
        return row

    def test_local_alert_yields_local_pilot(self) -> None:
        from map.facility_alerts import alert_record_from_history_row

        row = self._make_row(
            payload={
                "pilotCase": {"value": "nestos"},
                "alertLevel": {"value": "high"},
                "thresholdBreached": {"value": "pm25"},
                "alertSource": {"value": "lstm-forecast"},
                "pm25": {"value": 48.0},
                "thresholdValue": {"value": 35.0},
            },
        )
        record = alert_record_from_history_row(row)
        assert record is not None
        assert record["pilot_case"] == "nestos"
        assert record["origin_pilot"] == "nestos"
        assert record["federation_kind"] == "local"

    def test_federated_alert_yields_peer_as_pilot_case(self) -> None:
        """Bug 2: federated Nestos→Sandanski must show pilot_case=sandanski."""
        from map.facility_alerts import alert_record_from_history_row

        row = self._make_row(
            source=FEDERATED_SOURCE,
            entity_id=(
                "urn:ngsi-ld:AirQualityObserved:GeoTwin:local:"
                "alert-federated-nestos-to-sandanski"
            ),
            payload={
                "pilotCase": {"value": "sandanski"},
                "originPilot": {"value": "nestos"},
                "federationKind": {"value": "federated"},
                "alertLevel": {"value": "high"},
                "thresholdBreached": {"value": "pm25"},
                "alertSource": {"value": "lstm-forecast"},
                "pm25": {"value": 48.0},
                "thresholdValue": {"value": 35.0},
            },
        )
        record = alert_record_from_history_row(row)
        assert record is not None
        assert record["pilot_case"] == "sandanski"
        assert record["origin_pilot"] == "nestos"
        assert record["federation_kind"] == "federated"

    def test_federated_sandanski_to_nestos_yields_nestos(self) -> None:
        from map.facility_alerts import alert_record_from_history_row

        row = self._make_row(
            source=FEDERATED_SOURCE,
            entity_id=(
                "urn:ngsi-ld:AirQualityObserved:GeoTwin:local:"
                "alert-federated-sandanski-to-nestos"
            ),
            payload={
                "pilotCase": {"value": "nestos"},
                "originPilot": {"value": "sandanski"},
                "federationKind": {"value": "federated"},
                "alertLevel": {"value": "high"},
                "thresholdBreached": {"value": "pm25"},
                "alertSource": {"value": "lstm-forecast"},
                "pm25": {"value": 55.0},
                "thresholdValue": {"value": 35.0},
            },
        )
        record = alert_record_from_history_row(row)
        assert record is not None
        assert record["pilot_case"] == "nestos"
        assert record["origin_pilot"] == "sandanski"
        assert record["federation_kind"] == "federated"


# ---------------------------------------------------------------------------
# Bug 3: fetch_active_alerts does not collapse local + federated
# ---------------------------------------------------------------------------

class TestFetchActiveAlertsMultiItem:
    def test_local_and_federated_returned_separately(self) -> None:
        """Nestos user with local Nestos alert + federated Sandanski→Nestos gets two items."""
        from map.facility_alerts import alert_record_from_history_row

        local_row = MagicMock()
        local_row.source = "ml-inference-alert"
        local_row.entity_id = "urn:ngsi-ld:AirQualityObserved:GeoTwin:local:alert-nestos"
        local_row.payload = {
            "pilotCase": {"value": "nestos"},
            "alertLevel": {"value": "high"},
            "thresholdBreached": {"value": "pm25"},
            "alertSource": {"value": "lstm-forecast"},
            "pm25": {"value": 48.0},
            "thresholdValue": {"value": 35.0},
        }
        local_row.observed_at = datetime(2026, 7, 17, 6, 0, tzinfo=UTC)

        federated_row = MagicMock()
        federated_row.source = FEDERATED_SOURCE
        federated_row.entity_id = (
            "urn:ngsi-ld:AirQualityObserved:GeoTwin:local:"
            "alert-federated-sandanski-to-nestos"
        )
        federated_row.payload = {
            "pilotCase": {"value": "nestos"},
            "originPilot": {"value": "sandanski"},
            "federationKind": {"value": "federated"},
            "alertLevel": {"value": "high"},
            "thresholdBreached": {"value": "pm25"},
            "alertSource": {"value": "lstm-forecast"},
            "pm25": {"value": 55.0},
            "thresholdValue": {"value": 35.0},
        }
        federated_row.observed_at = datetime(2026, 7, 17, 5, 30, tzinfo=UTC)

        r1 = alert_record_from_history_row(local_row)
        r2 = alert_record_from_history_row(federated_row)
        assert r1 is not None and r2 is not None

        # Both keyed by (federation_kind, origin_pilot)
        assert (r1["federation_kind"], r1["origin_pilot"]) == ("local", "nestos")
        assert (r2["federation_kind"], r2["origin_pilot"]) == ("federated", "sandanski")

    def test_allowed_pilots_filters_by_visibility(self) -> None:
        """Federated Nestos→Sandanski is visible to sandanski users, not nestos."""
        from map.facility_alerts import alert_record_from_history_row

        federated_row = MagicMock()
        federated_row.source = FEDERATED_SOURCE
        federated_row.entity_id = (
            "urn:ngsi-ld:AirQualityObserved:GeoTwin:local:"
            "alert-federated-nestos-to-sandanski"
        )
        federated_row.payload = {
            "pilotCase": {"value": "sandanski"},
            "originPilot": {"value": "nestos"},
            "federationKind": {"value": "federated"},
            "alertLevel": {"value": "high"},
            "thresholdBreached": {"value": "pm25"},
            "alertSource": {"value": "lstm-forecast"},
            "pm25": {"value": 48.0},
            "thresholdValue": {"value": 35.0},
        }
        federated_row.observed_at = datetime(2026, 7, 17, 6, 0, tzinfo=UTC)

        record = alert_record_from_history_row(federated_row)
        assert record is not None

        # Sandanski user should see it (pilot_case == "sandanski")
        assert record["pilot_case"] == "sandanski"

        # Nestos-only user should not see it
        allowed_nestos = {"nestos"}
        assert record["pilot_case"] not in allowed_nestos


# ---------------------------------------------------------------------------
# Bug 4: Notifications scoped to peer pilot
# ---------------------------------------------------------------------------

class TestNotificationPeerScope:
    @pytest.mark.asyncio
    async def test_notify_creates_pilot_scoped_rows(self) -> None:
        breach = MagicMock()
        breach.pollutant = "pm25"
        breach.value = 48.0
        breach.threshold = 35.0
        breach.risk_level = "high"

        added_notifications: list[Any] = []

        async def fake_run_with_session(callback):
            class FakeSession:
                def add(self, obj):
                    added_notifications.append(obj)
                async def commit(self):
                    pass
            await callback(FakeSession())

        with patch("sharing.federation.run_with_session", side_effect=fake_run_with_session):
            await notify_peer_pilot_users(breach, "nestos", "sandanski")

        assert len(added_notifications) == 2
        for n in added_notifications:
            assert n.pilot_case == "sandanski"
            assert n.notification_type == "cross_border_alert"
            assert n.recipient_role in ("admin", "municipal-employee")
            assert "Nestos" in n.title

    @pytest.mark.asyncio
    async def test_origin_user_not_notified(self) -> None:
        """Notifications carry pilot_case=peer, so origin municipal users won't see them
        because list_notifications filters by user's home pilot."""
        breach = MagicMock()
        breach.pollutant = "pm25"
        breach.value = 48.0
        breach.threshold = 35.0
        breach.risk_level = "high"

        added_notifications: list[Any] = []

        async def fake_run_with_session(callback):
            class FakeSession:
                def add(self, obj):
                    added_notifications.append(obj)
                async def commit(self):
                    pass
            await callback(FakeSession())

        with patch("sharing.federation.run_with_session", side_effect=fake_run_with_session):
            await notify_peer_pilot_users(breach, "nestos", "sandanski")

        # All notifications are scoped to sandanski, not nestos
        for n in added_notifications:
            assert n.pilot_case == "sandanski"
            assert n.pilot_case != "nestos"


# ---------------------------------------------------------------------------
# Bug 5: dedup_hours passed through (not hardcoded)
# ---------------------------------------------------------------------------

class TestDedupHoursNotHardcoded:
    @pytest.mark.asyncio
    async def test_dedup_hours_forwarded_to_recent_check(self) -> None:
        breach = MagicMock()
        breach.pilot_case = "nestos"

        with patch(
            "sharing.federation._recent_federated_entity_ids", return_value=True
        ) as mock_dedup:
            await federate_alert(breach, dedup_hours=12)
            mock_dedup.assert_called_once()
            _, kwargs = mock_dedup.call_args
            assert kwargs["dedup_hours"] == 12


# ---------------------------------------------------------------------------
# Bug 6: Failure isolation
# ---------------------------------------------------------------------------

class TestFailureIsolation:
    @pytest.mark.asyncio
    async def test_federation_failure_does_not_raise(self) -> None:
        breach = MagicMock()
        breach.pilot_case = "nestos"
        breach.pollutant = "pm25"
        breach.value = 48.0
        breach.threshold = 35.0
        breach.risk_level = "high"
        breach.source = "lstm-forecast"
        breach.municipality = "Nestos"
        breach.country_code = "GR"
        breach.longitude = 24.692
        breach.latitude = 41.129
        breach.observed_at = datetime(2026, 7, 17, 6, 0, tzinfo=UTC)

        with (
            patch("sharing.federation._recent_federated_entity_ids", return_value=False),
            patch("sharing.federation._persist_federated", new_callable=AsyncMock, side_effect=RuntimeError("DB down")),
        ):
            result = await federate_alert(breach, dedup_hours=6)
            assert result is False
