import os

import pytest

from db.config import DatabaseSettings, get_database_settings
from db.session import get_async_session


def test_database_settings_reads_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://user:pass@db:5432/app")
    get_database_settings.cache_clear()
    settings = DatabaseSettings()
    assert settings.database_url == "postgresql+asyncpg://user:pass@db:5432/app"
    get_database_settings.cache_clear()


def test_get_async_session_yields_session() -> None:
    async def collect() -> None:
        gen = get_async_session()
        session = await anext(gen)
        assert session is not None
        await gen.aclose()

    import asyncio

    asyncio.run(collect())


@pytest.mark.skipif(
    os.getenv("GEOTWIN_INTEGRATION") != "1",
    reason="Set GEOTWIN_INTEGRATION=1 to run live database checks",
)
def test_ping_database_live() -> None:
    from db.session import ping_database

    import asyncio

    asyncio.run(ping_database())
