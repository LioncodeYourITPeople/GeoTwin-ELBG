"""Tests for the native GeoTwin MLOps registry."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from geotwin_paths import processed_dir
from ml.ops.config import MlOpsSettings, get_mlops_settings
from ml.ops.models import MODEL_LSTM_FORECAST, MODEL_RANDOM_FOREST_RISK, ModelStage
from ml.ops.promotion import PromotionError, promote_model_version, sync_to_canonical
from ml.ops.registry import (
    get_model_version,
    list_model_versions,
    register_model_version,
    resolve_model_version_label,
)
from ml.ops.store import MlOpsStore, get_store, reset_store_cache
from ml.ops.tracking import list_runs, start_run


@pytest.fixture
def mlops_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "ml"
    monkeypatch.setenv("ML_OPS_REGISTRY_ROOT", str(root))
    get_mlops_settings.cache_clear()
    reset_store_cache()
    yield root
    reset_store_cache()
    get_mlops_settings.cache_clear()


def test_store_round_trip(mlops_root: Path) -> None:
    store = MlOpsStore(mlops_root / "registry.db")
    store.ensure_experiment("lstm-forecast")
    run = store.create_run("lstm-forecast", run_name="unit-test")
    store.log_metrics(run.id, {"val_rmse": 0.42}, step=1)
    store.update_run(run.id, params={"epochs": 10})

    loaded = store.get_run(run.id)
    assert loaded is not None
    assert loaded.run_name == "unit-test"
    metrics = store.list_run_metrics(run.id)
    assert metrics[0].key == "val_rmse"
    assert metrics[0].value == pytest.approx(0.42)


def test_register_and_list_model_versions(mlops_root: Path, tmp_path: Path) -> None:
    store = get_store()
    run = store.create_run("lstm-forecast")
    source = tmp_path / "artifacts"
    source.mkdir()
    (source / "model.pt").write_text("weights", encoding="utf-8")
    (source / "prediction_manifest.json").write_text("{}", encoding="utf-8")

    record = register_model_version(
        MODEL_LSTM_FORECAST,
        run.id,
        source_dir=source,
        metrics_summary={"best_val_rmse": 1.2},
        manifest={"model_type": "lstm"},
        artifact_names=["model.pt", "prediction_manifest.json"],
    )
    assert record.version == 1
    versions = list_model_versions(MODEL_LSTM_FORECAST)
    assert len(versions) == 1
    assert versions[0].metrics_summary["best_val_rmse"] == 1.2


def test_promotion_rejects_bad_lstm_metrics(mlops_root: Path, tmp_path: Path) -> None:
    store = get_store()
    run = store.create_run("lstm-forecast")
    source = tmp_path / "model"
    source.mkdir()
    (source / "model.pt").write_text("x", encoding="utf-8")

    record = register_model_version(
        MODEL_LSTM_FORECAST,
        run.id,
        source_dir=source,
        metrics_summary={"best_val_rmse": 5.0},
        manifest={},
        artifact_names=["model.pt"],
    )

    settings = MlOpsSettings(
        registry_root=mlops_root,
        lstm_max_val_rmse=2.0,
        enabled=True,
    )
    with pytest.raises(PromotionError, match="exceeds threshold"):
        promote_model_version(
            MODEL_LSTM_FORECAST,
            record.version,
            ModelStage.PRODUCTION,
            settings=settings,
        )


def test_promotion_syncs_canonical_dir(mlops_root: Path, tmp_path: Path) -> None:
    store = get_store()
    run = store.create_run("lstm-forecast")
    source = tmp_path / "bundle"
    source.mkdir()
    manifest = {"model_version": "1"}
    (source / "prediction_manifest.json").write_text(
        json.dumps(manifest),
        encoding="utf-8",
    )
    (source / "model.pt").write_text("weights", encoding="utf-8")

    record = register_model_version(
        MODEL_LSTM_FORECAST,
        run.id,
        source_dir=source,
        metrics_summary={"best_val_rmse": 0.5},
        manifest=manifest,
        artifact_names=["prediction_manifest.json", "model.pt"],
    )

    settings = MlOpsSettings(
        registry_root=mlops_root,
        lstm_max_val_rmse=2.0,
        enabled=True,
    )
    repo_root = tmp_path
    canonical = processed_dir(repo_root) / "models" / "lstm"
    result = promote_model_version(
        MODEL_LSTM_FORECAST,
        record.version,
        ModelStage.PRODUCTION,
        settings=settings,
        root=repo_root,
    )
    assert result.canonical_dir == str(canonical)
    assert (canonical / "prediction_manifest.json").exists()
    assert (canonical / "model.pt").read_text(encoding="utf-8") == "weights"


def test_staging_promotion_skips_gates(mlops_root: Path, tmp_path: Path) -> None:
    store = get_store()
    run = store.create_run(MODEL_RANDOM_FOREST_RISK)
    source = tmp_path / "rf"
    source.mkdir()
    (source / "model.joblib").write_bytes(b"rf")

    record = register_model_version(
        MODEL_RANDOM_FOREST_RISK,
        run.id,
        source_dir=source,
        metrics_summary={"val_accuracy": 0.1},
        manifest={},
        artifact_names=["model.joblib"],
    )

    result = promote_model_version(
        MODEL_RANDOM_FOREST_RISK,
        record.version,
        ModelStage.STAGING,
    )
    updated = get_model_version(MODEL_RANDOM_FOREST_RISK, record.version)
    assert updated is not None
    assert updated.stage == ModelStage.STAGING
    assert result.canonical_dir is None


def test_start_run_logs_params_and_metrics(mlops_root: Path) -> None:
    with start_run("lstm-forecast", run_name="tracked") as run:
        run.log_params({"epochs": 3})
        run.log_metrics({"val_rmse": 0.9}, step=1)

    runs = list_runs("lstm-forecast", limit=10)
    assert len(runs) == 1
    assert runs[0].params["epochs"] == 3
    assert runs[0].status.value == "finished"
    assert (mlops_root / "runs" / runs[0].id / "run.json").exists()


def test_sync_to_canonical_copies_files(tmp_path: Path) -> None:
    source = tmp_path / "registered"
    source.mkdir()
    (source / "metrics.json").write_text("{}", encoding="utf-8")
    canonical = sync_to_canonical(
        MODEL_RANDOM_FOREST_RISK,
        source,
        root=tmp_path,
    )
    assert (canonical / "metrics.json").exists()


def test_resolve_model_version_label_falls_back_to_production(
    mlops_root: Path,
    tmp_path: Path,
) -> None:
    store = get_store()
    run = store.create_run("lstm-forecast")
    source = tmp_path / "bundle"
    source.mkdir()
    (source / "prediction_manifest.json").write_text(
        json.dumps({"model_version": "unregistered"}),
        encoding="utf-8",
    )

    record = register_model_version(
        MODEL_LSTM_FORECAST,
        run.id,
        source_dir=source,
        metrics_summary={"best_val_rmse": 0.5},
        manifest={"model_version": "unregistered"},
        artifact_names=["prediction_manifest.json"],
    )
    promote_model_version(
        MODEL_LSTM_FORECAST,
        record.version,
        ModelStage.PRODUCTION,
        settings=MlOpsSettings(registry_root=mlops_root, enabled=True),
        root=tmp_path,
    )

    assert resolve_model_version_label(MODEL_LSTM_FORECAST, "unregistered") == str(record.version)
    assert resolve_model_version_label(MODEL_LSTM_FORECAST, "unknown") == str(record.version)
    assert resolve_model_version_label(MODEL_LSTM_FORECAST, "3") == "3"


def test_concurrent_register_unique_versions(mlops_root: Path, tmp_path: Path) -> None:
    from concurrent.futures import ThreadPoolExecutor, as_completed

    store = get_store()
    run = store.create_run("lstm-forecast")

    def _register(index: int) -> tuple[int, str]:
        source = tmp_path / f"bundle-{index}"
        source.mkdir()
        (source / "model.pt").write_bytes(b"x")
        record = register_model_version(
            MODEL_LSTM_FORECAST,
            run.id,
            source_dir=source,
            metrics_summary={"idx": index},
            manifest={"idx": index},
            artifact_names=["model.pt"],
        )
        return record.version, Path(record.artifact_dir).name

    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(_register, i) for i in range(8)]
        results = [future.result() for future in as_completed(futures)]

    versions = [version for version, _ in results]
    assert len(versions) == len(set(versions))
    for version, dirname in results:
        assert dirname == str(version)
        assert (mlops_root / "models" / MODEL_LSTM_FORECAST / "versions" / dirname / "model.pt").is_file()
