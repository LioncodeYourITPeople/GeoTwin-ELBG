"""Encoder-decoder LSTM for multi-step pollution forecasting."""

from __future__ import annotations

import torch
from torch import Tensor, nn


class EncoderDecoderLSTM(nn.Module):
    """Sequence-to-sequence LSTM predicting multi-horizon pollutant levels."""

    def __init__(
        self,
        *,
        n_features: int,
        n_targets: int,
        forecast_steps: int,
        hidden_units: int,
        encoder_layers: int,
        decoder_layers: int,
        dropout: float,
    ) -> None:
        super().__init__()
        self.n_targets = n_targets
        self.forecast_steps = forecast_steps
        self.hidden_units = hidden_units
        self.encoder_layers = encoder_layers
        self.decoder_layers = decoder_layers

        self.encoder = nn.LSTM(
            input_size=n_features,
            hidden_size=hidden_units,
            num_layers=encoder_layers,
            batch_first=True,
            dropout=dropout if encoder_layers > 1 else 0.0,
        )
        self.decoder = nn.LSTM(
            input_size=n_targets,
            hidden_size=hidden_units,
            num_layers=decoder_layers,
            batch_first=True,
            dropout=dropout if decoder_layers > 1 else 0.0,
        )
        self.dropout = nn.Dropout(dropout)
        self.output_layer = nn.Linear(hidden_units, n_targets)
        self.encoder_to_decoder = nn.Linear(hidden_units, hidden_units)

    def _align_hidden(
        self,
        hidden: tuple[Tensor, Tensor],
    ) -> tuple[Tensor, Tensor]:
        h, c = hidden
        if self.encoder_layers == self.decoder_layers:
            return h, c
        if self.encoder_layers > self.decoder_layers:
            h = h[-self.decoder_layers :]
            c = c[-self.decoder_layers :]
            return h, c
        pad_layers = self.decoder_layers - self.encoder_layers
        pad_h = torch.zeros(
            pad_layers,
            h.shape[1],
            h.shape[2],
            device=h.device,
            dtype=h.dtype,
        )
        pad_c = torch.zeros_like(pad_h)
        return torch.cat([h, pad_h], dim=0), torch.cat([c, pad_c], dim=0)

    def _decode(
        self,
        decoder_hidden: tuple[Tensor, Tensor],
        *,
        targets: Tensor | None,
        teacher_forcing: float,
    ) -> Tensor:
        batch_size = decoder_hidden[0].shape[1]
        device = decoder_hidden[0].device
        decoder_input = torch.zeros(batch_size, 1, self.n_targets, device=device)
        outputs: list[Tensor] = []

        for step in range(self.forecast_steps):
            decoder_out, decoder_hidden = self.decoder(decoder_input, decoder_hidden)
            step_pred = self.output_layer(self.dropout(decoder_out))
            outputs.append(step_pred)

            if self.training and targets is not None and torch.rand(1).item() < teacher_forcing:
                decoder_input = targets[:, step : step + 1, :]
            else:
                decoder_input = step_pred

        return torch.cat(outputs, dim=1)

    def forward(
        self,
        features: Tensor,
        targets: Tensor | None = None,
        *,
        teacher_forcing: float = 0.0,
    ) -> Tensor:
        _, encoder_hidden = self.encoder(features)
        h, c = encoder_hidden
        h = self.encoder_to_decoder(h)
        decoder_hidden = self._align_hidden((h, c))
        return self._decode(
            decoder_hidden,
            targets=targets,
            teacher_forcing=teacher_forcing,
        )

    @classmethod
    def from_config(
        cls,
        *,
        n_features: int,
        n_targets: int,
        forecast_steps: int,
        hidden_units: int,
        encoder_layers: int,
        decoder_layers: int,
        dropout: float,
    ) -> EncoderDecoderLSTM:
        return cls(
            n_features=n_features,
            n_targets=n_targets,
            forecast_steps=forecast_steps,
            hidden_units=hidden_units,
            encoder_layers=encoder_layers,
            decoder_layers=decoder_layers,
            dropout=dropout,
        )
