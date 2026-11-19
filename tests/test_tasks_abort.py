from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest
from procrastinate.exceptions import JobAborted

from tasks.abort import raise_if_aborted, run_async_guarded


def test_raise_if_aborted_when_not_requested() -> None:
    context = SimpleNamespace(should_abort=lambda: False)
    raise_if_aborted(context)  # type: ignore[arg-type]


def test_raise_if_aborted_when_requested() -> None:
    context = SimpleNamespace(should_abort=lambda: True)
    with pytest.raises(JobAborted):
        raise_if_aborted(context)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_run_async_guarded_completes() -> None:
    context = SimpleNamespace(should_abort=lambda: False)

    async def work() -> str:
        await asyncio.sleep(0.05)
        return "done"

    assert await run_async_guarded(context, work()) == "done"  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_run_async_guarded_aborts() -> None:
    seen = {"n": 0}

    def should_abort() -> bool:
        seen["n"] += 1
        return seen["n"] > 2

    context = SimpleNamespace(should_abort=should_abort)

    async def work() -> str:
        await asyncio.sleep(10)
        return "never"

    with pytest.raises(JobAborted):
        await run_async_guarded(context, work())  # type: ignore[arg-type]