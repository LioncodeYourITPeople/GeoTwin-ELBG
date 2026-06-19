import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "storage"))
sys.path.insert(0, str(ROOT / "rest"))


@pytest.fixture
async def fresh_db_engine():
    """Reset the async engine pool so connections use the current event loop."""
    from db.session import engine

    await engine.dispose()
    yield engine
    await engine.dispose()
