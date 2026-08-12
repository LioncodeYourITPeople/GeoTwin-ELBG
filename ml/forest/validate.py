"""Training-time sanity checks for Random Forest risk classification."""

from __future__ import annotations

import pandas as pd

from ml.data.labels import has_label_raw_snapshots
from ml.forest.risk import label_distribution


def pilot_case_baseline_accuracy(
    frame: pd.DataFrame,
    labels: pd.Series,
) -> float | None:
    """Accuracy when each row is assigned its pilot_case's majority risk label."""
    if frame.empty or "pilot_case" not in frame.columns:
        return None

    valid = labels.notna()
    if not valid.any():
        return None
    labeled_frame = frame.loc[valid]
    labeled = labels.loc[valid].astype(int)

    mode_by_pilot: dict[str, int] = {}
    for pilot, group in labeled_frame.groupby("pilot_case", sort=False):
        mode_by_pilot[pilot] = int(labeled.loc[group.index].mode().iloc[0])
    predictions = labeled_frame["pilot_case"].map(mode_by_pilot)
    return float((predictions == labeled).mean())


def check_training_quality(
    train: pd.DataFrame,
    train_labels: pd.Series,
    *,
    manifest: dict | None = None,
) -> list[str]:
    """Return human-readable warnings about degenerate or leaky training setups."""
    warnings: list[str] = [
        "Risk labels are WHO/EU pollutant threshold rules with demographic boosts, "
        "not clinical health outcomes.",
    ]

    unlabeled = int(train_labels.isna().sum())
    if unlabeled:
        fraction = unlabeled / max(len(train_labels), 1)
        warnings.append(
            f"{unlabeled} training rows ({fraction:.1%}) lack PM2.5 and NO₂ "
            "and were excluded from labeling.",
        )

    labeled = train_labels.dropna()
    distribution = label_distribution(labeled)
    missing_classes = [name for name, count in distribution.items() if count == 0]
    if missing_classes:
        warnings.append(
            "Missing risk classes in training split: "
            + ", ".join(missing_classes),
        )

    if not has_label_raw_snapshots(train):
        warnings.append(
            "Dataset lacks unscaled label snapshots (label_raw_*). "
            "Rebuild with `python -m ml build-dataset` before training.",
        )

    baseline = pilot_case_baseline_accuracy(train, train_labels)
    if baseline is not None and baseline >= 0.95:
        warnings.append(
            "Labels are almost perfectly predicted by pilot_case alone "
            f"(baseline accuracy {baseline:.1%}); the model may memorize regions.",
        )

    if manifest is not None:
        source_counts = manifest.get("source_row_counts", {})
        train_rows = len(train)
        air_quality_rows = int(source_counts.get("air_quality", 0))
        if train_rows > 0 and 0 < air_quality_rows < train_rows * 0.1:
            warnings.append(
                f"Sparse air-quality source data ({air_quality_rows} rows for "
                f"{train_rows} training rows); most pollutant values are imputed.",
            )

    return warnings
