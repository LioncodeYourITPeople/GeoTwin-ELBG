"""EDC catalog selection from DCAT manifest."""

from __future__ import annotations

from sharing.edc.catalog_datasets import (
    first_restricted_dataset_for_owner,
    restricted_edc_dataset_ids,
)


def test_restricted_edc_dataset_ids_match_catalog() -> None:
    ids = restricted_edc_dataset_ids()
    assert "nestos-municipal-observations" in ids
    assert "sandanski-municipal-observations" in ids
    assert "nestos-municipal-history" not in ids
    open_only = [d for d in ids if "open" in d]
    assert not open_only


def test_first_restricted_dataset_for_owner() -> None:
    assert (
        first_restricted_dataset_for_owner("nestos") == "nestos-municipal-observations"
    )
    assert (
        first_restricted_dataset_for_owner("sandanski")
        == "sandanski-municipal-observations"
    )