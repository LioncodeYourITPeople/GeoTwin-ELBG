"""PyTorch Dataset and DataLoader helpers."""

from __future__ import annotations

from dataclasses import dataclass

import torch
from torch.utils.data import DataLoader, Dataset

from ml.prediction.config import DatasetPaths, LstmConfig
from ml.prediction.io import load_manifest, load_split_frame
from ml.prediction.sequences import SequenceBatch, build_sequences, sequence_warnings


class PollutionSequenceDataset(Dataset):
    """Tensor dataset wrapping pre-built sequence windows."""

    def __init__(self, batch: SequenceBatch) -> None:
        self._features = torch.from_numpy(batch.features)
        self._targets = torch.from_numpy(batch.targets)

    def __len__(self) -> int:
        return int(self._features.shape[0])

    def __getitem__(self, index: int) -> tuple[torch.Tensor, torch.Tensor]:
        return self._features[index], self._targets[index]


@dataclass(frozen=True, slots=True)
class SplitSequences:
    train: SequenceBatch
    val: SequenceBatch
    test: SequenceBatch
    feature_columns: tuple[str, ...]
    target_columns: tuple[str, ...]
    warnings: tuple[str, ...]


def load_split_sequences(
    paths: DatasetPaths,
    config: LstmConfig,
) -> SplitSequences:
    manifest = load_manifest(paths)
    warnings: list[str] = []

    splits: dict[str, SequenceBatch] = {}
    for split_name in ("train", "val", "test"):
        frame = load_split_frame(paths, split_name)
        batch = build_sequences(
            frame,
            feature_columns=manifest.feature_columns,
            target_columns=manifest.target_columns,
            config=config,
        )
        warnings.extend(sequence_warnings(batch, config, split_name))
        splits[split_name] = batch

    return SplitSequences(
        train=splits["train"],
        val=splits["val"],
        test=splits["test"],
        feature_columns=manifest.feature_columns,
        target_columns=manifest.target_columns,
        warnings=tuple(warnings),
    )


def make_dataloader(
    batch: SequenceBatch,
    *,
    config: LstmConfig,
    shuffle: bool,
) -> DataLoader:
    dataset = PollutionSequenceDataset(batch)
    return DataLoader(
        dataset,
        batch_size=min(config.batch_size, max(1, batch.n_samples)),
        shuffle=shuffle and batch.n_samples > 1,
        drop_last=False,
    )
