"""Shared Open Inference Protocol helpers for Marketplace model servers."""

from __future__ import annotations

import base64
import json
from typing import Any

import numpy as np
import pandas as pd

RISK_LEVEL_NAMES: tuple[str, ...] = ("low", "moderate", "high")


def vulnerability_score_from_proba(proba_row: list[float]) -> float:
    """Same mapping as ``ml.forest.score.vulnerability_score_from_proba``."""
    if len(proba_row) == 3:
        low, moderate, high = proba_row
        return float(low * 0.0 + moderate * 0.5 + high * 1.0)
    if len(proba_row) == 2:
        return float(proba_row[-1])
    return float(proba_row[0]) if proba_row else 0.0


def _decode_record(item: Any) -> Any:
    if isinstance(item, dict):
        return item
    if isinstance(item, (bytes, bytearray)):
        item = item.decode("utf-8")
    if not isinstance(item, str):
        raise ValueError(f"BYTES record must be JSON text, got {type(item).__name__}")
    text = item.strip()
    if text.startswith("{") or text.startswith("["):
        return json.loads(text)
    decoded = base64.b64decode(text, validate=True).decode("utf-8")
    return json.loads(decoded)


def records_from_body(body: dict[str, Any]) -> list[dict[str, Any]]:
    """Read a V2 BYTES input named ``records`` into a list of feature objects."""
    chosen = _input(body, "records", datatype="BYTES")
    records: list[dict[str, Any]] = []
    for raw in chosen.get("data") or []:
        parsed = _decode_record(raw)
        if isinstance(parsed, list):
            if not all(isinstance(row, dict) for row in parsed):
                raise ValueError("Record list must contain objects")
            records.extend(parsed)
        elif isinstance(parsed, dict):
            records.append(parsed)
        else:
            raise ValueError("Each record must be a JSON object or a list of objects")
    if not records:
        raise ValueError("No records in request")
    return records


def score_records(
    model: Any,
    records: list[dict[str, Any]],
    feature_columns: tuple[str, ...],
) -> list[dict[str, Any]]:
    """Score rows the same way as ``ml.forest.score.score_risk_zones``."""
    frame = pd.DataFrame(records)
    missing = [column for column in feature_columns if column not in frame.columns]
    if missing:
        raise ValueError("Missing feature columns: " + ", ".join(missing))
    features = frame[list(feature_columns)].apply(pd.to_numeric, errors="coerce").astype(np.float64)
    predictions = model.predict(features)
    probabilities = model.predict_proba(features)
    scored: list[dict[str, Any]] = []
    for prediction, proba in zip(predictions, probabilities, strict=True):
        row = [float(value) for value in proba.tolist()]
        scored.append(
            {
                "predicted_risk_level": RISK_LEVEL_NAMES[int(prediction)],
                "vulnerability_score": vulnerability_score_from_proba(row),
                "probabilities": row,
            },
        )
    return scored


def classifier_outputs(
    model: Any,
    records: list[dict[str, Any]],
    feature_columns: tuple[str, ...],
) -> list[dict[str, Any]]:
    scored = score_records(model, records, feature_columns)
    scores = [row["vulnerability_score"] for row in scored]
    return [
        bytes_output("predictions", scored),
        tensor_output("vulnerability_score", np.asarray(scores, dtype=np.float32)),
    ]


def fp32_array(body: dict[str, Any], name: str) -> np.ndarray:
    chosen = _input(body, name, datatype="FP32")
    shape = [int(value) for value in chosen.get("shape") or []]
    data = np.asarray(chosen.get("data") or [], dtype=np.float32)
    if shape:
        expected = int(np.prod(shape))
        if data.size != expected:
            raise ValueError(
                f"Input '{name}' has {data.size} values but shape {shape} needs {expected}",
            )
        data = data.reshape(shape)
    return data


def tensor_output(name: str, array: np.ndarray) -> dict[str, Any]:
    values = np.asarray(array, dtype=np.float32)
    return {
        "name": name,
        "shape": [int(dim) for dim in values.shape],
        "datatype": "FP32",
        "data": [float(value) for value in values.reshape(-1).tolist()],
    }


def bytes_output(name: str, payload: Any) -> dict[str, Any]:
    text = payload if isinstance(payload, str) else json.dumps(payload)
    return {
        "name": name,
        "shape": [1],
        "datatype": "BYTES",
        "data": [text],
    }


def _input(body: dict[str, Any], name: str, *, datatype: str) -> dict[str, Any]:
    for item in body.get("inputs") or []:
        if item.get("name") == name:
            if item.get("datatype") != datatype:
                raise ValueError(f"Input '{name}' must have datatype {datatype}")
            return item
    raise ValueError(f"Request has no '{name}' input")
