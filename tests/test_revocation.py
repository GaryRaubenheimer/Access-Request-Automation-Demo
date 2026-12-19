"""Revocation rule and API sweep tests."""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from app.revocation import (
    is_due_for_revocation,
    is_overdue_access,
    overdue_access_count,
    revoke_due_requests,
)

SAST = ZoneInfo("Africa/Johannesburg")
TODAY = date(2026, 12, 17)


def _row(**overrides):
    row = {
        "request_id": "REQ-0001",
        "status": "granted",
        "revoke_by": "2026-12-17",
        "revoked_at": None,
    }
    row.update(overrides)
    return row


def test_due_on_or_before_today_only_for_granted():
    assert is_due_for_revocation(_row(), TODAY) is True
    assert is_due_for_revocation(_row(revoke_by="2026-12-16"), TODAY) is True
    assert is_due_for_revocation(_row(revoke_by="2026-12-18"), TODAY) is False
    assert is_due_for_revocation(_row(status="pending"), TODAY) is False
    assert is_due_for_revocation(_row(status="revoked"), TODAY) is False
    assert is_due_for_revocation(_row(revoke_by=""), TODAY) is False


def test_overdue_access_uses_strictly_before_today():
    assert is_overdue_access(_row(), TODAY) is False
    assert is_overdue_access(_row(revoke_by="2026-12-16"), TODAY) is True
    assert is_overdue_access(_row(status="revoked", revoke_by="2026-12-16"), TODAY) is False
    assert overdue_access_count(
        [_row(), _row(revoke_by="2026-12-16"), _row(status="pending", revoke_by="2026-12-01")],
        TODAY,
    ) == 1


def test_revoke_due_requests_updates_only_due_granted_rows():
    rows = [
        _row(request_id="REQ-0001"),
        _row(request_id="REQ-0002", revoke_by="2026-12-18"),
        _row(request_id="REQ-0003", status="pending"),
        _row(request_id="REQ-0004", status="revoked", revoked_at="2026-12-01T08:00:00+02:00"),
    ]
    now = datetime(2026, 12, 17, 8, 0, tzinfo=SAST)

    updated, revoked_ids = revoke_due_requests(rows, now)

    assert revoked_ids == ["REQ-0001"]
    assert updated[0]["status"] == "revoked"
    assert updated[0]["revoked_at"] == now.isoformat()
    assert rows[0]["status"] == "granted"
    assert [row["status"] for row in updated[1:]] == ["granted", "pending", "revoked"]

    updated_again, revoked_again = revoke_due_requests(updated, now)
    assert revoked_again == []
    assert updated_again == updated


def test_revoke_due_endpoint(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "demo.db"))
    import app.main as main

    client = TestClient(main.app)
    today = date.today()
    base_payload = {
        "requester_name": "Test User",
        "requester_email": "test.user@example.com",
        "requester_dept": "IT",
        "tool": "Demo Tool",
        "business_reason": "Need access to video editing tool for daily work",
        "manager": "Manager",
        "revoke_by": today.isoformat(),
    }

    due = client.post("/requests", json=base_payload).json()
    future_payload = dict(base_payload, revoke_by=(today + timedelta(days=30)).isoformat())
    future = client.post("/requests", json=future_payload).json()
    pending_payload = dict(base_payload, revoke_by=today.isoformat())
    client.post("/requests", json=pending_payload)

    now = datetime.now(SAST).isoformat()
    for request_id in (due["request_id"], future["request_id"]):
        response = client.patch(
            f"/requests/{request_id}",
            json={"status": "granted", "granted_at": now},
        )
        assert response.status_code == 200

    response = client.post("/requests/revoke-due")
    assert response.status_code == 200, response.text
    revoked = response.json()
    assert [row["request_id"] for row in revoked] == [due["request_id"]]
    assert revoked[0]["status"] == "revoked"
    assert revoked[0]["revoked_at"] is not None

    assert client.get(f"/requests/{future['request_id']}").json()["status"] == "granted"
    assert client.get(f"/requests/{due['request_id']}").json()["status"] == "revoked"

    response = client.post("/requests/revoke-due")
    assert response.status_code == 200
    assert response.json() == []
