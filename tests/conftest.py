import os
import sys
from pathlib import Path

# Twin Manager routes default OFF in production; tests expect them on.
os.environ.setdefault("TWIN_MANAGER_ENABLED", "true")

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "storage"))
sys.path.insert(0, str(ROOT / "rest"))


@pytest.fixture(autouse=True)
def _reset_db_pool():
    """Empty the async engine pool before each test.

    TestClient runs each request in a fresh event loop, but the default pool
    reuses asyncpg connections that are bound to the loop that created them.
    dispose(close=False) swaps in a new empty pool without closing the old
    (possibly cross-loop) connections, so the next DB call opens a fresh
    connection on the current loop.
    """
    try:
        from db.session import engine
    except Exception:
        yield
        return

    engine.sync_engine.dispose(close=False)
    yield


@pytest.fixture
async def fresh_db_engine():
    """Reset the async engine pool so connections use the current event loop."""
    from db.session import engine

    await engine.dispose()
    yield engine
