"""Orchestrate the full bias and fairness assessment."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

from ml.data.dataset import load_training_dataset
from ml.fairness.config import FairnessConfig
from ml.fairness.demographic import risk_label_rates_by_demo_bin
from ml.fairness.facilities_export import resolve_facility_geojson_paths
from ml.fairness.geographic import (
    lstm_geographic_breakdown,
    rf_demographic_breakdown,
    rf_geographic_breakdown,
)
from ml.fairness.report import (
    build_fairness_report,
    fairness_report_to_markdown,
    write_fairness_report,
)
from ml.fairness.vulnerability import coverage_from_geojson_files
from ml.forest.risk import classifier_feature_columns

logger = logging.getLogger(__name__)


@dataclass
class FairnessReportResult:
    report_path: Path
    report: dict[str, Any]
    n_flags: int


def _load_dataset(
    config: FairnessConfig,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, tuple[str, ...]]:
    dataset_dir = Path(config.dataset_dir)
    if not dataset_dir.is_dir():
        raise FileNotFoundError(
            f"Dataset directory not found: {dataset_dir}. "
            "Run `make ml.build-dataset` with live ingestion first.",
        )
    dataset = load_training_dataset(dataset_dir)
    return dataset.train, dataset.val, dataset.test, dataset.feature_columns


def _load_rf_model(config: FairnessConfig) -> Any:
    model_path = Path(config.model_dir) / "model.joblib"
    if model_path.is_file():
        return joblib.load(model_path)
    return None


def _load_lstm_section(config: FairnessConfig) -> dict[str, Any] | None:
    candidates = [
        Path(config.model_dir) / "evaluation_report.json",
        Path(config.dataset_dir).parent / "models" / "lstm" / "evaluation_report.json",
        Path(".geotwin/data/processed/models/lstm/evaluation_report.json"),
    ]
    for path in candidates:
        if not path.is_file():
            continue
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            logger.warning("Failed to read LSTM evaluation report %s: %s", path, exc)
            continue
        section = lstm_geographic_breakdown(
            payload,
            error_ratio_threshold=config.error_ratio_threshold,
        )
        if section.get("by_pilot"):
            return section
    return None


def run_fairness_assessment(
    config: FairnessConfig,
    *,
    use_fixtures: bool = False,
) -> FairnessReportResult:
    train, val, test, feature_columns = _load_dataset(config)
    feature_columns_filtered = classifier_feature_columns(feature_columns)
    frame = pd.concat([train, val, test], ignore_index=True)

    limitations: list[str] = [
        "Eurostat shares are municipality-level aggregates, not individual demographics.",
        "Vulnerability coverage relies on provided facility GeoJSON and alert state at assessment time.",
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

    geojson_paths = resolve_facility_geojson_paths(
        config.facility_geojson_paths,
        use_fixtures=use_fixtures,
    )
    vuln = coverage_from_geojson_files(
        geojson_paths, coverage_gap_threshold=config.coverage_gap_threshold,
    )

    lstm = _load_lstm_section(config)
    if lstm is None:
        limitations.append("No LSTM evaluation_report.json with by_pilot metrics found.")

    report = build_fairness_report(
        geo_rf=geo_rf,
        demo_rf=demo_rf,
        demo_risk_rates=demo_risk_rates,
        vulnerability=vuln,
        lstm=lstm,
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
