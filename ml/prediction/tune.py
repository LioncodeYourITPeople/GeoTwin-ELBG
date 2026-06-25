"""Hyperparameter search for the LSTM forecaster."""

from __future__ import annotations

import json
from dataclasses import asdict, replace
from pathlib import Path
from typing import TYPE_CHECKING, Any

from ml.prediction.config import DatasetPaths, LstmConfig, TrainResult, TuneConfig
from ml.prediction.io import json_default
from ml.prediction.train import PredictionTrainError, train_lstm

if TYPE_CHECKING:
    from ml.ops.tracking import RunContext


def _grid(config: TuneConfig) -> list[dict[str, Any]]:
    combos: list[dict[str, Any]] = []
    for encoder_layers in config.encoder_layers:
        for decoder_layers in config.decoder_layers:
            for hidden_units in config.hidden_units:
                for learning_rate in config.learning_rates:
                    combos.append(
                        {
                            "encoder_layers": encoder_layers,
                            "decoder_layers": decoder_layers,
                            "hidden_units": hidden_units,
                            "learning_rate": learning_rate,
                        },
                    )
    return combos


def _run_trial(
    paths: DatasetPaths,
    trial_config: LstmConfig,
    *,
    trial_dir: Path,
    parent_run: RunContext | None,
    index: int,
) -> TrainResult:
    from ml.ops.tracking import start_run

    if parent_run is None:
        return train_lstm(paths, trial_config, output_dir=trial_dir)

    with start_run(
        parent_run.record.experiment_name,
        run_name=f"trial-{index:03d}",
        parent_run_id=parent_run.run_id,
    ) as trial_run:
        trial_run.log_params({**asdict(trial_config), "trial": index})
        result = train_lstm(paths, trial_config, output_dir=trial_dir, run=trial_run)
        trial_run.log_metrics({"best_val_rmse": result.best_val_rmse})
        return result


def tune_lstm(
    paths: DatasetPaths,
    base_config: LstmConfig,
    tune_config: TuneConfig,
    *,
    output_dir: Path,
    parent_run: RunContext | None = None,
) -> tuple[LstmConfig, dict[str, Any]]:
    """Run grid search and retrain with the best hyperparameters."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    trials: list[dict[str, Any]] = []
    best_config: LstmConfig | None = None
    best_rmse = float("inf")

    for index, overrides in enumerate(_grid(tune_config)):
        trial_dir = output_dir / f"trial_{index:03d}"
        trial_config = replace(
            base_config,
            **overrides,
            max_epochs=tune_config.max_epochs,
            patience=tune_config.patience,
        )
        try:
            result = _run_trial(
                paths,
                trial_config,
                trial_dir=trial_dir,
                parent_run=parent_run,
                index=index,
            )
        except PredictionTrainError as exc:
            trials.append(
                {
                    "trial": index,
                    "overrides": overrides,
                    "status": "failed",
                    "error": str(exc),
                },
            )
            continue

        trial_record = {
            "trial": index,
            "overrides": overrides,
            "status": "ok",
            "best_val_rmse": result.best_val_rmse,
            "epochs_run": result.epochs_run,
            "checkpoint": str(result.best_checkpoint),
            "warnings": result.warnings,
        }
        trials.append(trial_record)

        if result.best_val_rmse < best_rmse:
            best_rmse = result.best_val_rmse
            best_config = trial_config

    tuning_results = {
        "trials": trials,
        "best_val_rmse": best_rmse if best_config is not None else None,
        "best_overrides": asdict(best_config) if best_config is not None else None,
    }
    (output_dir / "tuning_results.json").write_text(
        json.dumps(tuning_results, indent=2, default=json_default),
        encoding="utf-8",
    )

    if best_config is None:
        raise PredictionTrainError("Hyperparameter tuning produced no successful trials")

    final_result = train_lstm(
        paths,
        best_config,
        output_dir=output_dir,
        run=parent_run,
    )
    tuning_results["final_checkpoint"] = str(final_result.best_checkpoint)
    tuning_results["final_epochs_run"] = final_result.epochs_run
    (output_dir / "tuning_results.json").write_text(
        json.dumps(tuning_results, indent=2, default=json_default),
        encoding="utf-8",
    )
    return best_config, tuning_results
