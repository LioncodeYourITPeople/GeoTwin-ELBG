# tasks — GeoTwin-specific Procrastinate blueprints

Twin-specific background tasks live here. The portable [`vendor/jobs/`](../vendor/jobs/) kit handles
connectors, worker CLI, and FastAPI lifespan wiring; this package registers what
GeoTwin actually runs.

## Layout

| File | Role |
|------|------|
| [`app.py`](app.py) | Lazy singleton Procrastinate app (`get_app()` / `app` proxy) |
| [`abort.py`](abort.py) | `raise_if_aborted` / `asyncio_run_guarded` for cooperative cancel |
| [`scenarios.py`](scenarios.py) | What-if scenario run task (`execute_scenario_run`) |
| [`email.py`](email.py) | Email delivery (`send_email_delivery`; legacy `send_notification_email`) |

## Adding a task

1. Create a module with a `procrastinate.Blueprint` and `@blueprint.task` functions.
2. Register it in `app.py`:

```python
from vendor.jobs.factory import create_app
from tasks.my_module import my_bp

_app = create_app(
    blueprints=[(scenarios_bp, "scenarios"), (my_bp, "my_namespace")],
    import_paths=["tasks.scenarios", "tasks.my_module"],
)
```

3. Defer from REST/TM routes with small JSON payloads (IDs, not large blobs).
4. Long-running tasks should use `pass_context=True`, call `raise_if_aborted(context)` at checkpoints, and re-raise `JobAborted` (use `asyncio_run_guarded` inside `asyncio.run` for async work).
5. Keep domain persistence in existing tables/files — the queue only orchestrates work.

## Aquaguard

Replace this entire `tasks/` directory with Aquaguard-specific blueprints. Copy
[`vendor/jobs/`](../vendor/jobs/) unchanged and set `JOBS_APP=tasks.app:app`.
