"""Tests for post-training model quality verification."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

pytest.importorskip("sklearn")
pytest.importorskip("pyarrow")

from ml.forest.train import TrainConfig, train_random_forest
from ml.ops.config import MlOpsSettings, get_mlops_settings
from ml.ops.models import MODEL_LSTM_FORECAST, MODEL_RANDOM_FOREST_RISK
from ml.ops.registry import register_model_version
from ml.ops.store import get_store, reset_store_cache
from ml.prediction.config import LstmConfig
from ml.prediction.train import train_lstm
from ml.quality.config import VerifyModelConfig
from ml.quality.gates import VerificationError
from ml.quality.orchestrator import run_model_verification
from tests.test_ml_prediction import _write_synthetic_dataset
from tests.test_ml_train import _export_sample_dataset


@pytest.fixture
def mlops_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "ml"
    monkeypatch.setenv("ML_OPS_REGISTRY_ROOT", str(root))
    get_mlops_settings.cache_clear()
    reset_store_cache()
    yield root
    reset_store_cache()
    get_mlops_settings.cache_clear()


def _train_rf(tmp_path: Path) -> tuple[Path, Path]:
    dataset_dir = _export_sample_dataset(tmp_path)
    model_dir = tmp_path / "random_forest"
    train_random_forest(
        TrainConfig(
            dataset_dir=dataset_dir,
            output_dir=model_dir,
            n_estimators=20,
            max_depth=3,
        ),
    )
    return dataset_dir, model_dir


def test_verify_random_forest_passes(tmp_path: Path) -> None:
    dataset_dir, model_dir = _train_rf(tmp_path)
    output_dir = tmp_path / "quality-reports"
    config = VerifyModelConfig(
        model_name=MODEL_RANDOM_FOREST_RISK,
        model_dir=model_dir,
        dataset_dir=dataset_dir,
        output_dir=output_dir,
        use_fixtures=True,
        skip_fairness=True,
        skip_stations=True,
    )
    result = run_model_verification(config)
    assert result.passed is True
    assert result.report_path.is_file()
    assert (output_dir / "quality_report_latest.json").is_file()
    report = json.loads(result.report_path.read_text(encoding="utf-8"))
    assert report["model_name"] == MODEL_RANDOM_FOREST_RISK
    assert report["evaluation"]["splits"]["test"]["rows"] > 0


def test_verify_random_forest_fails_val_accuracy_gate(tmp_path: Path) -> None:
    dataset_dir, model_dir = _train_rf(tmp_path)
    strict_settings = MlOpsSettings(rf_min_val_accuracy=0.99)
    config = VerifyModelConfig(
        model_name=MODEL_RANDOM_FOREST_RISK,
        model_dir=model_dir,
        dataset_dir=dataset_dir,
        output_dir=tmp_path / "quality-reports",
        use_fixtures=True,
        skip_fairness=True,
        skip_stations=True,
        settings=strict_settings,
    )
    with pytest.raises(VerificationError) as exc_info:
        run_model_verification(config)
    assert any(
        gate.name == "val_accuracy" and not gate.passed
        for gate in exc_info.value.gate_results
    )
    assert exc_info.value.report_path is not None


def test_verify_fails_on_training_warnings(tmp_path: Path) -> None:
    dataset_dir, model_dir = _train_rf(tmp_path)
    metrics_path = model_dir / "metrics.json"
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    metrics["warnings"] = ["Synthetic warning for test"]
    metrics_path.write_text(json.dumps(metrics), encoding="utf-8")

    config = VerifyModelConfig(
        model_name=MODEL_RANDOM_FOREST_RISK,
        model_dir=model_dir,
        dataset_dir=dataset_dir,
        output_dir=tmp_path / "quality-reports",
        use_fixtures=True,
        fail_on_warnings=True,
        skip_fairness=True,
        skip_stations=True,
    )
    with pytest.raises(VerificationError) as exc_info:
        run_model_verification(config)
    assert any(
        gate.name == "training_warnings" and not gate.passed
        for gate in exc_info.value.gate_results
    )


def test_verify_lstm_skips_fairness(tmp_path: Path) -> None:
    pytest.importorskip("torch")
    paths = _write_synthetic_dataset(tmp_path, n_rows=200)
    model_dir = tmp_path / "lstm"
    train_lstm(
        paths,
        LstmConfig(
            lookback_steps=12,
            forecast_steps=8,
            hidden_units=16,
            encoder_layers=1,
            decoder_layers=1,
            batch_size=8,
            max_epochs=1,
            patience=1,
            min_train_windows=1,
            teacher_forcing=0.0,
        ),
        output_dir=model_dir,
    )

    config = VerifyModelConfig(
        model_name=MODEL_LSTM_FORECAST,
        model_dir=model_dir,
        dataset_dir=paths.dataset_dir,
        output_dir=tmp_path / "quality-reports",
        use_fixtures=True,
        skip_stations=True,
    )
    result = run_model_verification(config)
    assert result.passed is True
    assert result.report["fairness"]["status"] == "skipped"
    assert "test" in result.report["evaluation"]["splits"]


def test_verify_promote_on_pass(
    mlops_root: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dataset_dir, model_dir = _train_rf(tmp_path)
    metrics = json.loads((model_dir / "metrics.json").read_text(encoding="utf-8"))

    monkeypatch.setattr(
        "ml.ops.promotion.processed_dir",
        lambda root=None: tmp_path / "processed",
    )

    store = get_store()
    store.ensure_experiment(MODEL_RANDOM_FOREST_RISK)
    run = store.create_run(MODEL_RANDOM_FOREST_RISK, run_name="verify-test")
    record = register_model_version(
        MODEL_RANDOM_FOREST_RISK,
        run.id,
        source_dir=model_dir,
        metrics_summary={"val_accuracy": metrics.get("val_accuracy")},
        manifest={"model_type": "random_forest_classifier"},
        artifact_names=["model.joblib", "metrics.json"],
    )

    config = VerifyModelConfig(
        model_name=MODEL_RANDOM_FOREST_RISK,
        model_dir=model_dir,
        dataset_dir=dataset_dir,
        output_dir=tmp_path / "quality-reports",
        use_fixtures=True,
        skip_fairness=True,
        skip_stations=True,
        promote_on_pass=True,
        promote_version=record.version,
    )
    result = run_model_verification(config)
    assert result.passed is True
    assert result.promotion.get("succeeded") is True
    assert result.promotion.get("version") == record.version
