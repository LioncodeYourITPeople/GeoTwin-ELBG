"""Experiment run tracking with params, metrics, and artifacts."""

from __future__ import annotations

import json
import shutil
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Iterator

from geotwin_paths import ml_runs_dir
from ml.ops.config import MlOpsSettings, get_mlops_settings
from ml.ops.models import RunRecord, RunStatus
from ml.ops.store import MlOpsStore, get_store


class RunContext:
    """Active experiment run for logging params, metrics, and artifacts."""

    def __init__(
        self,
        store: MlOpsStore,
        record: RunRecord,
        *,
        runs_root: Path,
        enabled: bool = True,
    ) -> None:
        self._store = store
        self.record = record
        self._runs_root = runs_root
        self._enabled = enabled
        self._params: dict[str, Any] = {}
        self._tags: dict[str, str] = dict(record.tags)
        self._artifact_dir = runs_root / record.id / "artifacts"
        self._failed = False

    @property
    def run_id(self) -> str:
        return self.record.id

    def log_param(self, key: str, value: Any) -> None:
        if not self._enabled:
            return
        self._params[key] = value
        self._store.update_run(self.run_id, params=dict(self._params))

    def log_params(self, params: dict[str, Any]) -> None:
        for key, value in params.items():
            self.log_param(key, value)

    def log_tag(self, key: str, value: str) -> None:
        if not self._enabled:
            return
        self._tags[key] = value
        self._store.update_run(self.run_id, tags=dict(self._tags))

    def log_tags(self, **tags: str) -> None:
        for key, value in tags.items():
            self.log_tag(key, value)

    def log_metric(self, key: str, value: float, *, step: int | None = None) -> None:
        if not self._enabled:
            return
        self._store.log_metrics(self.run_id, {key: value}, step=step)

    def log_metrics(self, metrics: dict[str, float], *, step: int | None = None) -> None:
        if not self._enabled:
            return
        self._store.log_metrics(self.run_id, metrics, step=step)

    def log_artifact(self, source: Path, *, name: str | None = None) -> Path:
        if not self._enabled:
            return Path(source)
        self._artifact_dir.mkdir(parents=True, exist_ok=True)
        source = Path(source)
        dest_name = name or source.name
        dest = self._artifact_dir / dest_name
        if source.is_dir():
            if dest.exists():
                shutil.rmtree(dest)
            shutil.copytree(source, dest)
        else:
            shutil.copy2(source, dest)
        self._persist_run_json()
        return dest

    def log_artifacts(
        self,
        source_dir: Path,
        *,
        names: list[str] | None = None,
    ) -> list[Path]:
        source_dir = Path(source_dir)
        selected = names or [path.name for path in source_dir.iterdir() if path.is_file()]
        return [self.log_artifact(source_dir / name, name=name) for name in selected]

    def mark_failed(self) -> None:
        self._failed = True

    def _persist_run_json(self) -> None:
        run_dir = self._runs_root / self.run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        payload = {
            "run_id": self.run_id,
            "experiment_name": self.record.experiment_name,
            "run_name": self.record.run_name,
            "status": self.record.status.value,
            "created_at": self.record.created_at.isoformat(),
            "tags": self._tags,
            "params": self._params,
            "artifact_dir": str(self._artifact_dir),
        }
        (run_dir / "run.json").write_text(
            json.dumps(payload, indent=2, default=str),
            encoding="utf-8",
        )

    def finish(self) -> RunRecord:
        if not self._enabled:
            return self.record
        status = RunStatus.FAILED if self._failed else RunStatus.FINISHED
        ended_at = datetime.now(UTC)
        artifact_dir = str(self._artifact_dir)
        self._store.update_run(
            self.run_id,
            status=status,
            ended_at=ended_at,
            tags=self._tags,
            params=self._params,
            artifact_dir=artifact_dir,
        )
        self.record.status = status
        self.record.ended_at = ended_at
        self.record.artifact_dir = artifact_dir
        self._persist_run_json()
        return self.record


@contextmanager
def start_run(
    experiment: str,
    *,
    run_name: str | None = None,
    parent_run_id: str | None = None,
    tags: dict[str, str] | None = None,
    settings: MlOpsSettings | None = None,
) -> Iterator[RunContext]:
    """Start a tracked experiment run."""
    resolved = settings or get_mlops_settings()
    runs_root = resolved.resolve_registry_root() / "runs"
    if not resolved.enabled:
        dummy = RunRecord(
            id="disabled",
            experiment_name=experiment,
            run_name=run_name,
            status=RunStatus.FINISHED,
            parent_run_id=parent_run_id,
            created_at=datetime.now(UTC),
            tags=tags or {},
        )
        ctx = RunContext(get_store(resolved), dummy, runs_root=runs_root, enabled=False)
        try:
            yield ctx
        finally:
            ctx.finish()
        return

    store = get_store(resolved)
    record = store.create_run(
        experiment,
        run_name=run_name,
        parent_run_id=parent_run_id,
        tags=tags,
    )
    ctx = RunContext(store, record, runs_root=runs_root, enabled=True)
    try:
        yield ctx
    except Exception:
        ctx.mark_failed()
        raise
    finally:
        ctx.finish()


def list_runs(
    experiment: str | None = None,
    *,
    limit: int = 100,
    settings: MlOpsSettings | None = None,
) -> list[RunRecord]:
    return get_store(settings).list_runs(experiment, limit=limit)


def get_run(
    run_id: str,
    settings: MlOpsSettings | None = None,
) -> RunRecord | None:
    return get_store(settings).get_run(run_id)


def summarize_run_metrics(
    run_id: str,
    settings: MlOpsSettings | None = None,
) -> dict[str, float]:
    """Latest scalar value per metric key for a run."""
    store = get_store(settings)
    best: dict[str, tuple[int, float]] = {}
    for row in store.list_run_metrics(run_id):
        step = row.step if row.step is not None else 0
        current = best.get(row.key)
        if current is None or step >= current[0]:
            best[row.key] = (step, float(row.value))
    return {key: value for key, (_, value) in best.items()}


def run_metric_history(
    run_id: str,
    settings: MlOpsSettings | None = None,
) -> dict[str, list[dict[str, float | int | None]]]:
    """Time series per metric key (MLflow-style metric charts)."""
    store = get_store(settings)
    grouped: dict[str, list[dict[str, float | int | None]]] = {}
    for row in store.list_run_metrics(run_id):
        grouped.setdefault(row.key, []).append(
            {"step": row.step, "value": float(row.value)},
        )
    return grouped
