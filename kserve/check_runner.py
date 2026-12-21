"""Build a tiny artifact, compare it with in-process inference, then curl V2."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
KSERVE = Path(__file__).resolve().parent
for extra in (ROOT, ROOT / "storage", ROOT / "rest", KSERVE):
    entry = str(extra)
    if entry not in sys.path:
        sys.path.insert(0, entry)

import common  # noqa: E402


def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _meta(model_dir: Path) -> dict[str, Any]:
    return json.loads((model_dir / "model.json").read_text(encoding="utf-8"))


def _request_body(model_dir: Path) -> dict[str, Any]:
    return json.loads((model_dir / "model_input.json").read_text(encoding="utf-8"))


def _output(payload: dict[str, Any], name: str) -> dict[str, Any]:
    for item in payload["outputs"]:
        if item["name"] == name:
            return item
    raise AssertionError(f"Missing output {name}")


def _prepare_classifier(model_dir: Path, artifact_dir: Path, body: dict[str, Any]) -> None:
    meta = _meta(model_dir)
    records = common.records_from_body(body)
    columns = tuple(records[0].keys())
    rng = np.random.default_rng(0)
    train = pd.DataFrame(rng.normal(size=(36, len(columns))), columns=list(columns))
    labels = np.array([index % 3 for index in range(len(train))])
    framework = meta["framework"]
    if framework == "lightgbm":
        from lightgbm import LGBMClassifier

        model = LGBMClassifier(
            n_estimators=20,
            max_depth=3,
            random_state=0,
            class_weight="balanced",
            n_jobs=1,
            verbosity=-1,
        )
    else:
        from sklearn.ensemble import RandomForestClassifier

        model = RandomForestClassifier(
            n_estimators=20,
            max_depth=4,
            random_state=0,
            class_weight="balanced",
            n_jobs=1,
        )
    model.fit(train, labels)
    artifact_dir.mkdir(parents=True, exist_ok=True)
    import joblib

    joblib.dump(model, artifact_dir / "model.joblib")
    (artifact_dir / "metrics.json").write_text(
        json.dumps({"feature_columns": list(columns), "framework": framework}),
        encoding="utf-8",
    )


def _compare_classifier(model_dir: Path, artifact_dir: Path, body: dict[str, Any], outputs: list[dict]) -> None:
    del model_dir
    from ml.forest.score import score_risk_zones

    infer = _load_module(KSERVE / "infer_classifier.py", "infer_classifier_check")
    loaded = infer.load(artifact_dir)
    direct = infer.predict(loaded, body)
    _assert_same_outputs(direct, outputs)
    records = common.records_from_body(body)
    frame = pd.DataFrame(records)
    scored = score_risk_zones(loaded[0], frame, loaded[1])
    parsed = json.loads(_output({"outputs": outputs}, "predictions")["data"][0])
    for index, row in enumerate(parsed):
        assert row["predicted_risk_level"] == scored.iloc[index]["predicted_risk_level"]
        assert abs(row["vulnerability_score"] - float(scored.iloc[index]["vulnerability_score"])) < 1e-6


def _assert_same_outputs(direct: list[dict], http_outputs: list[dict]) -> None:
    for item in direct:
        other = _output({"outputs": http_outputs}, item["name"])
        if item["datatype"] == "FP32":
            if not np.allclose(item["data"], other["data"], rtol=1e-5, atol=1e-5):
                raise AssertionError(f"HTTP {item['name']} does not match in-process inference")
            continue
        left = json.loads(item["data"][0])
        right = json.loads(other["data"][0])
        if isinstance(left, list):
            for one, two in zip(left, right, strict=True):
                assert one["predicted_risk_level"] == two["predicted_risk_level"]
                assert abs(one["vulnerability_score"] - two["vulnerability_score"]) < 1e-5
            continue
        if isinstance(left, dict) and "forecast" in left:
            if not np.allclose(left["forecast"], right["forecast"], rtol=1e-5, atol=1e-5):
                raise AssertionError("forecast_json does not match in-process inference")
            continue
        if isinstance(left, dict) and "saturation" in left:
            if not np.allclose(left["saturation"], right["saturation"], rtol=1e-5, atol=1e-5):
                raise AssertionError("saturation_json does not match in-process inference")


def _prepare_lstm(artifact_dir: Path, body: dict[str, Any]) -> None:
    import torch

    from ml.prediction.export import TorchScriptWrapper
    from ml.prediction.model import EncoderDecoderLSTM

    features = common.fp32_array(body, "features")
    if features.ndim == 2:
        features = features[None, ...]
    _batch, lookback, n_features = features.shape
    forecast_steps = 2
    n_targets = 2
    module = EncoderDecoderLSTM(
        n_features=n_features,
        n_targets=n_targets,
        forecast_steps=forecast_steps,
        hidden_units=8,
        encoder_layers=1,
        decoder_layers=1,
        dropout=0.0,
    )
    module.eval()
    example = torch.zeros(1, lookback, n_features)
    from ml.prediction.torchscript_compat import jit_trace

    scripted = jit_trace(TorchScriptWrapper(module), example)
    artifact_dir.mkdir(parents=True, exist_ok=True)
    scripted.save(str(artifact_dir / "model_scripted.pt"))
    manifest = {
        "model_version": "check",
        "model_type": "encoder_decoder_lstm",
        "framework": "pytorch",
        "feature_columns": [f"f{i}" for i in range(n_features)],
        "target_columns": ["pm25", "no2", "pm10", "o3"],
        "config": {"lookback_steps": lookback, "forecast_steps": forecast_steps},
    }
    (artifact_dir / "prediction_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")


def _compare_lstm(artifact_dir: Path, body: dict[str, Any], outputs: list[dict]) -> None:
    import torch

    from ml.prediction.export import load_scripted_model

    features = common.fp32_array(body, "features")
    if features.ndim == 2:
        features = features[None, ...]
    scripted = load_scripted_model(artifact_dir)
    with torch.no_grad():
        expected = scripted(torch.from_numpy(np.ascontiguousarray(features))).detach().cpu().numpy()
    actual = np.asarray(_output({"outputs": outputs}, "forecast")["data"], dtype=np.float32).reshape(expected.shape)
    if not np.allclose(actual, expected, rtol=1e-5, atol=1e-5):
        raise AssertionError("LSTM V2 forecast does not match load_scripted_model")


def _prepare_soil(artifact_dir: Path) -> None:
    import torch

    from ml.soil.model import SoilSaturationCNN

    model = SoilSaturationCNN(patch_size=16)
    artifact_dir.mkdir(parents=True, exist_ok=True)
    torch.save(
        {
            "state_dict": model.state_dict(),
            "patch_size": 16,
            "n_channels": 2,
            "task": "soil_saturation_regression",
        },
        artifact_dir / "model.pt",
    )
    (artifact_dir / "metrics.json").write_text(
        json.dumps({"task": "soil_saturation_regression", "patch_size": 16}),
        encoding="utf-8",
    )


def _compare_soil(artifact_dir: Path, body: dict[str, Any], outputs: list[dict]) -> None:
    from ml.soil.predict import predict_saturation_batch

    patches = common.fp32_array(body, "patch")
    if patches.ndim == 3:
        patches = patches[None, ...]
    expected = predict_saturation_batch(patches, model_dir=artifact_dir)
    actual = np.asarray(_output({"outputs": outputs}, "saturation")["data"], dtype=np.float32)
    if not np.allclose(actual, expected, rtol=1e-5, atol=1e-5):
        raise AssertionError("Soil CNN V2 output does not match predict_saturation_batch")


def _wait_ready(port: int) -> None:
    url = f"http://127.0.0.1:{port}/v2/health/ready"
    last_error = "server did not become ready"
    for _ in range(50):
        try:
            with urllib.request.urlopen(url, timeout=1) as response:
                if response.status == 200:
                    return
        except Exception as exc:
            last_error = str(exc)
            time.sleep(0.1)
    raise RuntimeError(last_error)


def _curl(port: int, model_name: str, body_path: Path) -> dict[str, Any]:
    url = f"http://127.0.0.1:{port}/v2/models/{model_name}/infer"
    completed = subprocess.run(
        [
            "curl",
            "-sf",
            "-X",
            "POST",
            "-H",
            "Content-Type: application/json",
            url,
            "--data-binary",
            f"@{body_path}",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(completed.stdout)


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: check_runner.py <model-dir>", file=sys.stderr)
        return 2
    model_dir = Path(sys.argv[1]).resolve()
    meta = _meta(model_dir)
    body = _request_body(model_dir)
    kind = meta["kind"]
    with tempfile.TemporaryDirectory(prefix=f"{meta['model_name']}-") as tmp:
        artifact_dir = Path(tmp)
        if kind == "classifier":
            _prepare_classifier(model_dir, artifact_dir, body)
        elif kind == "torchscript":
            _prepare_lstm(artifact_dir, body)
        elif kind == "soil-cnn":
            _prepare_soil(artifact_dir)
        else:
            raise SystemExit(f"Unknown kind {kind}")

        port = 18080 + (sum(meta["model_name"].encode()) % 1000)
        env = os.environ.copy()
        env["ARTIFACT_DIR"] = str(artifact_dir)
        env["PORT"] = str(port)
        log_file = open(artifact_dir / "server.log", "w", encoding="utf-8")
        process = subprocess.Popen(
            [sys.executable, str(model_dir / "main.py"), "--model_name", meta["model_name"], "--http_port", str(port)],
            cwd=str(model_dir),
            env=env,
            stdout=log_file,
            stderr=subprocess.STDOUT,
            text=True,
        )
        body_path = artifact_dir / "request.json"
        body_path.write_text(json.dumps(body), encoding="utf-8")
        try:
            _wait_ready(port)
            started = time.perf_counter()
            payload = _curl(port, meta["model_name"], body_path)
            elapsed_ms = (time.perf_counter() - started) * 1000
            outputs = payload["outputs"]
            if kind == "classifier":
                _compare_classifier(model_dir, artifact_dir, body, outputs)
            elif kind == "torchscript":
                _compare_lstm(artifact_dir, body, outputs)
            else:
                _compare_soil(artifact_dir, body, outputs)
        except Exception:
            if process.poll() is None:
                process.terminate()
            log_file.close()
            print((artifact_dir / "server.log").read_text(encoding="utf-8"), file=sys.stderr)
            raise
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
            log_file.close()
        print(f"{meta['model_name']} V2 ok in {elapsed_ms:.1f} ms")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
