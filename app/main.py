"""
Access Request API.

Endpoints:
- GET  /health
- GET  /requests
- GET  /requests/{id}
- POST /requests
- PATCH /requests/{id}
- POST /requests/revoke-due

SQLite path comes from DB_PATH (default: data/demo.db).
Triage fields are computed from business_reason via app.triage.
"""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime, date
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException

from app.schema import (
    RequestCreate,
    RequestUpdate,
    RequestRead,
    RequestStatus,
    SCHEMA_SQL,
    next_request_id,
)
from app.triage import infer_impact_urgency, priority_matrix, route_owner

SAST = ZoneInfo("Africa/Johannesburg")

app = FastAPI(title="Access Request Demo")


# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------

def _db_path() -> Path:
    return Path(os.getenv("DB_PATH", str(Path(__file__).resolve().parents[1] / "data" / "demo.db")))


def _get_conn() -> sqlite3.Connection:
    p = _db_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(p))
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA_SQL)
    conn.commit()
    return conn


def _row_to_read(row: sqlite3.Row) -> dict:
    """Convert a sqlite Row to a dict, normalising empty strings to None
    for optional datetime fields so pydantic can coerce them."""
    data = dict(row)
    for field in ("decision_at", "granted_at", "revoked_at"):
        if data.get(field) in ("", None):
            data[field] = None
    return data


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/requests", response_model=list[RequestRead])
def list_requests():
    conn = _get_conn()
    try:
        rows = conn.execute(
            "SELECT * FROM requests ORDER BY submitted_at DESC"
        ).fetchall()
    finally:
        conn.close()
    return [RequestRead.model_validate(_row_to_read(r)) for r in rows]


@app.get("/requests/{request_id}", response_model=RequestRead)
def get_request(request_id: str):
    conn = _get_conn()
    try:
        row = conn.execute(
            "SELECT * FROM requests WHERE request_id = ?", (request_id,)
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        raise HTTPException(status_code=404, detail="request not found")
    return RequestRead.model_validate(_row_to_read(row))


@app.post("/requests", response_model=RequestRead, status_code=201)
def create_request(payload: RequestCreate):
    """Create a new request. Priority/impact/urgency/owner/team are computed
    by triage from the business reason; the request starts in 'pending'."""
    impact, urgency = infer_impact_urgency(payload.business_reason)
    priority = priority_matrix(impact, urgency)
    owner, team = route_owner(payload.business_reason)

    submitted_at = datetime.now(SAST)

    conn = _get_conn()
    try:
        existing = [
            r[0] for r in conn.execute("SELECT request_id FROM requests").fetchall()
        ]
        request_id = next_request_id(existing)

        conn.execute(
            """
            INSERT INTO requests (
                request_id, submitted_at, requester_name, requester_email,
                requester_dept, tool, business_reason, manager, priority,
                impact, urgency, owner, team, status, revoke_by
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?)
            """,
            (
                request_id,
                submitted_at.isoformat(),
                payload.requester_name,
                payload.requester_email,
                payload.requester_dept,
                payload.tool,
                payload.business_reason,
                payload.manager,
                priority.value,
                impact,
                urgency,
                owner,
                team,
                payload.revoke_by.isoformat(),
            ),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM requests WHERE request_id = ?", (request_id,)
        ).fetchone()
    finally:
        conn.close()

    return RequestRead.model_validate(_row_to_read(row))


@app.post("/requests/revoke-due", response_model=list[RequestRead])
def revoke_due():
    """Revoke granted requests whose revoke_by date is today or earlier."""
    now = datetime.now(SAST)
    today = now.date().isoformat()
    revoked_at = now.isoformat()

    conn = _get_conn()
    try:
        rows = conn.execute(
            "SELECT request_id FROM requests "
            "WHERE status = 'granted' AND revoke_by <= ?",
            (today,),
        ).fetchall()
        ids = [r["request_id"] for r in rows]
        if ids:
            placeholders = ", ".join("?" for _ in ids)
            conn.execute(
                f"UPDATE requests SET status = 'revoked', revoked_at = ? "
                f"WHERE request_id IN ({placeholders})",
                [revoked_at, *ids],
            )
            conn.commit()
        updated = []
        if ids:
            placeholders = ", ".join("?" for _ in ids)
            updated = conn.execute(
                f"SELECT * FROM requests WHERE request_id IN ({placeholders}) "
                f"ORDER BY request_id",
                ids,
            ).fetchall()
    finally:
        conn.close()

    return [RequestRead.model_validate(_row_to_read(row)) for row in updated]


@app.patch("/requests/{request_id}", response_model=RequestRead)
def update_request(request_id: str, payload: RequestUpdate):
    """Manager decision (approve/reject) or admin action (grant/revoke)."""
    conn = _get_conn()
    try:
        row = conn.execute(
            "SELECT * FROM requests WHERE request_id = ?", (request_id,)
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="request not found")

        updates = []
        params = []
        for field in ("decision", "decision_at", "granted_at", "revoked_at", "status"):
            value = getattr(payload, field)
            if value is not None:
                if isinstance(value, datetime):
                    value = value.isoformat()
                elif isinstance(value, date):
                    value = value.isoformat()
                elif isinstance(value, RequestStatus):
                    value = value.value
                updates.append(f"{field} = ?")
                params.append(value)

        if not updates:
            return RequestRead.model_validate(_row_to_read(row))

        params.append(request_id)
        conn.execute(
            f"UPDATE requests SET {', '.join(updates)} WHERE request_id = ?",
            params,
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM requests WHERE request_id = ?", (request_id,)
        ).fetchone()
    finally:
        conn.close()

    return RequestRead.model_validate(_row_to_read(row))
