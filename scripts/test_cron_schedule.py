"""Tests for stdlib-only 5-field UTC cron parsing and window statistics."""

from __future__ import annotations

import datetime as dt

import cron_schedule as cron
import pytest

UTC = dt.UTC
REF_NOW = dt.datetime(2026, 12, 5, 10, 0, tzinfo=UTC)
MID_YEAR = dt.datetime(2026, 7, 1, 0, 0, tzinfo=UTC)


def test_parse_cron_lists_ranges_steps() -> None:
    """Cron parser handles comma lists, ranges, steps, and Sunday wrap."""
    sched = cron.parse_cron("0,15,30-45/5 */6 1-3,15 1,6,12 5-7")
    assert (sched.minutes, sched.hours) == (
        (0, 15, 30, 35, 40, 45),
        (0, 6, 12, 18),
    )
    assert (sched.dom, sched.months, sched.dow) == (
        frozenset({1, 2, 3, 15}),
        frozenset({1, 6, 12}),
        frozenset({0, 5, 6}),
    )
    assert (sched.dom_wildcard, sched.dow_wildcard) == (False, False)


def test_parse_cron_stepped_start_and_sunday_seven() -> None:
    """Stepped single values advance to field max and Sunday 7 maps to 0."""
    sched = cron.parse_cron("5/20 12 * * 7")
    assert (sched.minutes, sched.dow) == ((5, 25, 45), frozenset({0}))
    assert (sched.dom_wildcard, sched.dow_wildcard) == (True, False)


@pytest.mark.parametrize(
    "expr",
    [
        "* * * *",
        "60 * * * *",
        "0 24 * * *",
        "0 0 0 * *",
        "0 0 1 13 *",
        "0 0 * * 8",
        "0 0 5-2 * *",
        "0 0 1-2-3 * *",
        "*/0 * * * *",
        "*/1/2 * * * *",
        "1,,2 * * * *",
        "abc * * * *",
    ],
)
def test_parse_cron_rejects_malformed_expressions(expr: str) -> None:
    """Malformed cron expressions raise ValueError.

    Args:
        expr (str): Invalid 5-field cron expression to test.
    """
    with pytest.raises(ValueError):
        cron.parse_cron(expr)


@pytest.mark.parametrize(
    ("expr", "day", "expected"),
    [
        ("0 8 15 * 1", dt.date(2026, 12, 7), True),
        ("0 8 15 * 1", dt.date(2026, 12, 15), True),
        ("0 8 15 * 1", dt.date(2026, 12, 16), False),
        ("0 8 15 * *", dt.date(2026, 12, 15), True),
        ("0 8 15 * *", dt.date(2026, 12, 14), False),
        ("0 8 * * 1", dt.date(2026, 12, 7), True),
        ("0 8 * * 1", dt.date(2026, 12, 8), False),
        ("0 8 * 12 *", dt.date(2026, 12, 1), True),
        ("0 8 * 12 *", dt.date(2026, 11, 1), False),
    ],
)
def test_matches_date_dom_dow_and_month_rules(
    expr: str, day: dt.date, expected: bool
) -> None:
    """Standard cron OR semantics apply when both dom and dow are restricted.

    Args:
        expr (str): Cron expression under test.
        day (dt.date): Calendar date to check.
        expected (bool): Whether ``day`` should match ``expr``.
    """
    assert cron.parse_cron(expr).matches_date(day) is expected


@pytest.mark.parametrize(
    ("exprs", "now", "expected_latest", "expected_period"),
    [
        (
            ("13 4 * * *",),
            REF_NOW,
            dt.datetime(2026, 12, 5, 4, 13, tzinfo=UTC),
            dt.timedelta(days=1),
        ),
        (
            ("18 6 * * 1",),
            REF_NOW,
            dt.datetime(2026, 11, 30, 6, 18, tzinfo=UTC),
            dt.timedelta(days=7),
        ),
        (
            ("17 5 15 * *",),
            REF_NOW,
            dt.datetime(2026, 11, 15, 5, 17, tzinfo=UTC),
            dt.timedelta(days=31),
        ),
        (
            ("0 */6 * * *",),
            REF_NOW,
            dt.datetime(2026, 12, 5, 6, 0, tzinfo=UTC),
            dt.timedelta(hours=6),
        ),
        (
            ("0 6 * * 1", "0 18 * * 4"),
            REF_NOW,
            dt.datetime(2026, 12, 3, 18, 0, tzinfo=UTC),
            dt.timedelta(days=3, hours=12),
        ),
        (
            ("0 4 * * *", "0 16 * * *"),
            REF_NOW,
            dt.datetime(2026, 12, 5, 4, 0, tzinfo=UTC),
            dt.timedelta(hours=12),
        ),
        (
            ("0 0 1 1 *",),
            MID_YEAR,
            dt.datetime(2026, 1, 1, 0, 0, tzinfo=UTC),
            dt.timedelta(days=400),
        ),
        (
            ("0 0 31 2 *",),
            MID_YEAR,
            None,
            None,
        ),
    ],
)
def test_schedule_window_stats(
    exprs: tuple[str, ...],
    now: dt.datetime,
    expected_latest: dt.datetime | None,
    expected_period: dt.timedelta | None,
) -> None:
    """Period equals the largest inter-fire gap over the trailing 400 days.

    Args:
        exprs (tuple[str, ...]): Cron expressions attached to a workflow.
        now (dt.datetime): Reference UTC timestamp.
        expected_latest (dt.datetime | None): Expected most recent fire time.
        expected_period (dt.timedelta | None): Expected largest inter-fire gap.
    """
    schedules = [cron.parse_cron(expr) for expr in exprs]
    assert cron.schedule_window_stats(schedules, now) == (
        expected_latest,
        expected_period,
    )
