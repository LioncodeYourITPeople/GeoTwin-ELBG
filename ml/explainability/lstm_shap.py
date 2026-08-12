"""SHAP attributions for LSTM forecast models (GradientExplainer)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import numpy as np
import torch
from torch import Tensor, nn

from ml.explainability.types import AttributionBundle, FeatureAttribution
from ml.prediction.config import LstmConfig
from ml.prediction.export import _load_config
from ml.prediction.model import EncoderDecoderLSTM

logger = logging.getLogger(__name__)

MODEL_NAME = "lstm-forecast"
METHOD = "SHAP GradientExplainer"
SHAP_BACKGROUND_FILENAME = "shap_background.npy"
DEFAULT_BACKGROUND_SIZE = 32
BACKGROUND_SEED = 42


class _HorizonTargetHead(nn.Module):
    """Wrap EncoderDecoderLSTM to emit a single scalar for SHAP."""

    def __init__(self, model: EncoderDecoderLSTM, *, step_idx: int, target_idx: int) -> None:
        super().__init__()
        self.model = model
        self.step_idx = step_idx
        self.target_idx = target_idx

    def forward(self, features: Tensor) -> Tensor:
        outputs = self.model(features)
        # GradientExplainer indexes outputs[:, idx]; keep a trailing dim.
        return outputs[:, self.step_idx, self.target_idx].unsqueeze(-1)


def _load_trainable_lstm(model_dir: Path, config: LstmConfig, n_features: int, n_targets: int) -> EncoderDecoderLSTM | None:
    checkpoint = Path(model_dir) / "best_model.pt"
    if not checkpoint.is_file():
        logger.warning("LSTM SHAP skipped: missing %s", checkpoint)
        return None
    model = EncoderDecoderLSTM(
        n_features=n_features,
        n_targets=n_targets,
        forecast_steps=config.forecast_steps,
        hidden_units=config.hidden_units,
        encoder_layers=config.encoder_layers,
        decoder_layers=config.decoder_layers,
        dropout=0.0,
    )
    state = torch.load(checkpoint, map_location="cpu", weights_only=True)
    model.load_state_dict(state)
    model.eval()
    return model


def sample_shap_background(
    windows: np.ndarray,
    *,
    n: int = DEFAULT_BACKGROUND_SIZE,
    seed: int = BACKGROUND_SEED,
) -> np.ndarray:
    """Sample diverse scaled windows for GradientExplainer background."""
    array = np.asarray(windows, dtype=np.float32)
    if array.ndim != 3 or array.shape[0] == 0:
        raise ValueError("windows must be a non-empty (N, lookback, n_features) array")
    count = min(int(n), int(array.shape[0]))
    rng = np.random.default_rng(seed)
    replace = array.shape[0] < count
    idx = rng.choice(array.shape[0], size=count, replace=replace)
    return array[idx]


def write_shap_background(
    windows: np.ndarray,
    output_dir: Path,
    *,
    n: int = DEFAULT_BACKGROUND_SIZE,
    seed: int = BACKGROUND_SEED,
) -> Path:
    """Persist a SHAP background sample next to LSTM model artifacts."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    background = sample_shap_background(windows, n=n, seed=seed)
    path = output_dir / SHAP_BACKGROUND_FILENAME
    np.save(path, background)
    return path


def load_shap_background(model_dir: Path) -> np.ndarray | None:
    path = Path(model_dir) / SHAP_BACKGROUND_FILENAME
    if not path.is_file():
        return None
    try:
        array = np.load(path)
    except Exception as exc:
        logger.warning("Failed to load SHAP background %s: %s", path, exc)
        return None
    if not isinstance(array, np.ndarray) or array.ndim != 3 or array.shape[0] == 0:
        logger.warning("Invalid SHAP background shape in %s: %s", path, getattr(array, "shape", None))
        return None
    return np.asarray(array, dtype=np.float32)


def resolve_shap_background(
    windows_features: np.ndarray,
    *,
    model_dir: Path | None = None,
    n: int = DEFAULT_BACKGROUND_SIZE,
    seed: int = BACKGROUND_SEED,
) -> tuple[torch.Tensor, str]:
    """Resolve background: artifact → batch sample → zeros (last resort)."""
    features = np.asarray(windows_features, dtype=np.float32)
    if model_dir is not None:
        artifact = load_shap_background(model_dir)
        if artifact is not None and artifact.shape[1:] == features.shape[1:]:
            return torch.from_numpy(artifact), "artifact"
        if artifact is not None:
            logger.warning(
                "SHAP background artifact shape %s incompatible with windows %s; ignoring",
                artifact.shape,
                features.shape,
            )

    if features.shape[0] > 0:
        try:
            sampled = sample_shap_background(features, n=min(n, features.shape[0]), seed=seed)
            return torch.from_numpy(sampled), "batch_sample"
        except ValueError:
            pass

    logger.warning(
        "LSTM SHAP falling back to zero background; attributions are vs f(0) only",
    )
    size = min(8, max(1, features.shape[0])) if features.ndim == 3 else 1
    shape = features.shape[1:] if features.ndim == 3 else (1, 1)
    return torch.zeros((size, *shape), dtype=torch.float32), "zeros"


def _expected_value(explainer: Any) -> float | None:
    expected = getattr(explainer, "expected_value", None)
    if expected is None:
        return None
    try:
        if isinstance(expected, (list, tuple, np.ndarray)):
            return float(np.asarray(expected).reshape(-1)[0])
        return float(expected)
    except (TypeError, ValueError, IndexError):
        return None


def explain_lstm_windows(
    *,
    model_dir: Path,
    windows_features: np.ndarray,
    pilot_cases: list[str],
    feature_columns: tuple[str, ...] | list[str],
    target_columns: tuple[str, ...] | list[str] = ("pm25", "no2"),
    target: str = "pm25",
    horizon_hours: int = 48,
    step_hours: int = 6,
) -> dict[str, AttributionBundle]:
    """Compute per-pilot SHAP attributions for one forecast horizon/target."""
    if windows_features.size == 0 or not pilot_cases or not feature_columns:
        return {}

    try:
        import shap
    except ImportError:
        logger.warning("shap package not installed; skipping LSTM attributions")
        return {}

    model_dir = Path(model_dir)
    config = _load_config(model_dir, LstmConfig())
    n_features = windows_features.shape[-1]
    n_targets = len(target_columns)
    model = _load_trainable_lstm(model_dir, config, n_features, n_targets)
    if model is None:
        return {}

    if target not in target_columns:
        target = str(target_columns[0])
    target_idx = list(target_columns).index(target)
    step_idx = max(0, (horizon_hours // step_hours) - 1)
    step_idx = min(step_idx, config.forecast_steps - 1)

    head = _HorizonTargetHead(model, step_idx=step_idx, target_idx=target_idx)
    head.eval()

    features = torch.from_numpy(np.asarray(windows_features, dtype=np.float32))
    background, background_source = resolve_shap_background(
        windows_features,
        model_dir=model_dir,
    )
    logger.debug("LSTM SHAP background source=%s shape=%s", background_source, tuple(background.shape))

    try:
        explainer = shap.GradientExplainer(head, background)
        shap_values = explainer.shap_values(features)
    except Exception:
        logger.exception("LSTM GradientExplainer failed")
        return {}

    base_value = _expected_value(explainer)
    shap_array = np.asarray(shap_values, dtype=np.float64)
    # Single-output GradientExplainer may append a trailing singleton dim.
    if shap_array.ndim == 4 and shap_array.shape[-1] == 1:
        shap_array = shap_array[..., 0]
    # Expected shape: (n_samples, lookback, n_features)
    if shap_array.ndim != 3:
        logger.warning("Unexpected LSTM SHAP shape: %s", shap_array.shape)
        return {}

    # Aggregate over lookback → one SHAP contribution per input feature.
    aggregated = shap_array.mean(axis=1)
    feature_means = features.numpy().mean(axis=1)

    bundles: dict[str, AttributionBundle] = {}
    for idx, pilot in enumerate(pilot_cases):
        feature_attrs: list[FeatureAttribution] = []
        for col_idx, name in enumerate(feature_columns):
            feature_attrs.append(
                FeatureAttribution(
                    name=str(name),
                    value=float(feature_means[idx, col_idx]),
                    shap=float(aggregated[idx, col_idx]),
                ),
            )
        bundles[str(pilot)] = AttributionBundle(
            model=MODEL_NAME,
            pilot_case=str(pilot),
            target=f"{target}@{horizon_hours}h",
            method=METHOD,
            base_value=base_value,
            features=feature_attrs,
        )
    return bundles


def attribution_summary_payload(
    bundles: dict[str, AttributionBundle],
) -> dict[str, Any]:
    return {
        "method": METHOD,
        "model": MODEL_NAME,
        "pilots": {pilot: bundle.to_dict() for pilot, bundle in bundles.items()},
    }
