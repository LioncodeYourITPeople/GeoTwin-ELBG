"""Tests for LSTM forecast horizon resolution."""

from __future__ import annotations

from ml.inference.lstm import resolve_forecast_horizons


def test_resolve_forecast_horizons_keeps_supported_values() -> None:
    resolved, warnings = resolve_forecast_horizons((48, 72), forecast_steps=12)
    assert resolved == (48, 72)
    assert warnings == []


def test_resolve_forecast_horizons_falls_back_to_model_capacity() -> None:
    resolved, warnings = resolve_forecast_horizons((48, 72), forecast_steps=4)
    assert resolved == (24,)
    assert any("72h" in warning for warning in warnings)
    assert any("using 24h" in warning.lower() for warning in warnings)
