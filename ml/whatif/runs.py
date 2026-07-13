"""Scenario run tracking and persistence."""

from __future__ import annotations

import json
import logging
import uuid
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from geotwin_paths import scenario_runs_dir
from ml.data.async_bridge import run_with_db

logger = logging.getLogger(__name__)

RunStatus = Literal["running", "success", "partial", "failed"]


@dataclass
class ScenarioRun:
    run_id: str
    scenario_name: str
    scenario_definition: dict[str, Any]
    started_at: datetime
    finished_at: datetime | None = None
    status: RunStatus = "running"
    impacts: list[dict[str, Any]] = field(default_factory=list)
    baseline_metrics: dict[str, Any] = field(default_factory=dict)
    scenario_metrics: dict[str, Any] = field(default_factory=dict)
    model_versions: dict[str, Any] = field(default_factory=dict)
    metrics: dict[str, Any] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @classmethod
    def start(cls, scenario_name: str, scenario_definition: dict[str, Any]) -> ScenarioRun:
        return cls(
            run_id=str(uuid.uuid4()),
            scenario_name=scenario_name,
            scenario_definition=scenario_definition,
            started_at=datetime.now(UTC),
        )

    def finish(self, status: RunStatus) -> None:
        self.status = status
        self.finished_at = datetime.now(UTC)
        if self.started_at and self.finished_at:
            duration_ms = int((self.finished_at - self.started_at).total_seconds() * 1000)
            self.metrics["duration_ms"] = duration_ms

    def artifact_path(self, root: Path | None = None) -> Path:
        return scenario_runs_dir(root) / f"{self.run_id}.json"

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["started_at"] = self.started_at.isoformat()
        payload["finished_at"] = self.finished_at.isoformat() if self.finished_at else None
        return payload


def save_run_artifact(run: ScenarioRun, root: Path | None = None) -> Path:
    path = run.artifact_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(run.to_dict(), indent=2), encoding="utf-8")
    return path


def _apply_run_to_row(row, run: ScenarioRun) -> None:
    row.scenario_name = run.scenario_name
    row.scenario_definition = run.scenario_definition
    row.started_at = run.started_at
    row.finished_at = run.finished_at
    row.status = run.status
    row.impacts = run.impacts
    row.baseline_metrics = run.baseline_metrics
    row.scenario_metrics = run.scenario_metrics
    row.model_versions = run.model_versions
    row.metrics = {**run.metrics, "warnings": run.warnings}
    row.errors = run.errors


async def _persist_run(session, run: ScenarioRun) -> None:
    from db.models.ml_scenario import MlScenarioRun

    row = await session.get(MlScenarioRun, run.run_id)
    if row is None:
        row = MlScenarioRun(run_id=run.run_id)
        session.add(row)
    _apply_run_to_row(row, run)
    await session.commit()


def persist_scenario_run(run: ScenarioRun) -> None:
    """Persist scenario run to TimescaleDB and write JSON artifact."""
    save_run_artifact(run)
    try:

        async def _persist(session):
            await _persist_run(session, run)

        run_with_db(_persist)
    except Exception as exc:
        logger.warning("Could not persist scenario run to database: %s", exc)


def _row_to_run(row) -> ScenarioRun:
    return ScenarioRun(
        run_id=row.run_id,
        scenario_name=row.scenario_name,
        scenario_definition=dict(row.scenario_definition or {}),
        started_at=row.started_at,
        finished_at=row.finished_at,
        status=row.status,
        impacts=list(row.impacts or []),
        baseline_metrics=dict(row.baseline_metrics or {}),
        scenario_metrics=dict(row.scenario_metrics or {}),
        model_versions=dict(row.model_versions or {}),
        metrics=dict(row.metrics or {}),
        errors=list(row.errors or []),
        warnings=list((row.metrics or {}).get("warnings", [])),
    )


async def _list_runs(session, *, limit: int = 20) -> list[ScenarioRun]:
    from sqlalchemy import select

    from db.models.ml_scenario import MlScenarioRun

    query = (
        select(MlScenarioRun)
        .order_by(MlScenarioRun.started_at.desc())
        .limit(limit)
    )
    result = await session.execute(query)
    rows = result.scalars().all()
    return [_row_to_run(row) for row in rows]


async def _get_run(session, run_id: str) -> ScenarioRun | None:
    from sqlalchemy import select

    from db.models.ml_scenario import MlScenarioRun

    query = select(MlScenarioRun).where(MlScenarioRun.run_id == run_id)
    result = await session.execute(query)
    row = result.scalar_one_or_none()
    return _row_to_run(row) if row else None


def _load_from_artifact(run_id: str) -> ScenarioRun | None:
    artifact = scenario_runs_dir() / f"{run_id}.json"
    if not artifact.exists():
        return None
    data = json.loads(artifact.read_text(encoding="utf-8"))
    return ScenarioRun(
        run_id=data["run_id"],
        scenario_name=data["scenario_name"],
        scenario_definition=data.get("scenario_definition", {}),
        started_at=datetime.fromisoformat(data["started_at"]),
        finished_at=(
            datetime.fromisoformat(data["finished_at"]) if data.get("finished_at") else None
        ),
        status=data.get("status", "success"),
        impacts=data.get("impacts", []),
        baseline_metrics=data.get("baseline_metrics", {}),
        scenario_metrics=data.get("scenario_metrics", {}),
        model_versions=data.get("model_versions", {}),
        metrics=data.get("metrics", {}),
        errors=data.get("errors", []),
        warnings=data.get("warnings", []),
    )


def list_scenario_runs(*, limit: int = 20) -> list[ScenarioRun]:
    try:

        async def _list(session):
            return await _list_runs(session, limit=limit)

        return run_with_db(_list)
    except Exception:
        runs_dir = scenario_runs_dir()
        if not runs_dir.exists():
            return []
        artifacts = sorted(runs_dir.glob("*.json"), reverse=True)[:limit]
        runs: list[ScenarioRun] = []
        for path in artifacts:
            data = json.loads(path.read_text(encoding="utf-8"))
            runs.append(
                ScenarioRun(
                    run_id=data["run_id"],
                    scenario_name=data["scenario_name"],
                    scenario_definition=data.get("scenario_definition", {}),
                    started_at=datetime.fromisoformat(data["started_at"]),
                    finished_at=(
                        datetime.fromisoformat(data["finished_at"])
                        if data.get("finished_at")
                        else None
                    ),
                    status=data.get("status", "success"),
                    impacts=data.get("impacts", []),
                    baseline_metrics=data.get("baseline_metrics", {}),
                    scenario_metrics=data.get("scenario_metrics", {}),
                    model_versions=data.get("model_versions", {}),
                    metrics=data.get("metrics", {}),
                    errors=data.get("errors", []),
                    warnings=data.get("warnings", []),
                ),
            )
        return runs


def get_scenario_run(run_id: str) -> ScenarioRun | None:
    artifact_run = _load_from_artifact(run_id)
    if artifact_run is not None:
        return artifact_run
    try:

        async def _get(session):
            return await _get_run(session, run_id)

        return run_with_db(_get)
    except Exception:
        return None
