"""Orchestrate the full bias and fairness assessment."""

from __future__ import annotations

import logging
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

from ml.data.dataset import load_training_dataset
from ml.data.synthetic import DummyDatasetConfig, build_dummy_dataset
from ml.fairness.config import FairnessConfig
from ml.fairness.demographic import risk_label_rates_by_demo_bin
from ml.fairness.geographic import rf_demographic_breakdown, rf_geographic_breakdown
from ml.fairness.report import (
    build_fairness_report,
    fairness_report_to_markdown,
    write_fairness_report,
)
from ml.fairness.vulnerability import coverage_from_geojson_files
from ml.forest.risk import RiskLabelConfig, classifier_feature_columns

logger = logging.getLogger(__name__)


@dataclass
class FairnessReportResult:
    report_path: Path
    report: dict[str, Any]
    n_flags: int


def _load_or_build_dataset(
    config: FairnessConfig,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, tuple[str, ...]]:
    dataset_dir = Path(config.dataset_dir)
    if dataset_dir.is_dir():
        dataset = load_training_dataset(dataset_dir)
        return dataset.train, dataset.val, dataset.test, dataset.feature_columns

    if config.fixtures or not dataset_dir.is_dir():
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp) / "dummy_dataset"
            dummy_config = DummyDatasetConfig(
                output_dir=tmp_path,
                pilot_cases=config.pilot_cases,
                history_days=60,
                seed=42,
            )
            build_dummy_dataset(dummy_config)
            dataset = load_training_dataset(tmp_path)
            return dataset.train, dataset.val, dataset.test, dataset.feature_columns

    raise FileNotFoundError(f"Dataset directory not found: {dataset_dir}")


def _load_rf_model(config: FairnessConfig) -> Any:
    model_path = Path(config.model_dir) / "model.joblib"
    if model_path.is_file():
        return joblib.load(model_path)
    return None


def _generate_fixtures(
    config: FairnessConfig,
    output_dir: Path,
) -> list[Path]:
    """Create synthetic fixture facilities if none provided."""
    fixture_dir = output_dir / "fixtures"
    fixture_dir.mkdir(parents=True, exist_ok=True)

    nestos_fc = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"name": "Health Center Stavroupoli", "facility_type": "hospital", "pilot_case": "nestos", "alert_active": True, "alert_level": "high"},
                "geometry": {"type": "Point", "coordinates": [24.704, 41.196]},
            },
            {
                "type": "Feature",
                "properties": {"name": "Nestos Primary School", "facility_type": "school", "pilot_case": "nestos", "alert_active": False, "alert_level": None},
                "geometry": {"type": "Point", "coordinates": [24.692, 41.129]},
            },
            {
                "type": "Feature",
                "properties": {"name": "Nestos Care Home", "facility_type": "care_home", "pilot_case": "nestos", "alert_active": True, "alert_level": "moderate"},
                "geometry": {"type": "Point", "coordinates": [24.680, 41.140]},
            },
        ],
    }
    sandanski_fc = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"name": "Sandanski Hospital", "facility_type": "hospital", "pilot_case": "sandanski", "alert_active": True, "alert_level": "high"},
                "geometry": {"type": "Point", "coordinates": [23.271, 41.567]},
            },
            {
                "type": "Feature",
                "properties": {"name": "Sandanski School 1", "facility_type": "school", "pilot_case": "sandanski", "alert_active": True, "alert_level": "moderate"},
                "geometry": {"type": "Point", "coordinates": [23.260, 41.570]},
            },
            {
                "type": "Feature",
                "properties": {"name": "Sandanski School 2", "facility_type": "school", "pilot_case": "sandanski", "alert_active": False, "alert_level": None},
                "geometry": {"type": "Point", "coordinates": [23.280, 41.560]},
            },
            {
                "type": "Feature",
                "properties": {"name": "Sandanski School 3", "facility_type": "school", "pilot_case": "sandanski", "alert_active": False, "alert_level": None},
                "geometry": {"type": "Point", "coordinates": [23.290, 41.555]},
            },
            {
                "type": "Feature",
                "properties": {"name": "Sandanski Rehab Center", "facility_type": "care_home", "pilot_case": "sandanski", "alert_active": True, "alert_level": "high"},
                "geometry": {"type": "Point", "coordinates": [23.265, 41.575]},
            },
        ],
    }

    import json

    nestos_path = fixture_dir / "nestos_facilities.json"
    sandanski_path = fixture_dir / "sandanski_facilities.json"
    nestos_path.write_text(json.dumps(nestos_fc, indent=2), encoding="utf-8")
    sandanski_path.write_text(json.dumps(sandanski_fc, indent=2), encoding="utf-8")
    return [nestos_path, sandanski_path]


def run_fairness_assessment(config: FairnessConfig) -> FairnessReportResult:
    train, val, test, feature_columns = _load_or_build_dataset(config)
    feature_columns_filtered = classifier_feature_columns(feature_columns)
    frame = pd.concat([train, val, test], ignore_index=True)

    limitations: list[str] = [
        "Assessment uses synthetic or stored fixture data; re-run with live data for production conclusions.",
        "Eurostat shares are municipality-level aggregates, not individual demographics.",
        "Vulnerability coverage relies on available GeoJSON fixtures and alert state at assessment time.",
    ]

    geo_rf = None
    demo_rf = None
    demo_risk_rates = None

    model = _load_rf_model(config)
    if model is not None:
        try:
            geo_rf = rf_geographic_breakdown(
                model,
                frame,
                feature_columns=feature_columns_filtered,
                pilot_cases=config.pilot_cases,
                f1_gap_threshold=config.f1_gap_threshold,
                cross_pilot_spread_threshold=config.cross_pilot_spread_threshold,
                min_n=config.min_subgroup_n,
            )
        except Exception as exc:
            logger.warning("Geographic RF breakdown failed: %s", exc)
            limitations.append(f"Geographic RF breakdown failed: {exc}")

        try:
            demo_rf = rf_demographic_breakdown(
                model,
                frame,
                feature_columns=feature_columns_filtered,
                elderly_thresholds=config.elderly_thresholds,
                children_thresholds=config.children_thresholds,
                min_n=config.min_subgroup_n,
            )
        except Exception as exc:
            logger.warning("Demographic RF breakdown failed: %s", exc)
            limitations.append(f"Demographic RF breakdown failed: {exc}")
    else:
        limitations.append("No trained RF model found; geographic and demographic model metrics skipped.")

    for dim, col, thresh in [
        ("elderly", "eurostat_elderly_share", config.elderly_thresholds),
        ("children", "eurostat_children_share", config.children_thresholds),
    ]:
        if col in frame.columns:
            rates = risk_label_rates_by_demo_bin(
                frame,
                col_name=col,
                thresholds=thresh,
                min_n=config.min_subgroup_n,
                high_risk_spread_threshold=config.high_risk_spread_threshold,
            )
            if demo_risk_rates is None:
                demo_risk_rates = {}
            demo_risk_rates[dim] = rates
        else:
            limitations.append(f"Column {col} not in dataset; {dim} risk-rate slice skipped.")

    geojson_paths = config.facility_geojson_paths
    if not geojson_paths:
        geojson_paths = tuple(_generate_fixtures(config, config.output_dir))
        limitations.append("Used synthetic facility fixtures (no real GeoJSON provided).")
    vuln = coverage_from_geojson_files(
        geojson_paths, coverage_gap_threshold=config.coverage_gap_threshold,
    )

    report = build_fairness_report(
        geo_rf=geo_rf,
        demo_rf=demo_rf,
        demo_risk_rates=demo_risk_rates,
        vulnerability=vuln,
        limitations=limitations,
    )

    report_path = write_fairness_report(report, config.output_dir)
    md_path = config.output_dir / "fairness_report.md"
    md_path.write_text(fairness_report_to_markdown(report), encoding="utf-8")

    if config.fail_on_flags and report.get("flags"):
        raise RuntimeError(
            f"Fairness assessment produced {len(report['flags'])} flag(s): "
            + "; ".join(report["flags"][:5])
        )

    return FairnessReportResult(
        report_path=report_path,
        report=report,
        n_flags=len(report.get("flags", [])),
    )
