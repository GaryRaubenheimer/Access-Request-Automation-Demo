"""Triage cross-check cases shared with the Power Automate flow.

The CSV in ``tests/data/triage_cases.csv`` holds the expected values. Coverage
asserts all 16 impact x urgency cells and all five routing outcomes.
"""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from app.schema import RequestPriority
from app.triage import infer_impact_urgency, priority_matrix, route_owner

CASES_PATH = Path(__file__).parent / "data" / "triage_cases.csv"

FIELDS = {
    "case_id",
    "category",
    "tier",
    "business_reason",
    "expected_impact",
    "expected_urgency",
    "expected_priority",
    "expected_owner",
    "expected_team",
    "notes",
}


def load_cases() -> list[dict[str, str]]:
    with CASES_PATH.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


CASES = load_cases()


def test_case_file_exists_and_is_populated():
    assert CASES_PATH.is_file()
    assert len(CASES) >= 20


def test_case_file_has_expected_columns():
    assert set(CASES[0]) == FIELDS


def test_case_ids_are_unique():
    ids = [case["case_id"] for case in CASES]
    assert len(ids) == len(set(ids))


def test_covers_all_16_matrix_cells():
    cells = {(int(c["expected_impact"]), int(c["expected_urgency"])) for c in CASES}
    expected = {(impact, urgency) for impact in range(1, 5) for urgency in range(1, 5)}
    assert cells == expected


def test_covers_all_routing_outcomes():
    owners = {c["expected_owner"] for c in CASES}
    assert owners == {
        "AI Video Team",
        "Security",
        "Finance",
        "Identity & Access",
        "Service Desk",
    }


def test_tiers_are_valid():
    assert {c["tier"] for c in CASES} == {"core", "extended"}


def test_core_live_set_stays_small():
    # The flow has a manual trigger (no Forms), so the live set must stay
    # small enough to run by hand in one sitting.
    core = [c for c in CASES if c["tier"] == "core"]
    assert 0 < len(core) <= 15


def test_core_live_set_covers_all_priorities_and_routing_outcomes():
    core = [c for c in CASES if c["tier"] == "core"]
    assert {c["expected_priority"] for c in core} == {"P1", "P2", "P3", "P4"}
    assert {c["expected_owner"] for c in core} == {
        "AI Video Team",
        "Security",
        "Finance",
        "Identity & Access",
        "Service Desk",
    }


def test_core_live_set_covers_all_trap_categories():
    categories = {c["category"] for c in CASES if c["tier"] == "core"}
    assert {"boundary", "ordering", "case", "empty", "quirk"} <= categories


@pytest.mark.parametrize("case", CASES, ids=[c["case_id"] for c in CASES])
def test_case_matches_python_triage(case):
    reason = case["business_reason"]

    impact, urgency = infer_impact_urgency(reason)
    assert impact == int(case["expected_impact"]), f"impact for {reason!r}"
    assert urgency == int(case["expected_urgency"]), f"urgency for {reason!r}"

    priority = priority_matrix(impact, urgency)
    assert priority == RequestPriority(case["expected_priority"]), (
        f"priority for {reason!r}"
    )

    owner, team = route_owner(reason)
    assert owner == case["expected_owner"], f"owner for {reason!r}"
    assert team == case["expected_team"], f"team for {reason!r}"
