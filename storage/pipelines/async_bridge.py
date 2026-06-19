"""Sync wrappers for async storage and broker services used by Bonobo nodes."""

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any, TypeVar

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from db.config import get_database_settings

T = TypeVar("T")


def run_async(coro: Awaitable[T]) -> T:
    """Run a coroutine from a synchronous Bonobo node."""
    return asyncio.run(coro)


async def run_with_pipeline_session(
    callback: Callable[[AsyncSession], Awaitable[T]],
) -> T:
    """Run async work with an engine/session tied to the current event loop.

    Bonobo may invoke load nodes multiple times via ``asyncio.run()``, each time
    creating a new loop. The app-wide ``db.session.engine`` must not be reused
    across those calls.
    """
    settings = get_database_settings()
    engine = create_async_engine(
        settings.database_url,
        echo=settings.echo_sql,
        future=True,
    )
    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
        autocommit=False,
    )
    try:
        async with session_factory() as session:
            return await callback(session)
    finally:
        await engine.dispose()


def run_pipeline_async(callback: Callable[[AsyncSession], Awaitable[T]]) -> T:
    """Sync entry point: fresh DB pool per Bonobo row."""
    return run_async(run_with_pipeline_session(callback))
