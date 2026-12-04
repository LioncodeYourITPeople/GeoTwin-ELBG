"""HTTP client for the VuLens KServe server."""

from __future__ import annotations

import base64
import json
import os
import urllib.error
import urllib.request
from typing import Any


class VulensUnavailable(RuntimeError):
    """The inference server is not answering."""


def vulens_base_url() -> str:
    return os.environ.get("VULENS_URL", "http://localhost:5020").rstrip("/")


def cluster_entries(
    entries: list[dict],
    *,
    epochs: int = 200,
    batch_size: int = 256,
    base_url: str | None = None,
    timeout_s: float = 1800,
) -> dict[str, Any]:
    """POST the cells and return the GeoJSON FeatureCollection."""
    root = (base_url or vulens_base_url()).rstrip("/")
    _require_ready(root, timeout_s=min(5.0, timeout_s))
    body = {
        "parameters": {
            "epochs": int(epochs),
            "batch_size": int(min(batch_size, max(len(entries), 1))),
        },
        "inputs": [
            {
                "name": "entries",
                "shape": [len(entries)],
                "datatype": "BYTES",
                "data": entries,
            },
        ],
    }
    request = urllib.request.Request(
        f"{root}/v2/models/vulens/infer",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout_s) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        raise VulensUnavailable("start VuLens with make vulens.up") from exc
    return decode_infer_response(payload)


def _require_ready(root: str, *, timeout_s: float) -> None:
    request = urllib.request.Request(f"{root}/v2/health/ready", method="GET")
    try:
        with urllib.request.urlopen(request, timeout=timeout_s) as response:
            if response.status >= 400:
                raise VulensUnavailable("start VuLens with make vulens.up")
    except urllib.error.URLError as exc:
        raise VulensUnavailable("start VuLens with make vulens.up") from exc


def decode_infer_response(payload: dict[str, Any]) -> dict[str, Any]:
    outputs = payload.get("outputs") or []
    if not outputs:
        raise ValueError("VuLens response has no outputs")
    data = outputs[0].get("data") or []
    if not data:
        raise ValueError("VuLens response has no data")
    parsed = _parse_output_item(data[0])
    if parsed.get("type") != "FeatureCollection":
        raise ValueError("VuLens response is not a FeatureCollection")
    return parsed


def _parse_output_item(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        text = raw.strip()
        if text.startswith("{"):
            loaded = json.loads(text)
        else:
            loaded = json.loads(base64.b64decode(text))
        if isinstance(loaded, str):
            loaded = json.loads(loaded)
        if not isinstance(loaded, dict):
            raise ValueError("VuLens output is not a JSON object")
        return loaded
    if isinstance(raw, list) and raw and isinstance(raw[0], int):
        loaded = json.loads(bytes(raw))
        if isinstance(loaded, str):
            loaded = json.loads(loaded)
        return loaded
    raise ValueError("VuLens output could not be decoded")
