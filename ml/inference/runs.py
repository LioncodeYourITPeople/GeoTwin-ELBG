"""Inference run tracking and persistence."""

from __future__ import annotations

import json
import logging
import uuid
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from geotwin_paths import inference_runs_dir
from ml.data.async_bridge import run_with_db
from ml.inference.config import InferenceMode

logger = logging.getLogger(__name__)

RunStatus = Literal["running", "success", "partial", "failed"]


@dataclass
class InferenceRun:
    run_id: str
    mode: InferenceMode
    started_at: datetime
    finished_at: datetime | None = None
    status: RunStatus = "running"
    model_versions: dict[str, Any] = field(default_factory=dict)
    metrics: dict[str, Any] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)

    @classmethod
    def start(cls, mode: InferenceMode) -> InferenceRun:
        return cls(
            run_id=str(uuid.uuid4()),
            mode=mode,
            started_at=datetime.now(UTC),
        )

    def finish(self, status: RunStatus) -> None:
        self.status = status
        self.finished_at = datetime.now(UTC)
        if self.started_at and self.finished_at:
            duration_ms = int((self.finished_at - self.started_at).total_seconds() * 1000)
            self.metrics["duration_ms"] = duration_ms

    def artifact_path(self, root: Path | None = None) -> Path:
        return inference_runs_dir(root) / f"{self.run_id}.json"

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["started_at"] = self.started_at.isoformat()
        payload["finished_at"] = self.finished_at.isoformat() if self.finished_at else None
        return payload


def save_run_artifact(run: InferenceRun, root: Path | None = None) -> Path:
    path = run.artifact_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(run.to_dict(), indent=2), encoding="utf-8")
    return path


async def _persist_run(session, run: InferenceRun) -> None:
    from db.models.ml_inference import MlInferenceRun

    row = MlInferenceRun(
        run_id=run.run_id,
        started_at=run.started_at,
        finished_at=run.finished_at,
        mode=run.mode,
        status=run.status,
        model_versions=run.model_versions,
        metrics=run.metrics,
        errors=run.errors,
    )
    session.add(row)
    await session.commit()


def persist_run(run: InferenceRun) -> None:
    """Persist inference run to TimescaleDB and write JSON artifact."""
    save_run_artifact(run)
    try:

        async def _persist(session):
            await _persist_run(session, run)

        run_with_db(_persist)
    except Exception as exc:
        logger.warning("Could not persist inference run to database: %s", exc)


async def _list_runs(session, *, limit: int = 20) -> list[InferenceRun]:
    from sqlalchemy import select

    from db.models.ml_inference import MlInferenceRun

    query = (
        select(MlInferenceRun)
        .order_by(MlInferenceRun.started_at.desc())
        .limit(limit)
    )
    result = await session.execute(query)
    rows = result.scalars().all()
    return [_row_to_run(row) for row in rows]


async def _get_run(session, run_id: str) -> InferenceRun | None:
    from sqlalchemy import select

    from db.models.ml_inference import MlInferenceRun

    query = select(MlInferenceRun).where(MlInferenceRun.run_id == run_id)
    result = await session.execute(query)
    row = result.scalar_one_or_none()
    return _row_to_run(row) if row else None


def _row_to_run(row) -> InferenceRun:
    return InferenceRun(
        run_id=row.run_id,
        mode=row.mode,
        started_at=row.started_at,
        finished_at=row.finished_at,
        status=row.status,
        model_versions=dict(row.model_versions or {}),
        metrics=dict(row.metrics or {}),
        errors=list(row.errors or []),
    )


def list_inference_runs(*, limit: int = 20) -> list[InferenceRun]:
    try:

        async def _list(session):
            return await _list_runs(session, limit=limit)

        return run_with_db(_list)
    except Exception:
        runs_dir = inference_runs_dir()
        if not runs_dir.exists():
            return []
        artifacts = sorted(runs_dir.glob("*.json"), reverse=True)[:limit]
        runs: list[InferenceRun] = []
        for path in artifacts:
            data = json.loads(path.read_text(encoding="utf-8"))
            runs.append(
                InferenceRun(
                    run_id=data["run_id"],
                    mode=data["mode"],
                    started_at=datetime.fromisoformat(data["started_at"]),
                    finished_at=(
                        datetime.fromisoformat(data["finished_at"])
                        if data.get("finished_at")
                        else None
                    ),
                    status=data.get("status", "success"),
                    model_versions=data.get("model_versions", {}),
                    metrics=data.get("metrics", {}),
                    errors=data.get("errors", []),
                ),
            )
        return runs


def get_inference_run(run_id: str) -> InferenceRun | None:
    artifact = inference_runs_dir() / f"{run_id}.json"
    if artifact.exists():
        data = json.loads(artifact.read_text(encoding="utf-8"))
        return InferenceRun(
            run_id=data["run_id"],
            mode=data["mode"],
            started_at=datetime.fromisoformat(data["started_at"]),
            finished_at=(
                datetime.fromisoformat(data["finished_at"]) if data.get("finished_at") else None
            ),
            status=data.get("status", "success"),
            model_versions=data.get("model_versions", {}),
            metrics=data.get("metrics", {}),
            errors=data.get("errors", []),
        )
    try:

        async def _get(session):
            return await _get_run(session, run_id)

        return run_with_db(_get)
    except Exception:
        return None
