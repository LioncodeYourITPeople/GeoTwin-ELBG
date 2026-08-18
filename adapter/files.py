from __future__ import annotations

from typing import Any, Callable


def mount_files(add: Callable[..., None], files: Any) -> None:
    add("GET", "files.probe", files, "probe")
    add("HEAD", "files.object", files, "head", optional=True)
    add("GET", "files.object", files, "get", optional=True)
    add("PUT", "files.object", files, "put", optional=True, raw_body=True)
    add("DELETE", "files.object", files, "delete", optional=True)
