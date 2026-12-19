"""Revocation rules shared by the API and tests.

Daily sweep: revoke access where status is granted and revoke_by <= today
(Africa/Johannesburg). KPI 4 counts granted requests with revoke_by < today.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Mapping, Sequence
from zoneinfo import ZoneInfo

SAST = ZoneInfo("Africa/Johannesburg")


def _as_date(value: date | datetime | str) -> date:
    if isinstance(value, datetime):
        return value.astimezone(SAST).date() if value.tzinfo else value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def _as_sast(value: datetime | None) -> datetime:
    if value is None:
        return datetime.now(SAST)
    if value.tzinfo is None:
        return value.replace(tzinfo=SAST)
    return value.astimezone(SAST)


def _status(row: Mapping[str, Any]) -> str:
    value = row.get("status")
    return str(getattr(value, "value", value)).lower()


def is_due_for_revocation(
    request: Mapping[str, Any],
    today: date | datetime | str | None = None,
) -> bool:
    if today is None:
        today = datetime.now(SAST).date()
    today_date = _as_date(today)
    if _status(request) != "granted":
        return False
    revoke_by = request.get("revoke_by")
    if not revoke_by:
        return False
    return _as_date(revoke_by) <= today_date


def is_overdue_access(
    request: Mapping[str, Any],
    today: date | datetime | str | None = None,
) -> bool:
    if today is None:
        today = datetime.now(SAST).date()
    today_date = _as_date(today)
    if _status(request) != "granted":
        return False
    revoke_by = request.get("revoke_by")
    if not revoke_by:
        return False
    return _as_date(revoke_by) < today_date


def overdue_access_count(
    requests: Sequence[Mapping[str, Any]],
    today: date | datetime | str | None = None,
) -> int:
    return sum(1 for request in requests if is_overdue_access(request, today))


def revoke_due_requests(
    requests: Sequence[Mapping[str, Any]],
    now: datetime | None = None,
) -> tuple[list[dict[str, Any]], list[str]]:
    """Return updated row copies and the IDs revoked in this sweep."""
    now_sast = _as_sast(now)
    today = now_sast.date()
    revoked_at = now_sast.isoformat()

    updated: list[dict[str, Any]] = []
    revoked_ids: list[str] = []
    for request in requests:
        row = dict(request)
        if is_due_for_revocation(row, today):
            row["status"] = "revoked"
            row["revoked_at"] = revoked_at
            revoked_ids.append(str(row.get("request_id", "")))
        updated.append(row)
    return updated, revoked_ids
