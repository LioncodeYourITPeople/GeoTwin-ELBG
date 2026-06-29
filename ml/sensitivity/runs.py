"""Sensitivity study persistence."""

from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from geotwin_paths import sensitivity_studies_dir

StudyStatus = Literal["running", "success", "partial", "failed"]


@dataclass
class SensitivityStudy:
    study_id: str
    name: str
    started_at: datetime
    finished_at: datetime | None = None
    status: StudyStatus = "running"
    problem: dict[str, Any] = field(default_factory=dict)
    methods: list[str] = field(default_factory=list)
    oat_result: dict[str, Any] | None = None
    sobol_result: dict[str, Any] | None = None
    quantified_impacts: list[dict[str, Any]] = field(default_factory=list)
    rankings: list[dict[str, Any]] = field(default_factory=list)
    summary: dict[str, Any] = field(default_factory=dict)
    metrics: dict[str, Any] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @classmethod
    def start(cls, name: str, problem: dict[str, Any], methods: list[str]) -> SensitivityStudy:
        return cls(
            study_id=str(uuid.uuid4()),
            name=name,
            started_at=datetime.now(UTC),
            problem=problem,
            methods=methods,
        )

    def finish(self, status: StudyStatus) -> None:
        self.status = status
        self.finished_at = datetime.now(UTC)
        if self.started_at and self.finished_at:
            duration_ms = int((self.finished_at - self.started_at).total_seconds() * 1000)
            self.metrics["duration_ms"] = duration_ms

    def artifact_path(self, root: Path | None = None) -> Path:
        return sensitivity_studies_dir(root) / f"{self.study_id}.json"

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["started_at"] = self.started_at.isoformat()
        payload["finished_at"] = self.finished_at.isoformat() if self.finished_at else None
        return payload


def save_study_artifact(study: SensitivityStudy, root: Path | None = None) -> Path:
    path = study.artifact_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(study.to_dict(), indent=2), encoding="utf-8")
    return path


def _load_from_artifact(study_id: str) -> SensitivityStudy | None:
    artifact = sensitivity_studies_dir() / f"{study_id}.json"
    if not artifact.exists():
        return None
    data = json.loads(artifact.read_text(encoding="utf-8"))
    return SensitivityStudy(
        study_id=data["study_id"],
        name=data["name"],
        started_at=datetime.fromisoformat(data["started_at"]),
        finished_at=(
            datetime.fromisoformat(data["finished_at"]) if data.get("finished_at") else None
        ),
        status=data.get("status", "success"),
        problem=data.get("problem", {}),
        methods=data.get("methods", []),
        oat_result=data.get("oat_result"),
        sobol_result=data.get("sobol_result"),
        quantified_impacts=data.get("quantified_impacts", []),
        rankings=data.get("rankings", []),
        summary=data.get("summary", {}),
        metrics=data.get("metrics", {}),
        errors=data.get("errors", []),
        warnings=data.get("warnings", []),
    )


def persist_sensitivity_study(study: SensitivityStudy) -> Path:
    return save_study_artifact(study)


def get_sensitivity_study(study_id: str) -> SensitivityStudy | None:
    return _load_from_artifact(study_id)


def list_sensitivity_studies(*, limit: int = 20) -> list[SensitivityStudy]:
    studies_dir = sensitivity_studies_dir()
    if not studies_dir.exists():
        return []
    artifacts = sorted(studies_dir.glob("*.json"), reverse=True)[:limit]
    studies: list[SensitivityStudy] = []
    for path in artifacts:
        data = json.loads(path.read_text(encoding="utf-8"))
        studies.append(
            SensitivityStudy(
                study_id=data["study_id"],
                name=data["name"],
                started_at=datetime.fromisoformat(data["started_at"]),
                finished_at=(
                    datetime.fromisoformat(data["finished_at"])
                    if data.get("finished_at")
                    else None
                ),
                status=data.get("status", "success"),
                problem=data.get("problem", {}),
                methods=data.get("methods", []),
                oat_result=data.get("oat_result"),
                sobol_result=data.get("sobol_result"),
                quantified_impacts=data.get("quantified_impacts", []),
                rankings=data.get("rankings", []),
                summary=data.get("summary", {}),
                metrics=data.get("metrics", {}),
                errors=data.get("errors", []),
                warnings=data.get("warnings", []),
            ),
        )
    return studies
