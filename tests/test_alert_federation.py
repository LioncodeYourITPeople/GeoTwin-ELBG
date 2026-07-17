"""Tests for cross-border alert federation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from sharing.federation import (
    FEDERATED_SOURCE,
    _build_federated_entity,
    _recent_federated_entity_ids,
    federated_alert_record,
    federated_entity_id_for_dedup,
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
# Entity ID construction
# ---------------------------------------------------------------------------

class TestFederatedEntityId:
    def test_entity_id_format(self) -> None:
        eid = federated_entity_id_for_dedup(
            "alert-nestos", "nestos", "sandanski",
        )
        assert eid == (
            "urn:ngsi-ld:AirQualityObserved:GeoTwin:local:"
            "alert-federated-nestos-to-sandanski"
        )

    def test_bidirectional(self) -> None:
        eid = federated_entity_id_for_dedup(
            "alert-sandanski", "sandanski", "nestos",
        )
        assert eid == (
            "urn:ngsi-ld:AirQualityObserved:GeoTwin:local:"
            "alert-federated-sandanski-to-nestos"
        )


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
    @patch("sharing.federation.run_with_db", return_value=False)
    def test_returns_false_when_no_existing(self, mock_run: MagicMock) -> None:
        result = _recent_federated_entity_ids("test-id", dedup_hours=6)
        assert result is False

    @patch("sharing.federation.run_with_db", return_value=True)
    def test_returns_true_when_existing(self, mock_run: MagicMock) -> None:
        result = _recent_federated_entity_ids("test-id", dedup_hours=6)
        assert result is True
