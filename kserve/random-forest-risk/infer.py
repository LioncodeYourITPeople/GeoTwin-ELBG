"""Local import shim. The image build copies the shared infer module to infer.py."""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from infer_classifier import load, predict

__all__ = ["load", "predict"]
