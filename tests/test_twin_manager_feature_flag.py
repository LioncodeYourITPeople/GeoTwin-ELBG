"""Twin Manager mount controlled by TWIN_MANAGER_ENABLED."""

from __future__ import annotations

import pytest

from app.core.config import Settings


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (None, False),
        ("false", False),
        ("0", False),
        ("true", True),
        ("1", True),
        ("yes", True),
    ],
)
def test_twin_manager_enabled_env_parsing(
    monkeypatch: pytest.MonkeyPatch,
    raw: str | None,
    expected: bool,
) -> None:
    if raw is None:
        monkeypatch.delenv("TWIN_MANAGER_ENABLED", raising=False)
    else:
        monkeypatch.setenv("TWIN_MANAGER_ENABLED", raw)
    settings = Settings()
    assert settings.twin_manager_enabled is expected