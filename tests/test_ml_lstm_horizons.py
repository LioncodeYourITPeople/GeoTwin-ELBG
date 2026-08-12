"""Tests for LSTM forecast horizon resolution."""

from __future__ import annotations

from ml.inference.lstm import freq_to_step_hours, resolve_forecast_horizons


def test_resolve_forecast_horizons_keeps_supported_values() -> None:
    resolved, warnings = resolve_forecast_horizons((48, 72), forecast_steps=12)
    assert resolved == (48, 72)
    assert warnings == []


def test_resolve_forecast_horizons_falls_back_to_model_capacity() -> None:
    resolved, warnings = resolve_forecast_horizons((48, 72), forecast_steps=4)
    assert resolved == (24,)
    assert any("72h" in warning for warning in warnings)
    assert any("using 24h" in warning.lower() for warning in warnings)


def test_freq_to_step_hours_parses_common_freqs() -> None:
    assert freq_to_step_hours("6h") == 6
    assert freq_to_step_hours("3h") == 3
    assert freq_to_step_hours("1h") == 1
    assert freq_to_step_hours(None) == 6
    assert freq_to_step_hours("bogus") == 6


def test_resolve_forecast_horizons_respects_step_hours() -> None:
    # With 3h steps and 8 forecast steps, max horizon is 24h.
    resolved, warnings = resolve_forecast_horizons(
        (24, 48),
        forecast_steps=8,
        step_hours=3,
    )
    assert resolved == (24,)
    assert any("48h" in warning for warning in warnings)
    # 24h / 3h = step 8, which is within capacity.
    assert 24 in resolved
