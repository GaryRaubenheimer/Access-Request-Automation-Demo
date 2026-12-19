"""Seed data invariants from docs/kpi-definitions.md."""

import csv
from datetime import datetime

from app.seed import SEED_PATH, generate_rows


def _parse_dt(value: str) -> datetime:
    return datetime.fromisoformat(value)


def test_generator_is_deterministic_and_has_20_rows():
    rows = generate_rows()
    assert len(rows) == 20
    assert rows == generate_rows()
    ids = [row["request_id"] for row in rows]
    assert len(ids) == len(set(ids))


def test_checked_in_csv_matches_generator():
    with SEED_PATH.open(newline="", encoding="utf-8") as f:
        csv_rows = list(csv.DictReader(f))
    expected = [{key: str(value) for key, value in row.items()} for row in generate_rows()]
    assert csv_rows == expected


def test_seed_rows_obey_lifecycle_invariants():
    rows = generate_rows()
    for row in rows:
        rid = row["request_id"]
        status = row["status"]
        submitted = _parse_dt(row["submitted_at"])

        if row["decision_at"]:
            assert _parse_dt(row["decision_at"]) > submitted, rid

        if status == "granted":
            assert row["decision"] == "approved", rid
            assert row["granted_at"], rid
            assert row["revoked_at"] == "", rid
        elif status == "revoked":
            assert row["decision"] == "approved", rid
            assert row["granted_at"], rid
            assert row["revoked_at"], rid
            assert _parse_dt(row["revoked_at"]) > _parse_dt(row["granted_at"]), rid
        elif status == "rejected":
            assert row["decision"] == "rejected", rid
            assert row["granted_at"] == "", rid
            assert row["revoked_at"] == "", rid
        elif status == "pending":
            assert row["decision"] == "", rid
            assert row["decision_at"] == "", rid
            assert row["granted_at"] == "", rid
            assert row["revoked_at"] == "", rid
        elif status == "approved":
            assert row["decision"] == "approved", rid
            assert row["granted_at"] == "", rid
            assert row["revoked_at"] == "", rid

        if row["revoked_at"]:
            assert row["revoked_at"] >= row["granted_at"], rid
        if row["granted_at"]:
            assert row["revoke_by"] > _parse_dt(row["granted_at"]).date().isoformat(), rid
