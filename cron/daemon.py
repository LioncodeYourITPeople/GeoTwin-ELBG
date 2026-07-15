from __future__ import annotations

import logging
import os
import signal
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from cron.config import (
    RuntimePaths,
    poll_interval_seconds,
    resolve_runtime,
    runtime_env,
    state_dir,
)
from cron.schedules import GDPR_JOBS, GdprJob, INGESTION_JOBS, IngestionJob, is_due, next_run

logger = logging.getLogger(__name__)


class SchedulerError(Exception):
    pass


def _configure_logging(log_path: Path, *, foreground: bool) -> None:
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout if foreground else open(log_path, "a", encoding="utf-8"))]
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=handlers,
        force=True,
    )


def read_pid(pid_path: Path) -> int | None:
    if not pid_path.is_file():
        return None
    try:
        return int(pid_path.read_text(encoding="utf-8").strip())
    except ValueError:
        return None


def is_running(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def write_pid(pid_path: Path) -> None:
    pid_path.parent.mkdir(parents=True, exist_ok=True)
    pid_path.write_text(str(os.getpid()), encoding="utf-8")


def remove_pid(pid_path: Path) -> None:
    if pid_path.is_file():
        pid_path.unlink()


# 😈
def daemonize(log_path: Path) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)

    if os.fork() > 0:
        raise SystemExit(0)

    os.setsid()

    if os.fork() > 0:
        raise SystemExit(0)

    with open(log_path, "a", encoding="utf-8") as log_handle:
        os.dup2(log_handle.fileno(), sys.stdout.fileno())
        os.dup2(log_handle.fileno(), sys.stderr.fileno())

    os.chdir("/")
    os.umask(0o022)


class GeoTwinScheduler:
    def __init__(self, paths: RuntimePaths) -> None:
        self.paths = paths
        self.env = runtime_env(paths.root)
        self.last_run: dict[str, datetime] = {}
        self.running: dict[str, subprocess.Popen[bytes]] = {}
        self._initialized = False

    def _init_last_run(self, now: datetime) -> None:
        if self._initialized:
            return
        for job in INGESTION_JOBS:
            self.last_run[job.job_id] = now
        for job in GDPR_JOBS:
            self.last_run[job.job_id] = now
        self._initialized = True
        logger.info("Scheduler armed; next runs will follow cron expressions (UTC)")

    def _reap_finished(self) -> None:
        finished: list[str] = []
        for job_id, process in self.running.items():
            code = process.poll()
            if code is None:
                continue
            finished.append(job_id)
            if code == 0:
                logger.info("Job %s finished successfully", job_id)
            else:
                logger.error("Job %s failed with exit code %s", job_id, code)

        for job_id in finished:
            self.running.pop(job_id, None)

    def _job_command(self, job: IngestionJob) -> list[str]:
        if job.runner == "ml":
            return [str(self.paths.python), "-m", "ml", job.graph, *job.args]
        if job.runner == "report":
            return [str(self.paths.python), "-m", "reports", job.graph, *job.args]
        return [str(self.paths.python), "-m", "pipelines.run", job.graph]

    def _gdpr_command(self, job: GdprJob) -> list[str]:
        return [str(self.paths.python), str(self.paths.root / "cron" / "gdpr_retention.py")]

    def _start_subprocess(
        self,
        job_id: str,
        command: list[str],
        *,
        label: str,
    ) -> None:
        if job_id in self.running:
            logger.warning("Skipping %s — previous run still in progress", job_id)
            return

        logger.info("Starting job %s (%s)", job_id, label)
        log_handle = open(self.paths.log_path, "a", encoding="utf-8")
        process = subprocess.Popen(
            command,
            cwd=self.paths.root,
            env=self.env,
            stdout=log_handle,
            stderr=subprocess.STDOUT,
        )
        self.running[job_id] = process
        self.last_run[job_id] = datetime.now(UTC)

    def _start_ingestion_job(self, job: IngestionJob) -> None:
        self._start_subprocess(job.job_id, self._job_command(job), label=job.graph)

    def _start_gdpr_job(self, job: GdprJob) -> None:
        self._start_subprocess(job.job_id, self._gdpr_command(job), label=job.description)

    def tick(self, now: datetime | None = None) -> None:
        current = now or datetime.now(UTC)
        self._init_last_run(current)
        self._reap_finished()

        for job in INGESTION_JOBS:
            last = self.last_run.get(job.job_id)
            if last is None or not is_due(job.schedule, now=current, last_run=last):
                continue
            self._start_ingestion_job(job)

        for job in GDPR_JOBS:
            last = self.last_run.get(job.job_id)
            if last is None or not is_due(job.schedule, now=current, last_run=last):
                continue
            self._start_gdpr_job(job)

    def run_once(self, job: IngestionJob, *, wait: bool = True) -> int:
        logger.info("Running job once: %s (%s)", job.job_id, job.graph)
        completed = subprocess.run(
            self._job_command(job),
            cwd=self.paths.root,
            env=self.env,
            check=False,
        )
        if wait:
            return completed.returncode
        return completed.returncode

    def run_gdpr_once(self, job: GdprJob, *, wait: bool = True) -> int:
        logger.info("Running GDPR job once: %s", job.job_id)
        completed = subprocess.run(
            self._gdpr_command(job),
            cwd=self.paths.root,
            env=self.env,
            check=False,
        )
        if wait:
            return completed.returncode
        return completed.returncode

    def run_forever(self) -> None:
        logger.info(
            "GeoTwin scheduler started (poll=%ss, ingestion=%s, gdpr=%s)",
            poll_interval_seconds(),
            len(INGESTION_JOBS),
            len(GDPR_JOBS),
        )
        for job in INGESTION_JOBS:
            logger.info(
                "  [ingest] %-9s %-18s %s — %s",
                job.job_id,
                job.schedule,
                job.graph,
                job.description,
            )
        for job in GDPR_JOBS:
            logger.info(
                "  [gdpr]   %-9s %-18s %s",
                job.job_id,
                job.schedule,
                job.description,
            )

        stop = False

        def handle_stop(signum: int, _frame: object) -> None:
            nonlocal stop
            logger.info("Received signal %s, shutting down", signum)
            stop = True

        signal.signal(signal.SIGTERM, handle_stop)
        signal.signal(signal.SIGINT, handle_stop)

        while not stop:
            self.tick()
            time.sleep(poll_interval_seconds())

        for job_id, process in list(self.running.items()):
            logger.info("Terminating in-flight job %s", job_id)
            process.terminate()

        logger.info("Scheduler stopped")


IngestionScheduler = GeoTwinScheduler


def start_scheduler(*, foreground: bool, python: str | None = None) -> None:
    paths = resolve_runtime(python)
    existing_pid = read_pid(paths.pid_path)
    if existing_pid is not None and is_running(existing_pid):
        raise SchedulerError(
            f"Scheduler already running (pid {existing_pid}). "
            f"Stop it with: python -m cron stop",
        )

    if existing_pid is not None:
        remove_pid(paths.pid_path)

    if not foreground:
        paths.log_path.parent.mkdir(parents=True, exist_ok=True)
        print(f"Starting GeoTwin ingestion scheduler in background (log: {paths.log_path})")
        daemonize(paths.log_path)

    _configure_logging(paths.log_path, foreground=foreground)
    write_pid(paths.pid_path)

    try:
        IngestionScheduler(paths).run_forever()
    finally:
        remove_pid(paths.pid_path)


def stop_scheduler() -> None:
    paths = resolve_runtime()
    pid = read_pid(paths.pid_path)
    if pid is None:
        raise SchedulerError("Scheduler is not running (no pid file)")

    if not is_running(pid):
        remove_pid(paths.pid_path)
        raise SchedulerError(f"Scheduler is not running (stale pid {pid})")

    os.kill(pid, signal.SIGTERM)

    deadline = time.time() + 10
    while time.time() < deadline:
        if not is_running(pid):
            remove_pid(paths.pid_path)
            return
        time.sleep(0.2)

    os.kill(pid, signal.SIGKILL)
    remove_pid(paths.pid_path)


def scheduler_status() -> dict[str, object]:
    paths = resolve_runtime()
    pid = read_pid(paths.pid_path)
    running = pid is not None and is_running(pid)
    now = datetime.now(UTC)

    jobs = []
    for job in INGESTION_JOBS:
        jobs.append(
            {
                "job_id": job.job_id,
                "kind": "ingestion",
                "graph": job.graph,
                "schedule": job.schedule,
                "source": job.source,
                "description": job.description,
                "next_run": next_run(job.schedule, after=now).isoformat(),
                "last_run": None,
            },
        )
    for job in GDPR_JOBS:
        jobs.append(
            {
                "job_id": job.job_id,
                "kind": "gdpr",
                "schedule": job.schedule,
                "description": job.description,
                "next_run": next_run(job.schedule, after=now).isoformat(),
                "last_run": None,
            },
        )

    return {
        "running": running,
        "pid": pid if running else None,
        "log_file": str(paths.log_path),
        "state_dir": str(state_dir(paths.root)),
        "poll_seconds": poll_interval_seconds(),
        "timezone": "UTC",
        "jobs": jobs,
    }
