"""
Black-box tests for the access-request API.

Uses a throwaway SQLite DB per test (via the DB_PATH env var) so tests are
isolated and do not touch data/seed_requests.csv or /data/demo.db.
"""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

SAST = ZoneInfo("Africa/Johannesburg")

PAYLOAD = {
    "requester_name": "Thandi Mkhize",
    "requester_email": "thandi.mkhize@example.com",
    "requester_dept": "Manufacturing",
    "tool": "AI Video Creation Studio",
    "business_reason": "Need access to video recording tool for onboarding new hires",
    "manager": "Sipho Dlamini",
    "revoke_by": (date.today() + timedelta(days=60)).isoformat(),
}


@pytest.fixture
def client(tmp_path, monkeypatch):
    db = tmp_path / "demo.db"
    monkeypatch.setenv("DB_PATH", str(db))
    import app.main as main
    main.app.dependency_overrides = {}
    return TestClient(main.app)


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_create_and_list_request(client):
    r = client.post("/requests", json=PAYLOAD)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["request_id"] == "REQ-0001"
    assert body["status"] == "pending"
    assert body["priority"] == "P4"
    assert body["impact"] == 4
    assert body["urgency"] == 4
    assert body["owner"] == "AI Video Team"
    assert body["team"] == "Digital Services"
    assert body["requester_email"] == "thandi.mkhize@example.com"
    assert body["decision"] is None

    r = client.get("/requests")
    assert r.status_code == 200
    assert len(r.json()) == 1
    assert r.json()[0]["request_id"] == "REQ-0001"


def test_create_urgent_request_routes_and_priorities(client):
    payload = dict(PAYLOAD)
    payload["business_reason"] = "Critical outage: media encoder unreachable"
    r = client.post("/requests", json=payload)
    assert r.status_code == 201
    body = r.json()
    assert body["priority"] == "P1"
    assert body["impact"] == 1
    assert body["urgency"] == 1
    assert body["status"] == "pending"


def test_create_request_rejects_invalid_email(client):
    payload = dict(PAYLOAD, requester_email="not-an-email")
    r = client.post("/requests", json=payload)
    assert r.status_code == 422


def test_get_single_request(client):
    client.post("/requests", json=PAYLOAD)
    r = client.get("/requests/REQ-0001")
    assert r.status_code == 200
    assert r.json()["request_id"] == "REQ-0001"
    assert r.json()["requester_name"] == "Thandi Mkhize"

    r = client.get("/requests/REQ-9999")
    assert r.status_code == 404


def test_patch_decision_and_revoke(client):
    client.post("/requests", json=PAYLOAD)

    r = client.patch("/requests/REQ-0001", json={"decision": "approved"})
    assert r.status_code == 200, r.text
    assert r.json()["decision"] == "approved"
    assert r.json()["status"] == "pending"

    now = datetime.now(SAST).isoformat()
    r = client.patch(
        "/requests/REQ-0001",
        json={"status": "granted", "granted_at": now},
    )
    assert r.status_code == 200
    assert r.json()["status"] == "granted"
    assert r.json()["granted_at"] == now

    revoked = (datetime.now(SAST) + timedelta(days=2)).isoformat()
    r = client.patch(
        "/requests/REQ-0001", json={"status": "revoked", "revoked_at": revoked}
    )
    assert r.status_code == 200
    assert r.json()["status"] == "revoked"
    assert r.json()["revoked_at"] == revoked

    r = client.patch("/requests/REQ-9999", json={"decision": "approved"})
    assert r.status_code == 404
