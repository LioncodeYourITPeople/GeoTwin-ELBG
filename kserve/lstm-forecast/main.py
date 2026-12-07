"""Open Inference Protocol server for one Marketplace model.

The image uses ``kserve.Model`` when that package is installed. A local check
without the package serves the same ``/v2/models/{model_name}/infer`` route.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
_KSERVE = _HERE.parent
if (_KSERVE / "common.py").is_file() and str(_KSERVE) not in sys.path:
    sys.path.insert(0, str(_KSERVE))

from infer import load, predict  # noqa: E402


def model_meta() -> dict[str, Any]:
    return json.loads((_HERE / "model.json").read_text(encoding="utf-8"))


def artifact_dir() -> Path:
    raw = os.environ.get("ARTIFACT_DIR")
    if raw:
        return Path(raw)
    return _HERE / "artifacts"


def _coerce(payload: Any) -> dict[str, Any]:
    if isinstance(payload, dict):
        return payload
    if hasattr(payload, "to_dict"):
        try:
            converted = payload.to_dict()
        except TypeError:
            converted = None
        if isinstance(converted, dict):
            return converted
    inputs: list[dict[str, Any]] = []
    for item in getattr(payload, "inputs", []) or []:
        if isinstance(item, dict):
            inputs.append(item)
            continue
        inputs.append(
            {
                "name": getattr(item, "name", ""),
                "shape": list(getattr(item, "shape", []) or []),
                "datatype": getattr(item, "datatype", ""),
                "data": getattr(item, "data", []),
            },
        )
    parameters = getattr(payload, "parameters", {}) or {}
    return {"inputs": inputs, "parameters": dict(parameters)}


def start_stdlib(model_name: str, loaded: Any, port: int) -> None:
    parent = loaded

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            return

        def _send(self, code: int, payload: dict[str, Any]) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:  # noqa: N802
            if self.path.split("?", 1)[0].rstrip("/") == "/v2/health/ready":
                self._send(200, {"ready": True})
                return
            self._send(404, {"error": "not found"})

        def do_POST(self) -> None:  # noqa: N802
            expected = f"/v2/models/{model_name}/infer"
            if self.path.split("?", 1)[0].rstrip("/") != expected:
                self._send(404, {"error": f"expected POST {expected}"})
                return
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length)
            try:
                body = json.loads(raw.decode("utf-8"))
                outputs = predict(parent, body)
            except Exception as exc:
                self._send(400, {"error": str(exc)})
                return
            self._send(
                200,
                {
                    "model_name": model_name,
                    "model_version": body.get("model_version"),
                    "id": body.get("id"),
                    "outputs": outputs,
                },
            )

    ThreadingHTTPServer.allow_reuse_address = True
    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    server.serve_forever()


def start_kserve(model_name: str, loaded: Any) -> None:
    import kserve
    from kserve import InferOutput, InferResponse
    from kserve.utils.utils import generate_uuid

    class ServingModel(kserve.Model):
        def __init__(self, name: str) -> None:
            super().__init__(name)
            self.ready = False
            self._loaded = loaded

        def load(self) -> bool:
            self.ready = True
            return True

        def predict(self, payload: Any, headers: dict[str, str] | None = None) -> InferResponse:
            del headers
            body = _coerce(payload)
            outputs = predict(self._loaded, body)
            infer_outputs = [
                InferOutput(
                    name=item["name"],
                    shape=item["shape"],
                    datatype=item["datatype"],
                    data=item["data"],
                )
                for item in outputs
            ]
            return InferResponse(
                model_name=self.name,
                infer_outputs=infer_outputs,
                response_id=str(body.get("id") or generate_uuid()),
            )

    model = ServingModel(model_name)
    model.load()
    kserve.ModelServer().start([model])


def main() -> None:
    meta = model_meta()
    parser = argparse.ArgumentParser()
    parser.add_argument("--model_name", default=os.environ.get("MODEL_NAME", meta["model_name"]))
    parser.add_argument("--http_port", type=int, default=None)
    parser.add_argument("--port", type=int, default=None)
    args, _unknown = parser.parse_known_args()
    port = args.http_port or args.port or int(os.environ.get("PORT", "8080"))
    loaded = load(artifact_dir())
    try:
        import kserve  # noqa: F401
    except ImportError:
        print(f"listening on {port} model={args.model_name}", flush=True)
        start_stdlib(args.model_name, loaded, port)
        return
    start_kserve(args.model_name, loaded)


if __name__ == "__main__":
    main()
