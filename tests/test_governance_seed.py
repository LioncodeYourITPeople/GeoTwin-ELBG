from __future__ import annotations

from ml.governance.seed import _demo_specs, _source_id
from ml.whatif.interventions import Intervention, ScenarioDefinition


def test_demo_specs_cover_all_source_types() -> None:
    specs = _demo_specs()
    assert len(specs) == 3
    assert {spec.source_type for spec in specs} == {
        "inference_alert",
        "scenario_run",
        "sensitivity_study",
    }


def test_source_id_is_stable_by_default() -> None:
    spec = _demo_specs()[0]
    assert _source_id(spec, fresh=False) == f"demo:{spec.key}"
    assert _source_id(spec, fresh=False) == _source_id(spec, fresh=False)


def test_source_id_is_unique_when_fresh() -> None:
    spec = _demo_specs()[0]
    assert _source_id(spec, fresh=True) != _source_id(spec, fresh=True)


def test_seed_interventions_parse_against_registry() -> None:
    specs = {spec.key: spec for spec in _demo_specs()}
    scenario = specs["whatif-traffic-nestos"].source_payload["scenario_definition"]
    parsed = ScenarioDefinition.from_dict(scenario)
    assert len(parsed.interventions) == 1
    intervention = parsed.interventions[0]
    assert intervention.type == "traffic_reduction"
    assert intervention.params == {"percent": 20.0}
    # Round-trip through Intervention validates type against INTERVENTION_TYPES.
    assert Intervention.from_dict(intervention.to_dict()).params["percent"] == 20.0


def test_seed_sensitivity_factor_ids_match_parameter_names() -> None:
    specs = {spec.key: spec for spec in _demo_specs()}
    rankings = specs["sensitivity-policy-levers"].source_payload["rankings"]
    assert rankings[0]["factor_id"] == "traffic_reduction.percent"
    assert rankings[1]["factor_id"] == "industrial_reduction.percent"
    transparency = specs["sensitivity-policy-levers"].transparency
    assert transparency["confidence"]["intervals"][0]["factor_id"] == "traffic_reduction.percent"
