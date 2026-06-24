"""Sync wrappers for async DB and Garage access from the dataset builder."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import TypeVar

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from db.config import get_database_settings

T = TypeVar("T")


def run_async(coro: Awaitable[T]) -> T:
    return asyncio.run(coro)


async def run_with_session(callback: Callable[[AsyncSession], Awaitable[T]]) -> T:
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


def run_with_db(callback: Callable[[AsyncSession], Awaitable[T]]) -> T:
    return run_async(run_with_session(callback))
