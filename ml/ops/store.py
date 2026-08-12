"""SQLite-backed persistence for experiments, runs, and model versions."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Iterator
from uuid import uuid4

from ml.ops.config import MlOpsSettings, get_mlops_settings
from ml.ops.models import (
    ExperimentRecord,
    ModelStage,
    ModelVersionRecord,
    RunMetricRecord,
    RunRecord,
    RunStatus,
)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS experiments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY,
    experiment_id INTEGER NOT NULL REFERENCES experiments(id),
    run_name TEXT,
    status TEXT NOT NULL,
    parent_run_id TEXT,
    created_at TEXT NOT NULL,
    ended_at TEXT,
    tags_json TEXT NOT NULL DEFAULT '{}',
    params_json TEXT NOT NULL DEFAULT '{}',
    artifact_dir TEXT
);

CREATE TABLE IF NOT EXISTS run_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL REFERENCES runs(id),
    key TEXT NOT NULL,
    value REAL NOT NULL,
    step INTEGER
);

CREATE TABLE IF NOT EXISTS model_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    model_name TEXT NOT NULL,
    version INTEGER NOT NULL,
    run_id TEXT NOT NULL REFERENCES runs(id),
    stage TEXT NOT NULL DEFAULT 'none',
    artifact_dir TEXT NOT NULL,
    metrics_summary_json TEXT NOT NULL DEFAULT '{}',
    manifest_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    promoted_at TEXT,
    promoted_by TEXT,
    UNIQUE(model_name, version)
);

CREATE INDEX IF NOT EXISTS idx_runs_experiment ON runs(experiment_id);
CREATE INDEX IF NOT EXISTS idx_run_metrics_run ON run_metrics(run_id);
CREATE INDEX IF NOT EXISTS idx_model_versions_name ON model_versions(model_name);
"""


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _iso(dt: datetime) -> str:
    return dt.isoformat()


def _parse_dt(value: str | None) -> datetime | None:
    if value is None:
        return None
    return datetime.fromisoformat(value)


class MlOpsStore:
    """Low-level SQLite store for MLOps metadata."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(_SCHEMA)

    @contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def ensure_experiment(self, name: str) -> ExperimentRecord:
        now = _utc_now()
        with self._transaction() as conn:
            row = conn.execute(
                "SELECT id, name, created_at FROM experiments WHERE name = ?",
                (name,),
            ).fetchone()
            if row is not None:
                return ExperimentRecord(
                    id=row["id"],
                    name=row["name"],
                    created_at=_parse_dt(row["created_at"]) or now,
                )
            cursor = conn.execute(
                "INSERT INTO experiments (name, created_at) VALUES (?, ?)",
                (name, _iso(now)),
            )
            return ExperimentRecord(id=int(cursor.lastrowid), name=name, created_at=now)

    def create_run(
        self,
        experiment_name: str,
        *,
        run_name: str | None = None,
        parent_run_id: str | None = None,
        tags: dict[str, str] | None = None,
    ) -> RunRecord:
        experiment = self.ensure_experiment(experiment_name)
        run_id = uuid4().hex
        now = _utc_now()
        with self._transaction() as conn:
            conn.execute(
                """
                INSERT INTO runs (
                    id, experiment_id, run_name, status, parent_run_id,
                    created_at, tags_json, params_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    experiment.id,
                    run_name,
                    RunStatus.RUNNING.value,
                    parent_run_id,
                    _iso(now),
                    json.dumps(tags or {}),
                    json.dumps({}),
                ),
            )
        return RunRecord(
            id=run_id,
            experiment_name=experiment_name,
            run_name=run_name,
            status=RunStatus.RUNNING,
            parent_run_id=parent_run_id,
            created_at=now,
            tags=tags or {},
        )

    def update_run(
        self,
        run_id: str,
        *,
        status: RunStatus | None = None,
        ended_at: datetime | None = None,
        tags: dict[str, str] | None = None,
        params: dict[str, Any] | None = None,
        artifact_dir: str | None = None,
    ) -> None:
        updates: list[str] = []
        values: list[Any] = []
        if status is not None:
            updates.append("status = ?")
            values.append(status.value)
        if ended_at is not None:
            updates.append("ended_at = ?")
            values.append(_iso(ended_at))
        if tags is not None:
            updates.append("tags_json = ?")
            values.append(json.dumps(tags))
        if params is not None:
            updates.append("params_json = ?")
            values.append(json.dumps(params, default=str))
        if artifact_dir is not None:
            updates.append("artifact_dir = ?")
            values.append(artifact_dir)
        if not updates:
            return
        values.append(run_id)
        with self._transaction() as conn:
            conn.execute(
                f"UPDATE runs SET {', '.join(updates)} WHERE id = ?",
                values,
            )

    def log_metrics(
        self,
        run_id: str,
        metrics: dict[str, float],
        *,
        step: int | None = None,
    ) -> None:
        if not metrics:
            return
        with self._transaction() as conn:
            conn.executemany(
                """
                INSERT INTO run_metrics (run_id, key, value, step)
                VALUES (?, ?, ?, ?)
                """,
                [(run_id, key, float(value), step) for key, value in metrics.items()],
            )

    def get_run(self, run_id: str) -> RunRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT r.*, e.name AS experiment_name
                FROM runs r
                JOIN experiments e ON e.id = r.experiment_id
                WHERE r.id = ?
                """,
                (run_id,),
            ).fetchone()
        if row is None:
            return None
        return RunRecord(
            id=row["id"],
            experiment_name=row["experiment_name"],
            run_name=row["run_name"],
            status=RunStatus(row["status"]),
            parent_run_id=row["parent_run_id"],
            created_at=_parse_dt(row["created_at"]) or _utc_now(),
            ended_at=_parse_dt(row["ended_at"]),
            tags=json.loads(row["tags_json"]),
            params=json.loads(row["params_json"]),
            artifact_dir=row["artifact_dir"],
        )

    def list_runs(
        self,
        experiment_name: str | None = None,
        *,
        limit: int = 100,
    ) -> list[RunRecord]:
        query = """
            SELECT r.*, e.name AS experiment_name
            FROM runs r
            JOIN experiments e ON e.id = r.experiment_id
        """
        params: list[Any] = []
        if experiment_name is not None:
            query += " WHERE e.name = ?"
            params.append(experiment_name)
        query += " ORDER BY r.created_at DESC LIMIT ?"
        params.append(limit)
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [
            RunRecord(
                id=row["id"],
                experiment_name=row["experiment_name"],
                run_name=row["run_name"],
                status=RunStatus(row["status"]),
                parent_run_id=row["parent_run_id"],
                created_at=_parse_dt(row["created_at"]) or _utc_now(),
                ended_at=_parse_dt(row["ended_at"]),
                tags=json.loads(row["tags_json"]),
                params=json.loads(row["params_json"]),
                artifact_dir=row["artifact_dir"],
            )
            for row in rows
        ]

    def list_run_metrics(self, run_id: str) -> list[RunMetricRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT run_id, key, value, step
                FROM run_metrics
                WHERE run_id = ?
                ORDER BY COALESCE(step, -1), id
                """,
                (run_id,),
            ).fetchall()
        return [
            RunMetricRecord(
                run_id=row["run_id"],
                key=row["key"],
                value=row["value"],
                step=row["step"],
            )
            for row in rows
        ]

    def next_model_version(self, model_name: str) -> int:
        """Peek next version (non-authoritative; prefer atomic register)."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT MAX(version) AS max_version FROM model_versions WHERE model_name = ?",
                (model_name,),
            ).fetchone()
        current = row["max_version"] if row and row["max_version"] is not None else 0
        return int(current) + 1

    def register_model_version(
        self,
        model_name: str,
        run_id: str,
        *,
        artifact_dir: Path,
        metrics_summary: dict[str, Any],
        manifest: dict[str, Any],
        max_attempts: int = 8,
    ) -> ModelVersionRecord:
        """Allocate version and insert atomically (retries UNIQUE conflicts)."""
        now = _utc_now()
        last_error: Exception | None = None
        for _ in range(max_attempts):
            try:
                with self._transaction() as conn:
                    row = conn.execute(
                        "SELECT MAX(version) AS max_version FROM model_versions WHERE model_name = ?",
                        (model_name,),
                    ).fetchone()
                    current = row["max_version"] if row and row["max_version"] is not None else 0
                    version = int(current) + 1
                    cursor = conn.execute(
                        """
                        INSERT INTO model_versions (
                            model_name, version, run_id, stage, artifact_dir,
                            metrics_summary_json, manifest_json, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            model_name,
                            version,
                            run_id,
                            ModelStage.NONE.value,
                            str(artifact_dir),
                            json.dumps(metrics_summary, default=str),
                            json.dumps(manifest, default=str),
                            _iso(now),
                        ),
                    )
                    record_id = int(cursor.lastrowid)
                return ModelVersionRecord(
                    id=record_id,
                    model_name=model_name,
                    version=version,
                    run_id=run_id,
                    stage=ModelStage.NONE,
                    artifact_dir=str(artifact_dir),
                    metrics_summary=metrics_summary,
                    manifest=manifest,
                    created_at=now,
                )
            except sqlite3.IntegrityError as exc:
                last_error = exc
                continue
        raise RuntimeError(
            f"Failed to register model version for {model_name} after {max_attempts} attempts",
        ) from last_error

    def update_model_version_artifact(
        self,
        record_id: int,
        *,
        artifact_dir: Path,
        manifest: dict[str, Any],
    ) -> ModelVersionRecord | None:
        """Update artifact path/manifest after staging rename."""
        with self._transaction() as conn:
            conn.execute(
                """
                UPDATE model_versions
                SET artifact_dir = ?, manifest_json = ?
                WHERE id = ?
                """,
                (str(artifact_dir), json.dumps(manifest, default=str), record_id),
            )
            row = conn.execute(
                "SELECT * FROM model_versions WHERE id = ?",
                (record_id,),
            ).fetchone()
        if row is None:
            return None
        return self._row_to_version(row)

    def get_model_version(self, model_name: str, version: int) -> ModelVersionRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM model_versions
                WHERE model_name = ? AND version = ?
                """,
                (model_name, version),
            ).fetchone()
        if row is None:
            return None
        return self._row_to_version(row)

    def list_model_versions(
        self,
        model_name: str,
        *,
        limit: int = 100,
    ) -> list[ModelVersionRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM model_versions
                WHERE model_name = ?
                ORDER BY version DESC
                LIMIT ?
                """,
                (model_name, limit),
            ).fetchall()
        return [self._row_to_version(row) for row in rows]

    def get_production_version(self, model_name: str) -> ModelVersionRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM model_versions
                WHERE model_name = ? AND stage = ?
                ORDER BY version DESC
                LIMIT 1
                """,
                (model_name, ModelStage.PRODUCTION.value),
            ).fetchone()
        if row is None:
            return None
        return self._row_to_version(row)

    def set_model_stage(
        self,
        model_name: str,
        version: int,
        stage: ModelStage,
        *,
        promoted_by: str | None = None,
    ) -> ModelVersionRecord:
        now = _utc_now()
        with self._transaction() as conn:
            if stage == ModelStage.PRODUCTION:
                conn.execute(
                    """
                    UPDATE model_versions
                    SET stage = ?
                    WHERE model_name = ? AND stage = ?
                    """,
                    (ModelStage.ARCHIVED.value, model_name, ModelStage.PRODUCTION.value),
                )
            conn.execute(
                """
                UPDATE model_versions
                SET stage = ?, promoted_at = ?, promoted_by = ?
                WHERE model_name = ? AND version = ?
                """,
                (
                    stage.value,
                    _iso(now),
                    promoted_by,
                    model_name,
                    version,
                ),
            )
        record = self.get_model_version(model_name, version)
        if record is None:
            raise ValueError(f"Model version not found: {model_name} v{version}")
        return record

    @staticmethod
    def _row_to_version(row: sqlite3.Row) -> ModelVersionRecord:
        return ModelVersionRecord(
            id=row["id"],
            model_name=row["model_name"],
            version=row["version"],
            run_id=row["run_id"],
            stage=ModelStage(row["stage"]),
            artifact_dir=row["artifact_dir"],
            metrics_summary=json.loads(row["metrics_summary_json"]),
            manifest=json.loads(row["manifest_json"]),
            created_at=_parse_dt(row["created_at"]) or _utc_now(),
            promoted_at=_parse_dt(row["promoted_at"]),
            promoted_by=row["promoted_by"],
        )


_store: MlOpsStore | None = None


def get_store(settings: MlOpsSettings | None = None) -> MlOpsStore:
    global _store
    resolved = settings or get_mlops_settings()
    db_path = resolved.resolve_registry_root() / "registry.db"
    if _store is None or _store.db_path != db_path:
        _store = MlOpsStore(db_path)
    return _store


def reset_store_cache() -> None:
    global _store
    _store = None
