"""Cooperative job abortion for Procrastinate sync/async worker tasks."""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Coroutine
from typing import Any, TypeVar

import procrastinate
from procrastinate.exceptions import JobAborted

T = TypeVar("T")

_POLL_INTERVAL_S = 0.25


def raise_if_aborted(context: procrastinate.JobContext) -> None:
    """Raise :class:`JobAborted` when the user requested cancellation."""
    if context.should_abort():
        raise JobAborted()


async def run_async_guarded(
    context: procrastinate.JobContext,
    coro: Coroutine[Any, Any, T],
) -> T:
    """
    Run ``coro`` until it completes or ``context.should_abort()`` becomes true.

    Used inside ``asyncio.run()`` from synchronous Procrastinate tasks so in-flight
    async work can stop when the job queue marks an abort request.
    """

    async def poll() -> None:
        try:
            while True:
                await asyncio.sleep(_POLL_INTERVAL_S)
                if context.should_abort():
                    raise JobAborted()
        except asyncio.CancelledError:
            raise

    poll_task = asyncio.create_task(poll())
    main_task = asyncio.create_task(coro)
    try:
        done, pending = await asyncio.wait(
            {main_task, poll_task},
            return_when=asyncio.FIRST_COMPLETED,
        )
        for task in pending:
            task.cancel()
        for task in pending:
            with contextlib.suppress(asyncio.CancelledError):
                await task
        if main_task in done:
            exc = main_task.exception()
            if exc is not None:
                raise exc
            return main_task.result()
        exc = poll_task.exception()
        if exc is not None:
            raise exc
        raise JobAborted()
    finally:
        if not poll_task.done():
            poll_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await poll_task
        if not main_task.done():
            main_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await main_task


def asyncio_run_guarded(
    context: procrastinate.JobContext,
    coro: Coroutine[Any, Any, T],
) -> T:
    """``asyncio.run(run_async_guarded(context, coro))``."""
    return asyncio.run(run_async_guarded(context, coro))