"""Tests for sensitivity confidence interval computation."""

from __future__ import annotations

from ml.sensitivity.intervals import ImpactInterval, compute_impact_intervals, compute_interval


def test_compute_interval_returns_none_for_single_sample() -> None:
    result = compute_interval((5.0,), "delta_pm25_pct", 5.0)
    assert result is None


def test_compute_interval_returns_none_for_none_samples() -> None:
    result = compute_interval(None, "delta_pm25_pct", 5.0)
    assert result is None


def test_compute_interval_minmax_for_two_samples() -> None:
    result = compute_interval((-10.0, -5.0), "delta_pm25_pct", -7.5)
    assert result is not None
    assert result.lower == -10.0
    assert result.upper == -5.0
    assert result.method == "minmax"
    assert result.n_samples == 2
    assert result.point == -7.5


def test_compute_interval_minmax_for_three_samples() -> None:
    samples = (-12.0, -8.0, -6.0)
    result = compute_interval(samples, "delta_pm25_pct", -8.67)
    assert result is not None
    assert result.lower == -12.0
    assert result.upper == -6.0
    assert result.method == "minmax"
    assert result.n_samples == 3


def test_compute_interval_percentile_for_five_samples() -> None:
    samples = (-15.0, -12.0, -10.0, -8.0, -5.0)
    result = compute_interval(samples, "delta_pm25_pct", -10.0)
    assert result is not None
    assert result.method == "percentile"
    assert result.n_samples == 5
    assert result.level == 0.95
    assert result.lower <= -10.0
    assert result.upper >= -10.0
    assert result.lower >= -15.0
    assert result.upper <= -5.0


def test_compute_interval_percentile_for_ten_samples() -> None:
    samples = tuple(float(i) for i in range(1, 11))
    result = compute_interval(samples, "delta_pm25", 5.5)
    assert result is not None
    assert result.method == "percentile"
    assert result.n_samples == 10
    assert result.lower >= 1.0
    assert result.upper <= 10.0


def test_compute_interval_handles_identical_samples() -> None:
    samples = (-5.0, -5.0, -5.0, -5.0)
    result = compute_interval(samples, "delta_pm25_pct", -5.0)
    assert result is not None
    assert result.lower == -5.0
    assert result.upper == -5.0
    assert result.n_samples == 4


def test_compute_impact_intervals_returns_both_metrics() -> None:
    pct_samples = (-10.0, -8.0, -6.0, -4.0)
    abs_samples = (-3.0, -2.5, -2.0, -1.5)
    intervals = compute_impact_intervals(
        pm25_pct_samples=pct_samples,
        pm25_abs_samples=abs_samples,
        point_pm25_pct=-7.0,
        point_pm25_abs=-2.25,
    )
    assert len(intervals) == 2
    metrics = {iv.metric for iv in intervals}
    assert "delta_pm25_pct" in metrics
    assert "delta_pm25" in metrics


def test_compute_impact_intervals_returns_single_when_only_pct() -> None:
    intervals = compute_impact_intervals(
        pm25_pct_samples=(-10.0, -8.0),
        pm25_abs_samples=None,
        point_pm25_pct=-9.0,
        point_pm25_abs=0.0,
    )
    assert len(intervals) == 1
    assert intervals[0].metric == "delta_pm25_pct"


def test_compute_impact_intervals_empty_when_no_samples() -> None:
    intervals = compute_impact_intervals(
        pm25_pct_samples=None,
        pm25_abs_samples=None,
        point_pm25_pct=None,
        point_pm25_abs=0.0,
    )
    assert len(intervals) == 0


def test_impact_interval_to_dict() -> None:
    iv = ImpactInterval(
        metric="delta_pm25_pct",
        point=-10.0,
        lower=-12.0,
        upper=-8.0,
        level=0.95,
        n_samples=4,
        method="percentile",
    )
    d = iv.to_dict()
    assert d["metric"] == "delta_pm25_pct"
    assert d["point"] == -10.0
    assert d["lower"] == -12.0
    assert d["upper"] == -8.0
    assert d["level"] == 0.95
    assert d["n_samples"] == 4
    assert d["method"] == "percentile"
