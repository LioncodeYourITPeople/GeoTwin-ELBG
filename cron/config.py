from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path


def repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def state_dir(root: Path | None = None) -> Path:
    return (root or repo_root()) / ".geotwin"


def pid_file(root: Path | None = None) -> Path:
    return state_dir(root) / "cron.pid"


def log_file(root: Path | None = None) -> Path:
    return state_dir(root) / "cron.log"


def poll_interval_seconds() -> float:
    raw = os.getenv("GEOTWIN_CRON_POLL_SECONDS", "30")
    return max(5.0, float(raw))


def timezone_name() -> str:
    return os.getenv("GEOTWIN_CRON_TZ", "UTC")


@dataclass(frozen=True, slots=True)
class RuntimePaths:
    root: Path
    python: Path
    pid_path: Path
    log_path: Path


def resolve_runtime(python: str | None = None) -> RuntimePaths:
    root = repo_root()
    interpreter = Path(python) if python else Path(os.environ.get("GEOTWIN_PYTHON", root / ".venv" / "bin" / "python"))
    if not interpreter.is_file():
        interpreter = Path(sys.executable)

    return RuntimePaths(
        root=root,
        python=interpreter,
        pid_path=pid_file(root),
        log_path=log_file(root),
    )


def build_pythonpath(root: Path) -> str:
    entries = [str(root), str(root / "storage")]
    existing = os.environ.get("PYTHONPATH", "")
    if existing:
        entries.append(existing)
    return ":".join(entries)


def load_env_file(root: Path) -> dict[str, str]:
    """Load KEY=VALUE pairs from the repo .env for subprocess inheritance."""
    env_path = root / ".env"
    if not env_path.is_file():
        return {}

    values: dict[str, str] = {}
    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def runtime_env(root: Path) -> dict[str, str]:
    env = os.environ.copy()
    env.update(load_env_file(root))
    env["GEOTWIN_ROOT"] = str(root)
    env["PYTHONPATH"] = build_pythonpath(root)

    if env.get("DATABASE_URL", "").find("@postgres:") >= 0:
        env["DATABASE_URL"] = env["DATABASE_URL"].replace("@postgres:", "@localhost:")
    if env.get("GARAGE_S3_ENDPOINT", "").find("//garage:") >= 0:
        env["GARAGE_S3_ENDPOINT"] = env["GARAGE_S3_ENDPOINT"].replace("//garage:", "//localhost:")
    if env.get("SCORPIO_URL", "").find("//scorpio:") >= 0:
        env["SCORPIO_URL"] = env["SCORPIO_URL"].replace("//scorpio:", "//localhost:")
    return env
