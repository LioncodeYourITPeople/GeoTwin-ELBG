"""TorchScript trace/load across PyTorch 2.15 public API and 2.16+."""

from __future__ import annotations

from typing import Any

import torch


def jit_trace(func, example_inputs, **kwargs: Any):
    """Same as ``torch.jit.trace`` when present; else ``torch.jit._trace.trace``."""
    trace_fn = getattr(torch.jit, "trace", None)
    if trace_fn is not None:
        return trace_fn(func, example_inputs, **kwargs)
    from torch.jit import _trace as trace_mod

    return trace_mod.trace(func, example_inputs, **kwargs)


def jit_load(path: str, *, map_location: Any = None) -> torch.jit.ScriptModule:
    """Same as ``torch.jit.load`` when present; else ``torch.jit._serialization.load``."""
    load_fn = getattr(torch.jit, "load", None)
    if load_fn is not None:
        return load_fn(path, map_location=map_location)
    from torch.jit import _serialization as ser

    return ser.load(path, map_location=map_location)