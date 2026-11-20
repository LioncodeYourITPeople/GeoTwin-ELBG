"""Read tail of the Procrastinate worker log file."""

from __future__ import annotations

import re
from pathlib import Path

from geotwin_paths import relative_path
from vendor.jobs.runtime import resolve_worker_paths

JOB_ID_LINE = re.compile(r"job_id\s*=\s*(?P<id>\d+)")


def worker_log_path() -> Path:
    return resolve_worker_paths().log_path


def tail_log_file(
    path: Path,
    *,
    max_bytes: int = 256_000,
    max_lines: int = 500,
) -> tuple[list[str], bool]:
    """Return the last lines of a log file (up to ``max_lines`` within ``max_bytes``)."""
    if max_lines <= 0:
        return [], False
    if not path.is_file():
        return [], False

    size = path.stat().st_size
    read_size = min(size, max_bytes)
    truncated_by_bytes = size > max_bytes

    with path.open("rb") as handle:
        if read_size < size:
            handle.seek(size - read_size)
        raw = handle.read(read_size)

    text = raw.decode("utf-8", errors="replace")
    if read_size < size and "\n" in text:
        text = text.split("\n", 1)[-1]

    lines = text.splitlines()
    if len(lines) > max_lines:
        lines = lines[-max_lines:]
        truncated = True
    else:
        truncated = truncated_by_bytes

    return lines, truncated


def filter_lines_for_job(lines: list[str], job_id: int) -> list[str]:
    token = str(job_id)
    matched: list[str] = []
    for line in lines:
        found = JOB_ID_LINE.search(line)
        if found and found.group("id") == token:
            matched.append(line)
    return matched


def read_worker_log_tail(*, max_lines: int = 300) -> tuple[str, list[str], bool]:
    path = worker_log_path()
    lines, truncated = tail_log_file(path, max_lines=max_lines)
    return relative_path(path), lines, truncated


def read_job_log_tail(
    job_id: int,
    *,
    scan_lines: int = 2000,
    return_lines: int = 200,
) -> tuple[str, list[str], bool]:
    path = worker_log_path()
    lines, truncated = tail_log_file(path, max_lines=scan_lines)
    filtered = filter_lines_for_job(lines, job_id)
    if len(filtered) > return_lines:
        filtered = filtered[-return_lines:]
    return relative_path(path), filtered, truncated