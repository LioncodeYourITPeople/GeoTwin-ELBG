from broker.context import INLINE_NGSI_LD_CONTEXT
from broker.json_ld import attach_json_ld_context


def test_attach_json_ld_context_uses_inline_context() -> None:
    document = attach_json_ld_context(
        {"id": "urn:ngsi-ld:AirQualityObserved:1", "type": "AirQualityObserved"},
    )
    assert document["@context"] == INLINE_NGSI_LD_CONTEXT


def test_attach_json_ld_context_preserves_existing_context() -> None:
    document = attach_json_ld_context(
        {
            "@context": {"Property": "https://example.com/Property"},
            "type": "Subscription",
        },
    )
    assert document["@context"] == {"Property": "https://example.com/Property"}
