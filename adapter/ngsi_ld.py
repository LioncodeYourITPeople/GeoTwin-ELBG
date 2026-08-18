from __future__ import annotations

from typing import Any, Callable


def mount_ngsi_ld(add: Callable[..., None], ngsi: Any) -> None:
    add("GET", "ngsi-ld.entities", ngsi, "list_entities")
    add(
        "POST",
        "ngsi-ld.entity_upsert",
        ngsi,
        "upsert_entity",
        optional=True,
        json_body=True,
    )
    add("POST", "ngsi-ld.entities", ngsi, "create_entity", optional=True, json_body=True)
    add("GET", "ngsi-ld.entity", ngsi, "get_entity")
    add(
        "PATCH",
        "ngsi-ld.entity_attrs",
        ngsi,
        "patch_entity_attrs",
        optional=True,
        json_body=True,
    )
    add("DELETE", "ngsi-ld.entity", ngsi, "delete_entity", optional=True)
    add("GET", "ngsi-ld.historization", ngsi, "historization")
    add("GET", "ngsi-ld.observations", ngsi, "observations")
    add("GET", "ngsi-ld.observations_summary", ngsi, "observations_summary")
    add(
        "POST",
        "ngsi-ld.subscriptions_bootstrap",
        ngsi,
        "bootstrap_subscriptions",
        json_body=True,
    )
    add("GET", "ngsi-ld.subscriptions", ngsi, "list_subscriptions", optional=True)
    add(
        "POST",
        "ngsi-ld.subscriptions",
        ngsi,
        "create_subscription",
        optional=True,
        json_body=True,
    )
    add(
        "DELETE",
        "ngsi-ld.subscription",
        ngsi,
        "delete_subscription",
        optional=True,
    )
    add("POST", "ngsi-ld.seed", ngsi, "seed", json_body=True)
    add("POST", "ngsi-ld.flow_test", ngsi, "flow_test", json_body=True)
