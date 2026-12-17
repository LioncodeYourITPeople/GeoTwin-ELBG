"""Unit tests for ODRL → EDC policy mapping."""

from sharing.edc.policy_map import contract_policy_for_grant, odrl_to_edc_policy


def test_odrl_to_edc_policy_cross_pilot_municipal() -> None:
    policy = odrl_to_edc_policy("cross-pilot-municipal")
    assert policy["@type"] == "Set"
    permissions = policy["permission"]
    assert isinstance(permissions, list) and permissions
    constraints = permissions[0]["constraint"]
    purposes = [c for c in constraints if c.get("leftOperand") == "purpose"]
    assert purposes and purposes[0]["rightOperand"] == "cross-border-research"


def test_contract_policy_includes_consumer_pilot() -> None:
    policy = contract_policy_for_grant(
        "cross-pilot-municipal",
        purpose="cross-border-research",
        consumer_pilot="sandanski",
    )
    constraints = policy["permission"][0]["constraint"]
    pilot_constraints = [c for c in constraints if c.get("leftOperand") == "geotwin:consumerPilot"]
    assert pilot_constraints and pilot_constraints[0]["rightOperand"] == "sandanski"