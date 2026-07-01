from __future__ import annotations

from ml.governance.seed import _demo_specs, _source_id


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
