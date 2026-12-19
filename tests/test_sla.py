"""SLA clock rules from docs/kpi-definitions.md."""

from datetime import datetime, date

import pytest

from app.schema import RequestPriority
from app.sla import (
    SA_HOLIDAYS_2026,
    SAST,
    business_hours_between,
    is_breached,
    target_hours_for,
)

# 2026-01-02 is a Friday. 2026-01-05 is the following Monday.
FRI_1600 = datetime(2026, 1, 2, 16, 0, tzinfo=SAST)
SUN_1200 = datetime(2026, 1, 4, 12, 0, tzinfo=SAST)
MON_0800 = datetime(2026, 1, 5, 8, 0, tzinfo=SAST)
MON_0959 = datetime(2026, 1, 5, 9, 59, tzinfo=SAST)
MON_1000 = datetime(2026, 1, 5, 10, 0, tzinfo=SAST)
MON_1200 = datetime(2026, 1, 5, 12, 0, tzinfo=SAST)
MON_1459 = datetime(2026, 1, 5, 14, 59, tzinfo=SAST)
MON_1500 = datetime(2026, 1, 5, 15, 0, tzinfo=SAST)
MON_1700 = datetime(2026, 1, 5, 17, 0, tzinfo=SAST)
TUE_0800 = datetime(2026, 1, 6, 8, 0, tzinfo=SAST)


class TestBusinessHours:
    def test_friday_1600_reaches_tuesday_not_sunday(self):
        # Friday 16:00-17:00 is 1h. Sunday is still outside the window.
        # Tuesday 08:00 has consumed Friday plus a full Monday (10h), so an
        # 8h target is already breached. It is not breached on Sunday.
        assert business_hours_between(FRI_1600, SUN_1200) == pytest.approx(1.0)
        assert business_hours_between(FRI_1600, TUE_0800) == pytest.approx(10.0)
        assert is_breached(8, FRI_1600, now=SUN_1200) is False
        assert is_breached(8, FRI_1600, now=TUE_0800) is True

    def test_eight_hours_lands_monday_afternoon(self):
        # 1h on Friday + 7h on Monday = Monday 15:00 exactly.
        assert business_hours_between(FRI_1600, MON_1500) == pytest.approx(8.0)

    def test_weekend_and_hours_outside_window_are_zero(self):
        assert business_hours_between(SUN_1200, MON_0800) == pytest.approx(0.0)
        early = datetime(2026, 1, 5, 7, 0, tzinfo=SAST)
        assert business_hours_between(early, MON_0800) == pytest.approx(0.0)

    def test_full_weekday_is_nine_hours(self):
        assert business_hours_between(MON_0800, MON_1700) == pytest.approx(9.0)

    def test_end_before_start_is_zero(self):
        assert business_hours_between(MON_1200, MON_0800) == pytest.approx(0.0)

    def test_naive_datetimes_are_sast(self):
        start = datetime(2026, 1, 5, 8, 0)
        end = datetime(2026, 1, 5, 10, 0)
        assert business_hours_between(start, end) == pytest.approx(2.0)


class TestPause:
    def test_paused_clock_excludes_waiting_time(self):
        # Waiting on the requester for all of Monday removes those 9h.
        # Manager approval is not a pause: with no interval, Monday counts.
        paused = [(MON_0800, MON_1700)]
        assert business_hours_between(FRI_1600, TUE_0800, paused) == pytest.approx(1.0)
        assert business_hours_between(FRI_1600, TUE_0800) == pytest.approx(10.0)
        assert is_breached(8, FRI_1600, paused, now=TUE_0800) is False

    def test_partial_pause_inside_the_window(self):
        pause = [(datetime(2026, 1, 5, 9, 0, tzinfo=SAST), datetime(2026, 1, 5, 11, 0, tzinfo=SAST))]
        assert business_hours_between(MON_0800, MON_1200, pause) == pytest.approx(2.0)

    def test_overlapping_pauses_are_not_double_counted(self):
        pauses = [
            (datetime(2026, 1, 5, 9, 0, tzinfo=SAST), datetime(2026, 1, 5, 11, 0, tzinfo=SAST)),
            (datetime(2026, 1, 5, 10, 0, tzinfo=SAST), datetime(2026, 1, 5, 12, 0, tzinfo=SAST)),
        ]
        assert business_hours_between(MON_0800, MON_1200, pauses) == pytest.approx(1.0)


class TestBreachThreshold:
    def test_breach_detected_exactly_at_threshold(self):
        assert is_breached(8, FRI_1600, now=MON_1500) is True
        assert is_breached(8, FRI_1600, now=MON_1459) is False

    def test_urgent_two_hours_vs_standard_eight(self):
        assert is_breached(2, MON_0800, now=MON_1000) is True
        assert is_breached(2, MON_0800, now=MON_0959) is False
        assert is_breached(8, MON_0800, now=MON_1000) is False

    def test_targets_from_config(self):
        assert target_hours_for(RequestPriority.P1) == 2
        assert target_hours_for("P2") == 8
        assert target_hours_for(RequestPriority.P4) == 8


class TestHolidays:
    def test_known_2026_public_holidays(self):
        expected = {
            date(2026, 1, 1),
            date(2026, 3, 21),
            date(2026, 4, 3),
            date(2026, 4, 6),
            date(2026, 4, 27),
            date(2026, 5, 1),
            date(2026, 6, 16),
            date(2026, 8, 9),
            date(2026, 8, 10),
            date(2026, 9, 24),
            date(2026, 12, 16),
            date(2026, 12, 25),
            date(2026, 12, 26),
        }
        assert expected <= SA_HOLIDAYS_2026

    def test_sunday_holiday_is_observed_monday_saturday_is_not(self):
        # Women's Day is Sunday 9 Aug 2026; the observed Monday is a holiday.
        # Human Rights Day is Saturday 21 Mar 2026; the following Monday is not.
        womens_monday = datetime(2026, 8, 10, 8, 0, tzinfo=SAST)
        womens_monday_end = datetime(2026, 8, 10, 17, 0, tzinfo=SAST)
        assert business_hours_between(womens_monday, womens_monday_end) == pytest.approx(0.0)

        after_saturday_holiday = datetime(2026, 3, 23, 8, 0, tzinfo=SAST)
        after_saturday_holiday_end = datetime(2026, 3, 23, 17, 0, tzinfo=SAST)
        assert business_hours_between(after_saturday_holiday, after_saturday_holiday_end) == pytest.approx(9.0)

    def test_freedom_day_monday_is_excluded(self):
        # Friday 24 Apr 16:00 through Tuesday 28 Apr 09:00.
        # Monday 27 Apr is Freedom Day, so only Friday 16:00-17:00 and Tuesday 08:00-09:00 count.
        start = datetime(2026, 4, 24, 16, 0, tzinfo=SAST)
        end = datetime(2026, 4, 28, 9, 0, tzinfo=SAST)
        assert business_hours_between(start, end) == pytest.approx(2.0)
