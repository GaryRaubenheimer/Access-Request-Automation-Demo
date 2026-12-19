"""Request schema, enums and SQL DDL."""

from datetime import datetime, date
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field, field_validator

class RequestStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    GRANTED = "granted"
    REVOKED = "revoked"

class Decision(str, Enum):
    APPROVED = "approved"
    REJECTED = "rejected"

class RequestPriority(str, Enum):
    """ITIL priority from the 4×4 impact × urgency matrix."""
    P1 = "P1"
    P2 = "P2"
    P3 = "P3"
    P4 = "P4"

class RequestCreate(BaseModel):
    """Payload for POST /requests.

    priority/impact/urgency/owner/team are computed by triage, not submitted.
    """
    requester_name: str = Field(..., min_length=1, max_length=100)
    requester_email: str = Field(..., min_length=3, max_length=254)
    requester_dept: str = Field(..., min_length=1, max_length=100)
    tool: str = Field(..., min_length=1, max_length=100)
    business_reason: str = Field(..., min_length=15, max_length=1000)
    manager: str = Field(..., min_length=1, max_length=100)
    revoke_by: date

    @field_validator("requester_email")
    @classmethod
    def valid_requester_email(cls, v: str) -> str:
        v = v.strip()
        local, sep, domain = v.partition("@")
        if not sep or not local or not domain or " " in v:
            raise ValueError("invalid requester_email")
        return v

    @field_validator("revoke_by")
    @classmethod
    def revoke_by_not_in_past(cls, v: date) -> date:
        if v < date.today():
            raise ValueError("revoke_by cannot be in the past")
        return v

class RequestUpdate(BaseModel):
    """Payload for PATCH /requests/{id}."""
    decision: Optional[Decision] = None
    decision_at: Optional[datetime] = None
    granted_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None
    status: Optional[RequestStatus] = None

class RequestRead(BaseModel):
    """Full request record returned by the API."""
    request_id: str
    submitted_at: datetime
    requester_name: str
    requester_email: str
    requester_dept: str
    tool: str
    business_reason: str
    manager: str
    priority: RequestPriority
    impact: int
    urgency: int
    owner: str
    team: str
    decision: Optional[Decision] = None
    decision_at: Optional[datetime] = None
    granted_at: Optional[datetime] = None
    revoke_by: date
    revoked_at: Optional[datetime] = None
    status: RequestStatus

    model_config = {"from_attributes": True}

# ──────────────────────────────────────────────
# SQL DDL
# ──────────────────────────────────────────────

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS requests (
    request_id      TEXT PRIMARY KEY,
    submitted_at    TIMESTAMP NOT NULL,
    requester_name  TEXT NOT NULL,
    requester_email TEXT NOT NULL,
    requester_dept  TEXT NOT NULL,
    tool            TEXT NOT NULL,
    business_reason TEXT NOT NULL,
    manager         TEXT NOT NULL,
    priority        TEXT NOT NULL CHECK (priority IN ('P1', 'P2', 'P3', 'P4')),
    impact          INTEGER NOT NULL CHECK (impact BETWEEN 1 AND 4),
    urgency         INTEGER NOT NULL CHECK (urgency BETWEEN 1 AND 4),
    owner           TEXT NOT NULL,
    team            TEXT NOT NULL,
    decision        TEXT CHECK (decision IN ('approved', 'rejected')),
    decision_at     TIMESTAMP,
    granted_at      TIMESTAMP,
    revoke_by       DATE NOT NULL,
    revoked_at      TIMESTAMP,
    status          TEXT NOT NULL CHECK (status IN (
        'pending', 'approved', 'rejected', 'granted', 'revoked'
    ))
);

CREATE INDEX IF NOT EXISTS idx_requests_submitted_at ON requests(submitted_at);
CREATE INDEX IF NOT EXISTS idx_requests_status ON requests(status);
CREATE INDEX IF NOT EXISTS idx_requests_revoke_by ON requests(revoke_by);
CREATE INDEX IF NOT EXISTS idx_requests_priority ON requests(priority);
"""

# ──────────────────────────────────────────────
# Helper: generate next REQ-ID
# ──────────────────────────────────────────────

def next_request_id(existing_ids: list[str]) -> str:
    """
    Generate the next REQ-XXXX ID.
    Existing IDs like ['REQ-0001', 'REQ-0003'] → returns 'REQ-0004'.
    """
    nums = []
    for rid in existing_ids:
        try:
            nums.append(int(rid.split("-")[1]))
        except (IndexError, ValueError):
            continue
    next_num = max(nums) + 1 if nums else 1
    return f"REQ-{next_num:04d}"
