"""Model registry for versioned artifacts and stage management."""

from __future__ import annotations

import json
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ml.ops.config import MlOpsSettings, get_mlops_settings
from ml.ops.models import ModelStage, ModelVersionRecord
from ml.ops.store import get_store


class RegistryError(RuntimeError):
    """Raised when registry operations fail."""


def register_model_version(
    model_name: str,
    run_id: str,
    *,
    source_dir: Path,
    metrics_summary: dict[str, Any],
    manifest: dict[str, Any],
    artifact_names: list[str] | None = None,
    settings: MlOpsSettings | None = None,
) -> ModelVersionRecord:
    """Create an immutable registered model version from training artifacts."""
    resolved = settings or get_mlops_settings()
    if not resolved.enabled:
        return ModelVersionRecord(
            id=0,
            model_name=model_name,
            version=0,
            run_id=run_id,
            stage=ModelStage.NONE,
            artifact_dir=str(source_dir),
            metrics_summary=metrics_summary,
            manifest=manifest,
            created_at=datetime.now(UTC),
        )

    store = get_store(resolved)
    version = store.next_model_version(model_name)
    version_dir = resolved.resolve_registry_root() / "models" / model_name / "versions" / str(version)
    version_dir.mkdir(parents=True, exist_ok=True)

    source_dir = Path(source_dir)
    selected = artifact_names or [path.name for path in source_dir.iterdir() if path.is_file()]
    copied: list[str] = []
    for name in selected:
        src = source_dir / name
        if not src.exists():
            continue
        shutil.copy2(src, version_dir / name)
        copied.append(name)

    registry_manifest = {
        **manifest,
        "model_name": model_name,
        "version": version,
        "run_id": run_id,
        "source_dir": str(source_dir),
        "artifacts": copied,
    }
    (version_dir / "registry_manifest.json").write_text(
        json.dumps(registry_manifest, indent=2, default=str),
        encoding="utf-8",
    )

    return store.register_model_version(
        model_name,
        run_id,
        artifact_dir=version_dir,
        metrics_summary=metrics_summary,
        manifest=registry_manifest,
    )


def list_model_versions(
    model_name: str,
    *,
    limit: int = 100,
    settings: MlOpsSettings | None = None,
) -> list[ModelVersionRecord]:
    return get_store(settings).list_model_versions(model_name, limit=limit)


def get_model_version(
    model_name: str,
    version: int,
    settings: MlOpsSettings | None = None,
) -> ModelVersionRecord | None:
    return get_store(settings).get_model_version(model_name, version)


def get_production_version(
    model_name: str,
    settings: MlOpsSettings | None = None,
) -> ModelVersionRecord | None:
    return get_store(settings).get_production_version(model_name)


_PLACEHOLDER_VERSIONS = frozenset({"unknown", "unregistered", ""})


def resolve_model_version_label(
    model_name: str,
    manifest_version: str | None,
    *,
    settings: MlOpsSettings | None = None,
) -> str:
    """Return a displayable model version, falling back to the production registry entry."""
    label = str(manifest_version or "").strip()
    if label and label not in _PLACEHOLDER_VERSIONS:
        return label
    production = get_production_version(model_name, settings)
    if production is not None:
        return str(production.version)
    return label or "unknown"


def sync_registered_artifact_metadata(
    version_record: ModelVersionRecord,
    *,
    artifact_updates: dict[str, dict[str, Any]],
) -> None:
    """Rewrite JSON sidecar files in both source and registered version directories."""
    if version_record.version <= 0:
        return

    version_dir = Path(version_record.artifact_dir)
    source_dir = Path(version_record.manifest.get("source_dir", version_dir))

    for filename, updates in artifact_updates.items():
        for directory in (version_dir, source_dir):
            path = directory / filename
            if not path.is_file():
                continue
            payload = json.loads(path.read_text(encoding="utf-8"))
            payload.update(updates)
            path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")

    registry_manifest_path = version_dir / "registry_manifest.json"
    if registry_manifest_path.is_file():
        registry_manifest = json.loads(registry_manifest_path.read_text(encoding="utf-8"))
        for updates in artifact_updates.values():
            registry_manifest.update(updates)
        registry_manifest_path.write_text(
            json.dumps(registry_manifest, indent=2, default=str),
            encoding="utf-8",
        )
