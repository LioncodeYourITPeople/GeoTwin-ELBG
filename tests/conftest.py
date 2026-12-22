import os
import sys
from pathlib import Path

# Twin Manager routes default OFF in production; tests expect them on.
os.environ.setdefault("TWIN_MANAGER_ENABLED", "true")
# `.env` is exported by Make; force the default test profile unless integrating.
if os.getenv("GEOTWIN_INTEGRATION") != "1":
    os.environ["EDC_ENABLED"] = "false"
else:
    os.environ.setdefault("EDC_ENABLED", "false")
# Avoid exhausting Postgres max_connections during full pytest runs.
os.environ.setdefault("GEOTWIN_DB_NULLPOOL", "true")

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "storage"))
sys.path.insert(0, str(ROOT / "rest"))

from geotwin_paths import apply_vendor_env

apply_vendor_env()


@pytest.fixture(autouse=True)
def _offline_postgres_stubs(monkeypatch):
    """Avoid localhost:5432 connection errors when Postgres is not up locally."""
    from offline_stubs import apply_offline_patches

    apply_offline_patches(monkeypatch)


@pytest.fixture(autouse=True)
def _reset_db_pool():
    """Empty the async engine pool before each test.

    TestClient runs each request in a fresh event loop. With ``GEOTWIN_DB_NULLPOOL``,
    each request opens and closes a connection; otherwise dispose the pool so
    connections are released to Postgres (before and after each test).
    """
    try:
        from db.session import engine
    except Exception:
        yield
        return

    engine.sync_engine.dispose()
    yield
    engine.sync_engine.dispose()


@pytest.fixture
async def fresh_db_engine():
    """Reset the async engine pool so connections use the current event loop."""
    from db.session import engine

    await engine.dispose()
    yield engine
