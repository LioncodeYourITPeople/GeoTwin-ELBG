"""Report whether the AI Notebook registry can be pushed to."""

from __future__ import annotations

import json
import sys
from pathlib import Path

REGISTRY_HOST = "ain-registry-int.ldttoolbox.app"


def main() -> int:
    image = sys.argv[1] if len(sys.argv) > 1 else "(image)"
    config_path = Path.home() / ".docker" / "config.json"
    auths: dict[str, object] = {}
    if config_path.is_file():
        try:
            payload = json.loads(config_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            payload = {}
        auths = payload.get("auths") or {}
    matched = [host for host in auths if REGISTRY_HOST in host]
    if matched:
        print(f"Docker is already logged in to {REGISTRY_HOST}. Push with: make push")
        print(f"Image: {image}")
        return 0
    print(f"No Docker credential for {REGISTRY_HOST}.")
    print("The model image is ready to publish once an LDT Toolbox account is available:")
    print(f"  docker login {REGISTRY_HOST}")
    print(f"  docker tag {image} {REGISTRY_HOST}/user1/ai-models-registry/{image}")
    print(f"  docker push {REGISTRY_HOST}/user1/ai-models-registry/{image}")
    print("Then apply model_deploy.yml and use Publish to Marketplace in the KServe Models app.")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
