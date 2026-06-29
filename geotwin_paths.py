"""Host-local GeoTwin paths under ``.geotwin/`` (gitignored runtime state)."""

from __future__ import annotations

from pathlib import Path

STATE_DIR_NAME = ".geotwin"


def repo_root() -> Path:
    return Path(__file__).resolve().parent


def state_dir(root: Path | None = None) -> Path:
    return (root or repo_root()) / STATE_DIR_NAME


def backups_dir(root: Path | None = None) -> Path:
    return state_dir(root) / "backups"


def data_dir(root: Path | None = None) -> Path:
    return state_dir(root) / "data"


def processed_dir(root: Path | None = None) -> Path:
    return data_dir(root) / "processed"


def training_dataset_dir(root: Path | None = None) -> Path:
    return processed_dir(root) / "training"


def lstm_model_dir(root: Path | None = None) -> Path:
    return processed_dir(root) / "models" / "lstm"


def random_forest_model_dir(root: Path | None = None) -> Path:
    return processed_dir(root) / "models" / "random_forest"


def ml_dir(root: Path | None = None) -> Path:
    return state_dir(root) / "ml"


def ml_registry_db(root: Path | None = None) -> Path:
    return ml_dir(root) / "registry.db"


def ml_runs_dir(root: Path | None = None) -> Path:
    return ml_dir(root) / "runs"


def ml_models_dir(root: Path | None = None) -> Path:
    return ml_dir(root) / "models"


def ml_model_versions_dir(model_name: str, root: Path | None = None) -> Path:
    return ml_models_dir(root) / model_name / "versions"


def inference_runs_dir(root: Path | None = None) -> Path:
    return ml_dir(root) / "inference-runs"


def scenario_runs_dir(root: Path | None = None) -> Path:
    return ml_dir(root) / "scenario-runs"


def sensitivity_studies_dir(root: Path | None = None) -> Path:
    return ml_dir(root) / "sensitivity-studies"
