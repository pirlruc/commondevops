"""Stdlib-only 5-field UTC cron parsing and trailing-window statistics.

Supports standard 5-field cron expressions (``minute hour dom month dow``) with
lists, ranges, steps, and Sunday as ``0`` or ``7``. Standard cron OR semantics
apply when both day-of-month and day-of-week are restricted.
"""

from __future__ import annotations

import datetime as dt
import itertools
from collections.abc import Sequence
from dataclasses import dataclass

DEFAULT_LOOKBACK_DAYS = 400


@dataclass(frozen=True)
class CronSchedule:
    """Parsed 5-field UTC cron schedule.

    Attributes:
        expr (str): Original 5-field cron expression.
        minutes (tuple[int, ...]): Sorted matching minutes (0-59).
        hours (tuple[int, ...]): Sorted matching hours (0-23).
        dom (frozenset[int]): Matching days of month (1-31).
        months (frozenset[int]): Matching months (1-12).
        dow (frozenset[int]): Matching days of week (0-6, 0=Sunday).
        dom_wildcard (bool): Whether the day-of-month field was ``*``.
        dow_wildcard (bool): Whether the day-of-week field was ``*``.
        day_minutes (tuple[int, ...]): Sorted fire minutes since midnight.
        intra_day_max_gap (dt.timedelta | None): Largest intra-day gap.
    """

    expr: str
    minutes: tuple[int, ...]
    hours: tuple[int, ...]
    dom: frozenset[int]
    months: frozenset[int]
    dow: frozenset[int]
    dom_wildcard: bool
    dow_wildcard: bool
    day_minutes: tuple[int, ...]
    intra_day_max_gap: dt.timedelta | None

    def matches_date(self, day: dt.date) -> bool:
        """Return whether ``day`` matches month and dom/dow rules.

        Standard cron OR semantics apply when both day-of-month and day-of-week
        are restricted (neither field is ``*``).

        Args:
            day (dt.date): Calendar date in UTC.

        Returns:
            bool: True when the cron can fire on ``day``.
        """
        if day.month not in self.months:
            return False
        dom_ok = day.day in self.dom
        dow_ok = (day.weekday() + 1) % 7 in self.dow
        if self.dom_wildcard:
            return dow_ok
        if self.dow_wildcard:
            return dom_ok
        return dom_ok or dow_ok


def _parse_int(token: str, min_val: int, max_val: int, label: str) -> int:
    """Parse an integer token and verify it lies in ``[min_val, max_val]``.

    Args:
        token (str): Raw integer string.
        min_val (int): Minimum allowed integer value.
        max_val (int): Maximum allowed integer value.
        label (str): Field name used in error messages.

    Returns:
        int: Parsed integer within bounds.

    Raises:
        ValueError: If ``token`` is not an integer or is out of bounds.
    """
    try:
        value = int(token)
    except ValueError as exc:
        raise ValueError(f"invalid {label} value: {token!r}") from exc
    if not min_val <= value <= max_val:
        raise ValueError(f"{label} value {value} out of range [{min_val}, {max_val}]")
    return value


def _parse_cron_range(
    base: str, min_val: int, max_val: int, wildcard_max: int, has_step: bool, label: str
) -> tuple[int, int]:
    """Resolve inclusive ``(start, end)`` bounds for one cron token base.

    Args:
        base (str): Token portion before any ``/step`` suffix.
        min_val (int): Minimum allowed integer value.
        max_val (int): Maximum allowed integer value.
        wildcard_max (int): Upper bound used for ``*`` or stepped single values.
        has_step (bool): Whether a ``/step`` suffix was present.
        label (str): Field name used in error messages.

    Returns:
        tuple[int, int]: Inclusive ``(start, end)`` bounds.

    Raises:
        ValueError: If ``base`` is malformed or ``start > end``.
    """
    if base == "*":
        return min_val, wildcard_max
    if "-" in base:
        bounds = base.split("-")
        if len(bounds) != 2:
            raise ValueError(f"invalid {label} range: {base!r}")
        start = _parse_int(bounds[0], min_val, max_val, label)
        end = _parse_int(bounds[1], min_val, max_val, label)
        if start > end:
            raise ValueError(f"{label} range start {start} exceeds end {end}")
        return start, end
    val = _parse_int(base, min_val, max_val, label)
    return val, wildcard_max if has_step else val


def _parse_cron_part(
    part: str, min_val: int, max_val: int, wildcard_max: int, label: str
) -> list[int]:
    """Parse one comma-separated cron token (``*``, ``n``, ``a-b``, ``*/s``, ``a-b/s``).

    Args:
        part (str): Single comma-delimited field element.
        min_val (int): Minimum allowed integer value.
        max_val (int): Maximum allowed integer value.
        wildcard_max (int): Upper bound used for ``*`` or stepped values.
        label (str): Field name used in error messages.

    Returns:
        list[int]: Integers matched by ``part``.

    Raises:
        ValueError: If ``part`` is empty or contains more than one ``/``.
    """
    pieces = part.split("/")
    if not part or len(pieces) > 2:
        raise ValueError(f"invalid {label} token: {part!r}")
    has_step = len(pieces) == 2
    step = _parse_int(pieces[1], 1, max_val, f"{label} step") if has_step else 1
    start, end = _parse_cron_range(
        pieces[0], min_val, max_val, wildcard_max, has_step, label
    )
    return list(range(start, end + 1, step))


def parse_cron_field(
    field: str,
    min_val: int,
    max_val: int,
    label: str,
    *,
    wildcard_max: int | None = None,
    wrap_seven: bool = False,
) -> tuple[int, ...]:
    """Parse one 5-field cron component into a sorted tuple of matching integers.

    Args:
        field (str): Raw cron field string (for example ``*/15`` or ``1-5``).
        min_val (int): Minimum allowed integer value.
        max_val (int): Maximum allowed integer value.
        label (str): Field name used in error messages.
        wildcard_max (int | None): Upper bound for ``*`` (defaults to ``max_val``).
        wrap_seven (bool): When True, normalizes ``7`` to ``0`` (Sunday).

    Returns:
        tuple[int, ...]: Sorted unique integers matching the field.
    """
    upper_wild = max_val if wildcard_max is None else wildcard_max
    values = {
        0 if (wrap_seven and num == 7) else num
        for part in field.split(",")
        for num in _parse_cron_part(part, min_val, max_val, upper_wild, label)
    }
    return tuple(sorted(values))


def _max_intra_day_gap(day_minutes: tuple[int, ...]) -> dt.timedelta | None:
    """Return the largest gap between consecutive minutes on a single day.

    Args:
        day_minutes (tuple[int, ...]): Sorted fire minutes since midnight.

    Returns:
        dt.timedelta | None: Largest intra-day gap, or None if fewer than two fires.
    """
    if len(day_minutes) < 2:
        return None
    return dt.timedelta(
        minutes=max(curr - prev for prev, curr in itertools.pairwise(day_minutes))
    )


def parse_cron(expr: str) -> CronSchedule:
    """Parse a standard 5-field UTC cron expression.

    Args:
        expr (str): Cron expression ``minute hour dom month dow``.

    Returns:
        CronSchedule: Parsed schedule with precomputed daily fire minutes.

    Raises:
        ValueError: If ``expr`` does not contain 5 valid fields.
    """
    fields = expr.strip().split()
    if len(fields) != 5:
        raise ValueError(f"expected 5 cron fields, got {len(fields)}: {expr!r}")
    minutes = parse_cron_field(fields[0], 0, 59, "minute")
    hours = parse_cron_field(fields[1], 0, 23, "hour")
    dom = frozenset(parse_cron_field(fields[2], 1, 31, "day-of-month"))
    months = frozenset(parse_cron_field(fields[3], 1, 12, "month"))
    dow = frozenset(
        parse_cron_field(
            fields[4], 0, 7, "day-of-week", wildcard_max=6, wrap_seven=True
        )
    )
    day_minutes = tuple(hour * 60 + minute for hour in hours for minute in minutes)
    return CronSchedule(
        expr=expr.strip(),
        minutes=minutes,
        hours=hours,
        dom=dom,
        months=months,
        dow=dow,
        dom_wildcard=fields[2] == "*",
        dow_wildcard=fields[4] == "*",
        day_minutes=day_minutes,
        intra_day_max_gap=_max_intra_day_gap(day_minutes),
    )


def _day_fire_minutes(
    schedules: Sequence[CronSchedule], day: dt.date
) -> tuple[tuple[int, ...], dt.timedelta | None]:
    """Return sorted fire minutes and intra-day max gap for ``day``.

    Args:
        schedules (Sequence[CronSchedule]): Parsed schedules for one workflow.
        day (dt.date): UTC calendar date.

    Returns:
        tuple[tuple[int, ...], dt.timedelta | None]: Merged minutes and max gap.
    """
    matched = [sched for sched in schedules if sched.matches_date(day)]
    if not matched:
        return (), None
    if len(matched) == 1:
        return matched[0].day_minutes, matched[0].intra_day_max_gap
    merged = tuple(sorted(set().union(*(s.day_minutes for s in matched))))
    return merged, _max_intra_day_gap(merged)


def _advance_boundary_day(
    day_start: dt.datetime,
    day_minutes: tuple[int, ...],
    bounds: tuple[dt.datetime, dt.datetime],
    state: tuple[dt.datetime | None, dt.timedelta | None],
) -> tuple[dt.datetime | None, dt.timedelta | None]:
    """Advance ``(prev_fire, max_gap)`` across a partial boundary UTC day.

    Args:
        day_start (dt.datetime): Midnight UTC of the day being scanned.
        day_minutes (tuple[int, ...]): Sorted fire minutes on this day.
        bounds (tuple[dt.datetime, dt.datetime]): Inclusive ``(start, end)`` window.
        state (tuple[dt.datetime | None, dt.timedelta | None]): Running scan state.

    Returns:
        tuple[dt.datetime | None, dt.timedelta | None]: Updated ``(prev_fire, max_gap)``.
    """
    window_start, utc_now = bounds
    prev_fire, max_gap = state
    for offset in day_minutes:
        fire = day_start + dt.timedelta(minutes=offset)
        if window_start <= fire <= utc_now:
            if prev_fire is not None:
                gap = fire - prev_fire
                max_gap = gap if max_gap is None else max(max_gap, gap)
            prev_fire = fire
    return prev_fire, max_gap


def _advance_interior_day(
    day_start: dt.datetime,
    day_minutes: tuple[int, ...],
    intra_gap: dt.timedelta | None,
    state: tuple[dt.datetime | None, dt.timedelta | None],
) -> tuple[dt.datetime | None, dt.timedelta | None]:
    """Advance ``(prev_fire, max_gap)`` in O(1) across a full interior UTC day.

    Args:
        day_start (dt.datetime): Midnight UTC of the day being scanned.
        day_minutes (tuple[int, ...]): Sorted fire minutes on this day.
        intra_gap (dt.timedelta | None): Largest intra-day gap for ``day_minutes``.
        state (tuple[dt.datetime | None, dt.timedelta | None]): Running scan state.

    Returns:
        tuple[dt.datetime | None, dt.timedelta | None]: Updated ``(prev_fire, max_gap)``.
    """
    prev_fire, max_gap = state
    first_fire = day_start + dt.timedelta(minutes=day_minutes[0])
    last_fire = day_start + dt.timedelta(minutes=day_minutes[-1])
    candidates = [g for g in (max_gap, intra_gap) if g is not None]
    if prev_fire is not None:
        candidates.append(first_fire - prev_fire)
    return last_fire, max(candidates) if candidates else None


def schedule_window_stats(
    schedules: Sequence[CronSchedule],
    now: dt.datetime,
    lookback_days: int = DEFAULT_LOOKBACK_DAYS,
) -> tuple[dt.datetime | None, dt.timedelta | None]:
    """Compute the latest expected fire time and largest inter-fire period.

    Scans day by day across ``[now - lookback_days, now]`` in UTC.

    Args:
        schedules (Sequence[CronSchedule]): Parsed schedules for a workflow.
        now (dt.datetime): Reference timestamp (converted to UTC).
        lookback_days (int): Trailing window length in days.

    Returns:
        tuple[dt.datetime | None, dt.timedelta | None]: ``(latest_fire, period)``.
    """
    utc_now = now.astimezone(dt.UTC)
    window_start = utc_now - dt.timedelta(days=lookback_days)
    start_date, end_date = window_start.date(), utc_now.date()
    state: tuple[dt.datetime | None, dt.timedelta | None] = (None, None)
    bounds = (window_start, utc_now)
    for offset in range((end_date - start_date).days + 1):
        day = start_date + dt.timedelta(days=offset)
        day_minutes, intra_gap = _day_fire_minutes(schedules, day)
        if not day_minutes:
            continue
        day_start = dt.datetime(day.year, day.month, day.day, tzinfo=dt.UTC)
        if day in (start_date, end_date):
            state = _advance_boundary_day(day_start, day_minutes, bounds, state)
        else:
            state = _advance_interior_day(day_start, day_minutes, intra_gap, state)
    latest_fire, max_gap = state
    if latest_fire is not None and max_gap is None:
        max_gap = dt.timedelta(days=lookback_days)
    return latest_fire, max_gap
