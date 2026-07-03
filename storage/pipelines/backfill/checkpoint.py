"""Checkpoint persistence for resumable backfill runs."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

from geotwin_paths import state_dir


@dataclass
class BackfillCheckpoint:
    source: str
    last_completed_at: str | None = None
    slots_completed: int = 0
    slots_failed: int = 0

    @classmethod
    def load(cls, path: Path, source: str) -> BackfillCheckpoint:
        if not path.exists():
            return cls(source=source)
        payload = json.loads(path.read_text(encoding="utf-8"))
        stored = payload.get(source, {})
        return cls(
            source=source,
            last_completed_at=stored.get("last_completed_at"),
            slots_completed=int(stored.get("slots_completed", 0)),
            slots_failed=int(stored.get("slots_failed", 0)),
        )

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload: dict[str, dict[str, object]] = {}
        if path.exists():
            payload = json.loads(path.read_text(encoding="utf-8"))
        payload[self.source] = asdict(self)
        path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def checkpoint_path(name: str = "backfill.json") -> Path:
    return state_dir() / name
