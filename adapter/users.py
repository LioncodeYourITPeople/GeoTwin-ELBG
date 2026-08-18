from __future__ import annotations

from typing import Any, Callable


def mount_users(add: Callable[..., None], users: Any) -> None:
    add("GET", "users.list", users, "list")
    add("POST", "users.create", users, "create", json_body=True)
    add("GET", "users.get", users, "get")
    add("PATCH", "users.patch", users, "patch", json_body=True)
    add("POST", "users.reset_password", users, "reset_password", json_body=True)
