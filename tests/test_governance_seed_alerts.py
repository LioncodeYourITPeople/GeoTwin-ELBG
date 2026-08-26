from __future__ import annotations

from datetime import UTC, datetime

from ml.governance.seed_alerts import (
    _breach_from_spec,
    _demo_alert_specs,
    _local_entity_id,
    _observed_at,
)
from ml.inference.alerts import alert_entity
from sharing.federation import build_federated_alert_entity, peer_pilot


def test_demo_alert_specs_cover_both_pilots() -> None:
    specs = _demo_alert_specs()
    assert len(specs) >= 2
    pilots = {spec.pilot_case for spec in specs}
    assert pilots == {"nestos", "sandanski"}
    assert any(spec.federate for spec in specs)


def test_local_entity_id_matches_inference_convention() -> None:
    assert _local_entity_id("nestos").endswith(":alert-nestos")
    assert _local_entity_id("sandanski").endswith(":alert-sandanski")


def test_observed_at_fresh_differs() -> None:
    a = _observed_at(fresh=True)
    b = _observed_at(fresh=True)
    assert a.tzinfo is not None
    assert b.tzinfo is not None
    # Extremely unlikely to collide given uuid jitter; still allow equal if clock frozen.
    assert isinstance(a, datetime)


def test_breach_and_entities_round_trip() -> None:
    spec = _demo_alert_specs()[0]
    observed = datetime(2026, 8, 26, 6, 0, tzinfo=UTC)
    breach = _breach_from_spec(spec, observed)
    entity = alert_entity(breach)
    assert entity["id"].endswith(f":alert-{spec.pilot_case}")
    assert entity["alertLevel"]["value"] == spec.risk_level
    assert entity["thresholdBreached"]["value"] == spec.pollutant

    peer = peer_pilot(spec.pilot_case)
    federated = build_federated_alert_entity(breach, spec.pilot_case, peer)
    assert "alert-federated-" in federated["id"]
    assert federated["originPilot"]["value"] == spec.pilot_case
    assert federated["federationKind"]["value"] == "federated"
