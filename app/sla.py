"""
Business-hours SLA clock.

Mon-Fri 08:00-17:00 Africa/Johannesburg. 2026 SA public holidays are
excluded. Pauses are limited to intervals passed by the caller (waiting on
the requester); manager approval time is not a pause.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Sequence
from zoneinfo import ZoneInfo

import yaml

from app.schema import RequestPriority

SAST = ZoneInfo("Africa/Johannesburg")
BUSINESS_START = time(8, 0)
BUSINESS_END = time(17, 0)

# Public Holidays Act: a holiday on Sunday is observed the following Monday.
# A holiday on Saturday is not moved.
SA_HOLIDAYS_2026 = {
    date(2026, 1, 1),   # New Year's Day
    date(2026, 3, 21),  # Human Rights Day (Saturday)
    date(2026, 4, 3),   # Good Friday
    date(2026, 4, 6),   # Family Day
    date(2026, 4, 27),  # Freedom Day
    date(2026, 5, 1),   # Workers' Day
    date(2026, 6, 16),  # Youth Day
    date(2026, 8, 9),   # National Women's Day (Sunday)
    date(2026, 8, 10),  # Women's Day observed
    date(2026, 9, 24),  # Heritage Day
    date(2026, 12, 16), # Day of Reconciliation
    date(2026, 12, 25), # Christmas Day
    date(2026, 12, 26), # Day of Goodwill (Saturday)
}

Pause = tuple[datetime, datetime]

_DEFAULT_SLA = {
    "targets_hours": {"standard": 8, "urgent": 2},
    "priority_class": {"P1": "urgent", "P2": "standard", "P3": "standard", "P4": "standard"},
}


def default_sla_path() -> Path:
    return Path(__file__).resolve().parents[1] / "config" / "sla.yaml"


def load_sla_config(path: str | Path | None = None) -> dict:
    if path is None:
        path = default_sla_path()
    p = Path(path)
    if not p.exists():
        return _DEFAULT_SLA
    with p.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    merged = {
        "targets_hours": dict(_DEFAULT_SLA["targets_hours"]),
        "priority_class": dict(_DEFAULT_SLA["priority_class"]),
    }
    if data.get("targets_hours"):
        merged["targets_hours"].update(data["targets_hours"])
    if data.get("priority_class"):
        merged["priority_class"].update(data["priority_class"])
    return merged


def target_hours_for(priority: RequestPriority | str, path: str | Path | None = None) -> float:
    key = priority.value if isinstance(priority, RequestPriority) else str(priority)
    cfg = load_sla_config(path)
    klass = cfg["priority_class"][key]
    return float(cfg["targets_hours"][klass])


def _as_sast(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=SAST)
    return dt.astimezone(SAST)


def _merge_pauses(intervals: Sequence[Pause]) -> list[Pause]:
    cleaned: list[list[datetime]] = []
    for start, end in intervals:
        start, end = _as_sast(start), _as_sast(end)
        if end <= start:
            continue
        cleaned.append([start, end])
    cleaned.sort(key=lambda pair: pair[0])
    merged: list[list[datetime]] = []
    for start, end in cleaned:
        if not merged or start > merged[-1][1]:
            merged.append([start, end])
        else:
            merged[-1][1] = max(merged[-1][1], end)
    return [(start, end) for start, end in merged]


def _overlap_seconds(a_start: datetime, a_end: datetime, b_start: datetime, b_end: datetime) -> float:
    start = max(a_start, b_start)
    end = min(a_end, b_end)
    if end <= start:
        return 0.0
    return (end - start).total_seconds()


def business_hours_between(
    start: datetime,
    end: datetime,
    pause_intervals: Sequence[Pause] | None = None,
) -> float:
    """Elapsed business hours in [start, end), minus pause intervals."""
    start = _as_sast(start)
    end = _as_sast(end)
    if end <= start:
        return 0.0

    pauses = _merge_pauses(pause_intervals or [])
    total_seconds = 0.0
    day = start.date()
    last = end.date()
    while day <= last:
        if day.weekday() < 5 and day not in SA_HOLIDAYS_2026:
            window_start = datetime.combine(day, BUSINESS_START, tzinfo=SAST)
            window_end = datetime.combine(day, BUSINESS_END, tzinfo=SAST)
            clip_start = max(window_start, start)
            clip_end = min(window_end, end)
            if clip_end > clip_start:
                seconds = (clip_end - clip_start).total_seconds()
                for pause_start, pause_end in pauses:
                    seconds -= _overlap_seconds(clip_start, clip_end, pause_start, pause_end)
                total_seconds += max(seconds, 0.0)
        day += timedelta(days=1)
    return total_seconds / 3600.0


def is_breached(
    target_hours: float,
    start: datetime,
    pause_intervals: Sequence[Pause] | None = None,
    now: datetime | None = None,
) -> bool:
    """True once elapsed business hours reach the target. Equal counts as a breach."""
    if now is None:
        now = datetime.now(SAST)
    return business_hours_between(start, now, pause_intervals) >= target_hours
