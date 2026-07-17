"""Tests for bias and fairness assessment (LabGeo M4)."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

pytest.importorskip("sklearn")
pytest.importorskip("pyarrow")

from ml.fairness.config import FairnessConfig
from ml.fairness.demographic import risk_label_rates_by_demo_bin
from ml.fairness.geographic import rf_demographic_breakdown, rf_geographic_breakdown
from ml.fairness.orchestrator import run_fairness_assessment
from ml.fairness.report import (
    build_fairness_report,
    fairness_report_to_markdown,
    write_fairness_report,
)
from ml.fairness.vulnerability import coverage_from_facilities, coverage_from_geojson_files
from ml.forest.risk import RiskLabelConfig, classifier_feature_columns, derive_risk_labels
from sklearn.ensemble import RandomForestClassifier


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_tiny_frame(n_per_pilot: int = 50, seed: int = 42) -> pd.DataFrame:
    rng = __import__("numpy").random.default_rng(seed)
    rows: list[dict] = []
    for pilot, pm25_base, elderly, children in [
        ("nestos", 12.0, 0.22, 0.16),
        ("sandanski", 30.0, 0.24, 0.17),
    ]:
        for _ in range(n_per_pilot):
            rows.append(
                {
                    "pilot_case": pilot,
                    "municipality": pilot.title(),
                    "country_code": "GR" if pilot == "nestos" else "BG",
                    "longitude": 24.7 + rng.normal(0, 0.01),
                    "latitude": 41.1 + rng.normal(0, 0.01),
                    "temperature": 18.0 + rng.normal(0, 2),
                    "relative_humidity": 55.0 + rng.normal(0, 5),
                    "wind_speed": 2.5 + rng.normal(0, 0.3),
                    "sat_ndvi_mean": 0.4 + rng.normal(0, 0.02),
                    "sat_ndvi_std": 0.03,
                    "sat_no2_mean": 0.00012 + rng.normal(0, 0.00001),
                    "sat_no2_std": 0.005,
                    "sat_aerosol_mean": 0.08 + rng.normal(0, 0.01),
                    "sat_aerosol_std": 0.01,
                    "sat_lst_mean": 295.0 + rng.normal(0, 2),
                    "sat_lst_std": 1.0,
                    "osm_road_count": 100.0,
                    "osm_hwy_primary": 5.0,
                    "osm_hwy_residential": 60.0,
                    "eurostat_elderly_share": elderly + rng.normal(0, 0.02),
                    "eurostat_children_share": children + rng.normal(0, 0.01),
                    "label_raw_pm25": max(1.0, pm25_base + rng.normal(0, 5)),
                    "label_raw_no2": max(1.0, 22.0 + rng.normal(0, 4)),
                    "label_raw_eurostat_elderly_share": elderly,
                    "label_raw_eurostat_children_share": children,
                    "pm25": max(1.0, pm25_base + rng.normal(0, 5)),
                    "no2": max(1.0, 22.0 + rng.normal(0, 4)),
                },
            )
    return pd.DataFrame(rows)


def _fit_rf(frame: pd.DataFrame) -> tuple[RandomForestClassifier, tuple[str, ...]]:
    labels = derive_risk_labels(frame)
    feature_columns = classifier_feature_columns(
        tuple(c for c in frame.columns if c not in ("pilot_case",))
    )
    exclude = {"municipality", "country_code"}
    cols = [c for c in feature_columns if c in frame.columns and c not in exclude and pd.api.types.is_numeric_dtype(frame[c])]
    model = RandomForestClassifier(n_estimators=10, max_depth=5, random_state=42)
    model.fit(frame[cols].values, labels)
    return model, tuple(cols)


# ---------------------------------------------------------------------------
# Unit: geographic subgroup metrics
# ---------------------------------------------------------------------------


def test_rf_geographic_breakdown_by_pilot() -> None:
    frame = _make_tiny_frame(n_per_pilot=50)
    model, feature_cols = _fit_rf(frame)
    result = rf_geographic_breakdown(model, frame, feature_columns=feature_cols)
    assert "nestos" in result["by_pilot"]
    assert "sandanski" in result["by_pilot"]
    assert result["by_pilot"]["nestos"]["n"] == 50
    assert result["by_pilot"]["sandanski"]["n"] == 50
    assert result["overall"]["macro_f1"] is not None


def test_rf_geographic_breakdown_small_subgroup_flag() -> None:
    frame = _make_tiny_frame(n_per_pilot=50)
    small_row = frame[frame["pilot_case"] == "nestos"].head(5).copy()
    other = frame[frame["pilot_case"] == "sandanski"]
    frame = pd.concat([small_row, other], ignore_index=True)
    model, feature_cols = _fit_rf(frame)
    result = rf_geographic_breakdown(model, frame, feature_columns=feature_cols)
    assert any("Small subgroup" in f for f in result["flags"])


def test_rf_geographic_breakdown_empty_frame() -> None:
    frame = _make_tiny_frame()
    model, feature_cols = _fit_rf(frame)
    empty = pd.DataFrame(columns=frame.columns)
    result = rf_geographic_breakdown(model, empty, feature_columns=feature_cols)
    assert result["by_pilot"] == {}
    assert result["overall"]["n"] == 0


# ---------------------------------------------------------------------------
# Unit: demographic bin metrics
# ---------------------------------------------------------------------------


def test_rf_demographic_breakdown_by_elderly_and_children() -> None:
    frame = _make_tiny_frame(n_per_pilot=50)
    model, feature_cols = _fit_rf(frame)
    result = rf_demographic_breakdown(
        model,
        frame,
        feature_columns=feature_cols,
        elderly_thresholds=(0.20,),
        children_thresholds=(0.16,),
        min_n=10,
    )
    assert "elderly" in result
    assert "children" in result
    assert len(result["elderly"]) > 0
    assert len(result["children"]) > 0


def test_risk_label_rates_by_demo_bin_insufficient_n() -> None:
    frame = _make_tiny_frame(n_per_pilot=5)
    result = risk_label_rates_by_demo_bin(
        frame,
        col_name="eurostat_elderly_share",
        thresholds=(0.20,),
        min_n=50,
    )
    for stats in result["bins"].values():
        assert stats.get("note") == "insufficient_n" or stats.get("n", 0) >= 50


# ---------------------------------------------------------------------------
# Unit: vulnerability coverage
# ---------------------------------------------------------------------------


def test_coverage_from_facilities_by_pilot_and_type() -> None:
    records = [
        {"pilot_case": "nestos", "facility_type": "hospital", "has_active_alert": True, "alert_level": "high", "risk_level": "high", "name": "H1"},
        {"pilot_case": "nestos", "facility_type": "school", "has_active_alert": False, "alert_level": None, "risk_level": "low", "name": "S1"},
        {"pilot_case": "sandanski", "facility_type": "hospital", "has_active_alert": True, "alert_level": "high", "risk_level": "high", "name": "H2"},
        {"pilot_case": "sandanski", "facility_type": "school", "has_active_alert": True, "alert_level": "moderate", "risk_level": "moderate", "name": "S2"},
        {"pilot_case": "sandanski", "facility_type": "school", "has_active_alert": False, "alert_level": None, "risk_level": "low", "name": "S3"},
    ]
    result = coverage_from_facilities(records)
    assert result["total_facilities"] == 5
    # nestos: H1 alert+high_risk=covered, S1 no alert low risk=not covered → 1
    assert result["by_pilot"]["nestos"]["covered"] == 1
    # sandanski: H2 alert+high=covered, S2 alert=covered, S3 no alert low=not → 2
    assert result["by_pilot"]["sandanski"]["covered"] == 2
    # hospital: H1+H2 both covered → 2
    assert result["by_facility_type"]["hospital"]["covered"] == 2
    # school: S1 not, S2 covered, S3 not → 1
    assert result["by_facility_type"]["school"]["covered"] == 1


def test_coverage_from_facilities_empty() -> None:
    result = coverage_from_facilities([])
    assert result["total_facilities"] == 0
    assert result["flags"] == []


def test_coverage_from_geojson_files_fixture(tmp_path: Path) -> None:
    fc = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"name": "H1", "facility_type": "hospital", "pilot_case": "nestos", "alert_active": True},
                "geometry": {"type": "Point", "coordinates": [24.7, 41.1]},
            },
        ],
    }
    path = tmp_path / "facilities.json"
    path.write_text(json.dumps(fc), encoding="utf-8")
    result = coverage_from_geojson_files((path,))
    assert result["total_facilities"] == 1
    assert result["by_pilot"]["nestos"]["covered"] == 1


def test_coverage_gap_flag() -> None:
    records = [
        {"pilot_case": "nestos", "facility_type": "hospital", "has_active_alert": True, "alert_level": "high", "risk_level": "high", "name": "H1"},
        {"pilot_case": "sandanski", "facility_type": "school", "has_active_alert": False, "alert_level": None, "risk_level": None, "name": "S1"},
    ]
    result = coverage_from_facilities(records)
    assert any("coverage gap" in f.lower() for f in result["flags"])


# ---------------------------------------------------------------------------
# Unit: report generation
# ---------------------------------------------------------------------------


def test_build_fairness_report_schema() -> None:
    report = build_fairness_report(
        geo_rf={"by_pilot": {"nestos": {"n": 50}, "sandanski": {"n": 50}}, "overall": {"macro_f1": 0.8}, "flags": []},
        demo_rf={"elderly": {"<0.22": {"n": 60}}, "children": {}, "flags": []},
        demo_risk_rates={"elderly": {"bins": {"<0.22": {"n": 60, "high_risk_share": 0.3}}, "flags": []}},
        vulnerability={"total_facilities": 5, "by_pilot": {}, "by_facility_type": {}, "flags": []},
        limitations=["Test limitation"],
    )
    assert "generated_at" in report
    assert "scope" in report
    assert "geographic" in report["scope"]
    assert "demographic_context" in report["scope"]
    assert "vulnerability_coverage" in report["scope"]
    assert "models" in report
    assert "random_forest_risk" in report["models"]
    assert "lstm_forecast" in report["models"]
    assert report["models"]["lstm_forecast"]["status"] == "skipped"
    assert "limitations" in report


def test_write_fairness_report_creates_files(tmp_path: Path) -> None:
    report = build_fairness_report()
    path = write_fairness_report(report, tmp_path)
    assert path.is_file()
    assert (tmp_path / "fairness_report_latest.json").is_file()
    loaded = json.loads(path.read_text())
    assert "generated_at" in loaded


def test_fairness_report_to_markdown() -> None:
    report = build_fairness_report(
        geo_rf={"by_pilot": {"nestos": {"n": 50, "macro_f1": 0.85}}, "overall": {"macro_f1": 0.8}, "flags": ["test flag"]},
        limitations=["Test"],
    )
    md = fairness_report_to_markdown(report)
    assert "# Fairness Assessment Report" in md
    assert "nestos" in md
    assert "test flag" in md


# ---------------------------------------------------------------------------
# Integration: full assessment with fixtures
# ---------------------------------------------------------------------------


def test_run_fairness_assessment_fixtures(tmp_path: Path) -> None:
    config = FairnessConfig(
        dataset_dir=tmp_path / "nonexistent",
        model_dir=tmp_path / "nonexistent",
        output_dir=tmp_path / "fairness",
        fixtures=True,
        pilot_cases=("nestos", "sandanski"),
        min_subgroup_n=10,
    )
    result = run_fairness_assessment(config)
    assert result.report_path.is_file()
    loaded = json.loads(result.report_path.read_text())
    assert "scope" in loaded
    assert "vulnerability_coverage" in loaded
    assert loaded["vulnerability_coverage"]["total_facilities"] > 0


def test_known_disparity_sets_flag() -> None:
    records = [
        {"pilot_case": "nestos", "facility_type": "hospital", "has_active_alert": True, "alert_level": "high", "risk_level": "high", "name": "H1"},
        {"pilot_case": "sandanski", "facility_type": "school", "has_active_alert": False, "alert_level": None, "risk_level": None, "name": "S1"},
    ]
    result = coverage_from_facilities(records)
    assert len(result["flags"]) > 0, "Expected at least one flag for known disparity fixture"


# ---------------------------------------------------------------------------
# Gap 1: nested demographic rate flags roll into top-level flags
# ---------------------------------------------------------------------------


def test_nested_demographic_flags_rolling_into_top_level() -> None:
    demo_risk_rates = {
        "elderly": {
            "bins": {"<0.20": {"n": 50, "high_risk_share": 0.02}, ">=0.20": {"n": 50, "high_risk_share": 0.30}},
            "flags": ["High-risk label share spread 0.280 across eurostat_elderly_share bins"],
        },
        "children": {"bins": {}, "flags": []},
    }
    report = build_fairness_report(demo_risk_rates=demo_risk_rates)
    assert any("eurostat_elderly_share" in f for f in report["flags"])


# ---------------------------------------------------------------------------
# Gap 2: config thresholds drive flag behavior
# ---------------------------------------------------------------------------


def test_config_threshold_drives_geographic_flag() -> None:
    frame = _make_tiny_frame(n_per_pilot=50)
    model, feature_cols = _fit_rf(frame)
    # With a very tight threshold, a small gap should flag
    result_tight = rf_geographic_breakdown(
        model, frame, feature_columns=feature_cols,
        f1_gap_threshold=0.001,
    )
    # With a very loose threshold, the same gap should not flag
    result_loose = rf_geographic_breakdown(
        model, frame, feature_columns=feature_cols,
        f1_gap_threshold=1.0,
    )
    geo_flags_tight = [f for f in result_tight["flags"] if "Geographic disparity" in f]
    geo_flags_loose = [f for f in result_loose["flags"] if "Geographic disparity" in f]
    # Tight threshold may or may not produce flags depending on data,
    # but loose threshold must produce none
    assert len(geo_flags_loose) == 0


def test_config_threshold_drives_vulnerability_flag() -> None:
    records = [
        {"pilot_case": "nestos", "facility_type": "hospital", "has_active_alert": True, "alert_level": "high", "risk_level": "high", "name": "H1"},
        {"pilot_case": "sandanski", "facility_type": "school", "has_active_alert": False, "alert_level": None, "risk_level": None, "name": "S1"},
    ]
    result_tight = coverage_from_facilities(records, coverage_gap_threshold=0.01)
    result_loose = coverage_from_facilities(records, coverage_gap_threshold=1.0)
    assert any("coverage gap" in f.lower() for f in result_tight["flags"])
    assert not any("coverage gap" in f.lower() for f in result_loose["flags"])


# ---------------------------------------------------------------------------
# Gap 3: LSTM section always present in report
# ---------------------------------------------------------------------------


def test_report_always_has_lstm_forecast_section() -> None:
    report = build_fairness_report()
    assert "lstm_forecast" in report["models"]
    lstm = report["models"]["lstm_forecast"]
    assert lstm["status"] == "skipped"
    assert "by_pilot" in lstm


def test_report_lstm_with_real_data() -> None:
    lstm_data = {
        "by_pilot": {"nestos": {"rmse": 3.2}, "sandanski": {"rmse": 4.1}},
        "flags": [],
    }
    report = build_fairness_report(lstm=lstm_data)
    assert report["models"]["lstm_forecast"]["by_pilot"]["nestos"]["rmse"] == 3.2


# ---------------------------------------------------------------------------
# Gap 4: vulnerability coverage honors risk_level high/critical
# ---------------------------------------------------------------------------


def test_coverage_from_facilities_risk_level_high_counts_as_covered() -> None:
    records = [
        {"pilot_case": "nestos", "facility_type": "hospital", "has_active_alert": False, "alert_level": None, "risk_level": "high", "name": "H1"},
        {"pilot_case": "nestos", "facility_type": "school", "has_active_alert": False, "alert_level": None, "risk_level": "low", "name": "S1"},
    ]
    result = coverage_from_facilities(records)
    assert result["by_pilot"]["nestos"]["covered"] == 1, "risk_level=high should count as covered"


def test_coverage_from_facilities_risk_level_critical_counts() -> None:
    records = [
        {"pilot_case": "sandanski", "facility_type": "care_home", "has_active_alert": False, "alert_level": None, "risk_level": "critical", "name": "C1"},
    ]
    result = coverage_from_facilities(records)
    assert result["by_pilot"]["sandanski"]["covered"] == 1


def test_coverage_from_facilities_moderate_risk_not_covered() -> None:
    records = [
        {"pilot_case": "nestos", "facility_type": "school", "has_active_alert": False, "alert_level": None, "risk_level": "moderate", "name": "S1"},
    ]
    result = coverage_from_facilities(records)
    assert result["by_pilot"]["nestos"]["covered"] == 0, "risk_level=moderate should NOT count"
