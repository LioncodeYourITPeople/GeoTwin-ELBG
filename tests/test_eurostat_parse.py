"""Unit tests for Eurostat JSON-stat parsing."""

from __future__ import annotations

from sources.eurostat.service import _parse_dataset_payload


def test_parse_jsonstat_array_id_and_size() -> None:
    payload = {
        "version": "2.0",
        "class": "dataset",
        "id": ["geo", "age", "time"],
        "size": [1, 2, 2],
        "dimension": {
            "geo": {
                "category": {
                    "index": {"EL": 0},
                    "label": {"EL": "Greece"},
                },
            },
            "age": {
                "category": {
                    "index": {"Y_LT15": 0, "Y15-64": 1},
                    "label": {"Y_LT15": "Less than 15 years", "Y15-64": "From 15 to 64 years"},
                },
            },
            "time": {
                "category": {
                    "index": ["2020", "2021"],
                    "label": {"2020": "2020", "2021": "2021"},
                },
            },
        },
        "value": {"0": 100, "1": 200, "2": 110, "3": 210},
    }

    observation = _parse_dataset_payload("demo_r_pjangrp3", payload)
    assert observation.dataset == "demo_r_pjangrp3"
    assert observation.dimensions["geo"] == ["Greece"]
    assert observation.dimensions["age"] == [
        "Less than 15 years",
        "From 15 to 64 years",
    ]
    assert observation.dimensions["time"] == ["2020", "2021"]
    assert observation.values["0"] == 100
    assert observation.values["3"] == 210


def test_parse_jsonstat_value_list() -> None:
    payload = {
        "id": ["geo"],
        "size": [2],
        "dimension": {
            "geo": {
                "category": {
                    "index": {"EL": 0, "RO": 1},
                    "label": {"EL": "Greece", "RO": "Romania"},
                },
            },
        },
        "value": [1.5, None, 2.5],
    }
    observation = _parse_dataset_payload("x", payload)
    assert observation.dimensions["geo"] == ["Greece", "Romania"]
    assert observation.values == {"0": 1.5, "2": 2.5}
