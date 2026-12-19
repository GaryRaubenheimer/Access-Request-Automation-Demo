"""Deterministic seed-data generator for data/seed_requests.csv."""

from __future__ import annotations

import csv
import random
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from app.schema import (
    RequestStatus,
    Decision,
    next_request_id,
)
from app.triage import priority_matrix, route_owner

SAST = ZoneInfo("Africa/Johannesburg")
SEED_PATH = Path(__file__).resolve().parents[1] / "data" / "seed_requests.csv"

# Sample requesters
REQUESTERS = [
    ("Thandi Mkhize", "thandi.mkhize@example.com", "Manufacturing", "Sipho Dlamini"),
    ("Liam van der Walt", "liam.vanderwalt@example.com", "Engineering", "Sipho Dlamini"),
    ("Nomsa Khumalo", "nomsa.khumalo@example.com", "Finance", "Grace Mokoena"),
    ("David Osei", "david.osei@example.com", "IT Operations", "Grace Mokoena"),
    ("Zinhle Radebe", "zinhle.radebe@example.com", "HR", "Grace Mokoena"),
    ("Carlos Mendez", "carlos.mendez@example.com", "Supply Chain", "Sipho Dlamini"),
    ("Aisha Patel", "aisha.patel@example.com", "Marketing", "Grace Mokoena"),
    ("Bongani Ndlovu", "bongani.ndlovu@example.com", "Manufacturing", "Sipho Dlamini"),
    ("Fatima Al-Farsi", "fatima.alfarsi@example.com", "Finance", "Grace Mokoena"),
    ("James Wilson", "james.wilson@example.com", "Engineering", "Sipho Dlamini"),
    ("Thabo Tshabalala", "thabo.tshabalala@example.com", "HR", "Grace Mokoena"),
    ("Leila Ben Ali", "leila.benali@example.com", "Supply Chain", "Sipho Dlamini"),
    ("Mark Ferreira", "mark.ferreira@example.com", "IT Operations", "Grace Mokoena"),
    ("Keitumetse Mohapi", "keitumetse.mohapi@example.com", "Manufacturing", "Sipho Dlamini"),
    ("Priya Naidoo", "priya.naidoo@example.com", "Finance", "Grace Mokoena"),
    ("Olof Johansson", "olof.johansson@example.com", "Engineering", "Sipho Dlamini"),
    ("Sindi Zulu", "sindi.zulu@example.com", "HR", "Grace Mokoena"),
    ("Antoine Dubois", "antoine.dubois@example.com", "Supply Chain", "Sipho Dlamini"),
    ("Rebecca Stein", "rebecca.stein@example.com", "IT Operations", "Grace Mokoena"),
    ("Lerato Seboko", "lerato.seboko@example.com", "Manufacturing", "Sipho Dlamini"),
]

TOOLS = [
    "AI Video Creation Studio",
    "Video Captioning Service",
    "Streaming Media Encoder",
    "ERP Finance Module",
    "HR Self-Service Portal",
    "Supply Chain Tracker",
    "Design Workstation",
]

REASONS = [
    ("Need access to video recording tool for onboarding new hires", 4, 4),
    ("Service is down, production line cannot record shifts", 1, 1),
    ("Budget approval for new licences before quarter close", 3, 2),
    ("Audit finding: orphaned access risk in media library", 2, 2),
    ("Video rendering degraded after latest update", 2, 3),
    ("Minor cosmetic issue in caption export UI", 3, 4),
    ("Entra ID group access for the video team", 3, 3),
    ("Urgent: live stream event tomorrow morning", 2, 1),
    ("Request to provision streaming encoder for marketing", 4, 3),
    ("Critical outage: media encoder unreachable", 1, 1),
    ("Budget request for new video licences", 3, 2),
    ("Security review of access to recorded content", 2, 2),
    ("Slow video uploads from regional offices", 2, 3),
    ("Need licence renewal for captioning tool", 3, 3),
    ("Onboard intern: access to AI Video Creation", 4, 4),
    ("Compliance: review who can delete recordings", 2, 3),
    ("UI annoying when switching between projects", 3, 4),
    ("Emergency: streaming encoder down before customer demo", 1, 1),
    ("Provision new workstation for video editing", 4, 3),
    ("Access request, no rush, whenever the team has capacity", 4, 4),
]

STATUSES_WEIGHTS = [
    (RequestStatus.GRANTED, 0.55),
    (RequestStatus.PENDING, 0.20),
    (RequestStatus.APPROVED, 0.10),
    (RequestStatus.REVOKED, 0.10),
    (RequestStatus.REJECTED, 0.05),
]


def _random_status(rng: random.Random) -> RequestStatus:
    r = rng.random()
    acc = 0.0
    for status, w in STATUSES_WEIGHTS:
        acc += w
        if r < acc:
            return status
    return RequestStatus.GRANTED


def generate_rows(count: int = 20, seed: int = 42) -> list[dict]:
    rng = random.Random(seed)
    base = datetime(2026, 2, 2, 8, 0, tzinfo=SAST)  # Monday

    rows: list[dict] = []
    existing_ids: list[str] = []

    for i in range(count):
        requester, email, dept, manager = REQUESTERS[i % len(REQUESTERS)]
        reason, impact, urgency = REASONS[i % len(REASONS)]
        priority = priority_matrix(impact, urgency)
        owner, team = route_owner(reason)

        offset_days = rng.randint(0, 20)
        offset_hours = rng.randint(8, 16)
        submitted_at = base + timedelta(days=offset_days, hours=offset_hours)
        submitted_at = submitted_at.replace(minute=0, second=0, microsecond=0)

        revoke_by = (submitted_at + timedelta(days=rng.randint(30, 90))).date()
        request_id = next_request_id(existing_ids)
        existing_ids.append(request_id)

        status = _random_status(rng)
        decision: Decision | None = None
        decision_at: str | None = None
        granted_at: str | None = None
        revoked_at: str | None = None

        if status in (RequestStatus.GRANTED, RequestStatus.APPROVED):
            decision = Decision.APPROVED
            decision_at = (submitted_at + timedelta(hours=rng.randint(1, 16))).isoformat()
        elif status == RequestStatus.REJECTED:
            decision = Decision.REJECTED
            decision_at = (submitted_at + timedelta(hours=rng.randint(1, 16))).isoformat()

        if status == RequestStatus.GRANTED:
            granted_at = (submitted_at + timedelta(hours=rng.randint(8, 40))).isoformat()
            if rng.random() < 0.25:
                revoked_at = (submitted_at + timedelta(days=rng.randint(2, 60))).isoformat()
                status = RequestStatus.REVOKED
        elif status == RequestStatus.REVOKED:
            decision = Decision.APPROVED
            decision_at = (submitted_at + timedelta(hours=rng.randint(1, 16))).isoformat()
            granted_at = (submitted_at + timedelta(hours=rng.randint(8, 40))).isoformat()
            revoked_at = (submitted_at + timedelta(days=rng.randint(2, 30))).isoformat()

        rows.append({
            "request_id": request_id,
            "submitted_at": submitted_at.isoformat(),
            "requester_name": requester,
            "requester_email": email,
            "requester_dept": dept,
            "tool": rng.choice(TOOLS),
            "business_reason": reason,
            "manager": manager,
            "priority": priority.value,
            "impact": impact,
            "urgency": urgency,
            "owner": owner,
            "team": team,
            "decision": decision.value if decision else "",
            "decision_at": decision_at or "",
            "granted_at": granted_at or "",
            "revoke_by": revoke_by.isoformat(),
            "revoked_at": revoked_at or "",
            "status": status.value,
        })

    return rows


def write_csv(rows: list[dict], path: Path = SEED_PATH) -> None:
    fieldnames = [
        "request_id", "submitted_at", "requester_name", "requester_email", "requester_dept",
        "tool", "business_reason", "manager", "priority", "impact", "urgency",
        "owner", "team", "decision", "decision_at", "granted_at", "revoke_by",
        "revoked_at", "status",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    rows = generate_rows()
    write_csv(rows)
    print(f"Wrote {len(rows)} rows to {SEED_PATH}")


if __name__ == "__main__":
    main()
