"""Host-local GeoTwin paths under ``.geotwin/`` (gitignored runtime state)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

STATE_DIR_NAME = ".geotwin"


def repo_root() -> Path:
    return Path(__file__).resolve().parent


def apply_vendor_env() -> None:
    """Default env for portable ``vendor.jobs`` / ``vendor.cron`` kits (``.geotwin`` state)."""
    root = repo_root()
    os.environ.setdefault("REPO_ROOT", str(root))
    os.environ.setdefault("JOBS_REPO_ROOT", str(root))
    os.environ.setdefault("CRON_REPO_ROOT", str(root))
    os.environ.setdefault("JOBS_STATE_SUBDIR", STATE_DIR_NAME)
    os.environ.setdefault("CRON_STATE_SUBDIR", STATE_DIR_NAME)
    os.environ.setdefault("GEOTWIN_ROOT", str(root))


def relative_path(path: Path | str, *, root: Path | None = None) -> str:
    """Return ``path`` relative to the repository root for display in APIs/UI."""
    candidate = Path(path)
    base = (root or repo_root()).resolve()
    try:
        return candidate.resolve().relative_to(base).as_posix()
    except ValueError:
        normalized = candidate.as_posix()
        marker = f"/{STATE_DIR_NAME}/"
        idx = normalized.find(marker)
        if idx >= 0:
            return normalized[idx + 1 :]
        if normalized.startswith(f"{STATE_DIR_NAME}/"):
            return normalized
        return candidate.name


def relativize_repo_paths_in_text(text: str, *, root: Path | None = None) -> str:
    """Strip the repository root prefix from long strings (e.g. job error tracebacks)."""
    base = (root or repo_root()).resolve().as_posix()
    if base not in text:
        return text
    return text.replace(f"{base}/", "").replace(base, "")


def relativize_paths(value: Any, *, root: Path | None = None) -> Any:
    """Recursively rewrite absolute filesystem path strings as repo-relative paths."""
    base = (root or repo_root()).resolve()
    base_str = base.as_posix()

    def _looks_like_path(text: str) -> bool:
        if text.startswith("/"):
            return True
        return len(text) > 1 and text[1] == ":"

    def _convert(item: Any) -> Any:
        if isinstance(item, dict):
            return {key: _convert(val) for key, val in item.items()}
        if isinstance(item, list):
            return [_convert(val) for val in item]
        if isinstance(item, str):
            text = item
            if base_str in text:
                text = relativize_repo_paths_in_text(text, root=base)
            if _looks_like_path(text):
                try:
                    return Path(text).resolve().relative_to(base).as_posix()
                except ValueError:
                    return relative_path(text, root=base)
            return text
        return item

    return _convert(value)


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


def downscaling_dir(root: Path | None = None) -> Path:
    return processed_dir(root) / "downscaling"


def validation_reports_dir(root: Path | None = None) -> Path:
    return ml_dir(root) / "validation-reports"


def job_results_dir(root: Path | None = None) -> Path:
    return state_dir(root) / "job-results"
