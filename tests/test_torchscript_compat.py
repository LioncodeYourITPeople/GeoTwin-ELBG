"""TorchScript compat shim (PyTorch 2.16+ removes public torch.jit.trace/load)."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

pytest.importorskip("torch")
import torch

from ml.prediction.torchscript_compat import jit_load, jit_trace


def test_jit_trace_uses_public_api_when_present() -> None:
    sentinel = MagicMock(name="scripted")
    with patch.object(torch.jit, "trace", create=True, return_value=sentinel) as public:
        out = jit_trace(MagicMock(), torch.zeros(1))
    assert out is sentinel
    public.assert_called_once()


def test_jit_load_uses_public_api_when_present() -> None:
    sentinel = MagicMock(name="module")
    with patch.object(torch.jit, "load", create=True, return_value=sentinel) as public:
        out = jit_load("/tmp/model_scripted.pt", map_location="cpu")
    assert out is sentinel
    public.assert_called_once_with("/tmp/model_scripted.pt", map_location="cpu")