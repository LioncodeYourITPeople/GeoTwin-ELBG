from collections.abc import AsyncGenerator
import os

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from db.config import get_database_settings

_settings = get_database_settings()

_use_null_pool = os.getenv("GEOTWIN_DB_NULLPOOL", "").lower() in {"1", "true", "yes", "on"}

_engine_kwargs: dict = {
    "echo": _settings.echo_sql,
    "future": True,
}
if _use_null_pool:
    _engine_kwargs["poolclass"] = NullPool

engine = create_async_engine(_settings.database_url, **_engine_kwargs)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False,
)


async def get_async_session() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session


async def ping_database() -> None:
    async with engine.connect() as connection:
        await connection.execute(text("SELECT 1"))
