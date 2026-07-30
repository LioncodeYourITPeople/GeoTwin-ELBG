"""Proposal notification pilot scoping — avoid cross-pilot 404s from the bell."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from auth.models import User
from ml.governance.proposals import (
    _notification_pilot_scope_filter,
    _notify_operators_new_proposal,
)


def _municipal(pilot: str) -> User:
    return User(
        sub=f"{pilot}-op",
        username=f"{pilot}.operator",
        roles=frozenset({"municipal-employee"}),
        claims={"iss": f"http://keycloak/realms/{pilot}"},
    )


def test_pilot_scope_filter_uses_allowed_pilots_only() -> None:
    user = _municipal("sandanski")
    clause = _notification_pilot_scope_filter(user)
    compiled = str(clause.compile(compile_kwargs={"literal_binds": True}))
    assert "sandanski" in compiled
    assert "nestos" not in compiled


@pytest.mark.asyncio
async def test_new_proposal_notifications_carry_pilot_case() -> None:
    proposal = MagicMock()
    proposal.proposal_id = "prop-1"
    proposal.pilot_case = "nestos"
    proposal.title = "Air quality risk"
    proposal.summary = "Review needed"

    added: list[object] = []

    class FakeSession:
        def add(self, obj: object) -> None:
            added.append(obj)

    await _notify_operators_new_proposal(FakeSession(), proposal)

    assert len(added) >= 1
    for notification in added:
        assert notification.pilot_case == "nestos"
        assert notification.proposal_id == "prop-1"
        assert notification.notification_type == "proposal_created"
