"""Runtime paths for the jobs worker daemon (portable, no domain imports)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def repo_root() -> Path:
    for key in (
        "JOBS_REPO_ROOT",
        "GEOTWIN_ROOT",
        "AQUAGUARD_ROOT",
        "AILIFT_ROOT",
        "PERTOURISM_ROOT",
    ):
        value = os.getenv(key)
        if value:
            return Path(value)
    return Path.cwd()


def state_dir() -> Path:
    """Return the directory for worker PID/log files."""
    explicit = os.getenv("JOBS_STATE_DIR")
    if explicit:
        return Path(explicit)
    state_name = os.getenv("JOBS_STATE_NAME", ".geotwin")
    return repo_root() / state_name


def pid_file() -> Path:
    return state_dir() / "jobs.pid"


def log_file() -> Path:
    return state_dir() / "jobs.log"


@dataclass(frozen=True, slots=True)
class WorkerPaths:
    pid_path: Path
    log_path: Path


def resolve_worker_paths() -> WorkerPaths:
    directory = state_dir()
    directory.mkdir(parents=True, exist_ok=True)
    return WorkerPaths(pid_path=pid_file(), log_path=log_file())


def display_state_path(path: os.PathLike[str] | str) -> str:
    """Short path for UI (e.g. ``.geotwin/jobs.log``), not the absolute filesystem path."""
    normalized = str(path).replace("\\", "/")
    state_name = os.getenv("JOBS_STATE_NAME", ".geotwin").strip("/")
    for marker in (f"/{state_name}/", f"{state_name}/"):
        idx = normalized.find(marker)
        if idx >= 0:
            start = idx + 1 if marker.startswith("/") else idx
            return normalized[start:]
    return Path(normalized).name
