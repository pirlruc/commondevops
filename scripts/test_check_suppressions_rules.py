"""Tests for suppression citations, exemptions, thresholds, and advisories."""

from __future__ import annotations

import datetime as dt

import check_suppressions as sup
import pytest


def j(*parts: str) -> str:
    """Join fragments so this file does not contain a marker."""
    return "".join(parts)


TODAY = dt.date(2026, 12, 3)
VALID = {
    "id": "PY-QUAL-001",
    "epic": "QUAL-001",
    "approved_by": "Engineering Lead",
    "review": "2026-12-10",
}


def test_suppression_rejects_missing_or_unknown_citation() -> None:
    """Uncited and unknown deviation markers fail closed."""
    added = [("a.py", j("x  # ", "noqa"))]
    assert (
        "no deviation"
        in sup.suppression_problems(added, [VALID], today=TODAY, max_days=14)[0]
    )
    cited = [("a.py", j("x  # ", "noqa  # deviation: PY-QUAL-009"))]
    assert (
        "not in"
        in sup.suppression_problems(cited, [VALID], today=TODAY, max_days=14)[0]
    )


@pytest.mark.parametrize(
    ("override", "drop_key", "expected"),
    [
        ({}, "epic", "needs epic"),
        ({"review": "soon"}, None, "review date"),
        ({"review": "2026-01-01"}, None, "past"),
        ({"review": "2027-06-01"}, None, "more than"),
    ],
)
def test_suppression_rejects_bad_deviation_metadata(
    override: dict[str, str], drop_key: str | None, expected: str
) -> None:
    """Incomplete, unparseable, expired, and far-future deviations fail."""
    entry = {**VALID, **override}
    if drop_key:
        entry.pop(drop_key)
    line = [("a.py", j("x  # ", "noqa  # deviation: PY-QUAL-001"))]
    problems = sup.suppression_problems(line, [entry], today=TODAY, max_days=14)
    assert expected in problems[0]


def test_suppression_accepts_valid_and_rejects_empty_except() -> None:
    """A complete, in-window deviation passes; multiline except/pass fails."""
    line = [("a.py", j("x  # ", "noqa  # deviation: PY-QUAL-001"))]
    assert sup.suppression_problems(line, [VALID], today=TODAY, max_days=14) == []
    empty = [
        ("a.py", "try:"),
        ("a.py", "    except ValueError:"),
        ("a.py", j("        ", "pass")),
    ]
    found = sup.suppression_problems(empty, [], today=TODAY, max_days=14)
    assert any("empty except" in item for item in found)


@pytest.mark.parametrize(
    ("path", "expect_problem"),
    [
        ("scripts/check_suppressions.py", False),
        ("pkg/check_suppressions.py", True),
        ("build/gen.py", True),
    ],
)
def test_default_exemption_scope(path: str, expect_problem: bool) -> None:
    """Only exact exempt repo-relative paths are skipped; build/ is scanned."""
    line = [(path, j("x  # ", "noqa"))]
    assert bool(sup.suppression_problems(line, [], today=TODAY, max_days=14)) is expect_problem


@pytest.mark.parametrize(
    ("key", "old", "new", "expected"),
    [
        ("statement_coverage", 95, 90, True),
        ("statement_coverage", 90, 95, False),
        ("max_cyclomatic_complexity", 8, 12, True),
        ("max_cyclomatic_complexity", 12, 8, False),
        ("mutation_score_min", 70, 60, True),
        ("pr_size_soft_limit_lines", 400, 800, True),
        ("min_image_efficiency_percent", 95, 94.5, True),
        ("min_maintainability_index", 40, 30, True),
        ("avg_maintainability_index", 60, 50, True),
        ("avg_cyclomatic_complexity", 5, 6, True),
        ("dependency_update_cooldown_days", 7, 3, True),
        ("dependency_update_open_pr_limit", 5, 9, True),
        ("security_rescan_interval_days", 30, 60, True),
        ("viewport_width_min_css_px", 320, 480, True),
        ("viewport_width_min_css_px", 320, 300, False),
        ("tool_name", 1, 2, False),
    ],
)
def test_weaker_change_direction(
    key: str, old: float, new: float, expected: bool
) -> None:
    """Coverage may rise and caps may fall; the opposite is a lowering."""
    assert sup.weaker_change(key, old, new) is expected


def test_threshold_and_deviation_gap_problems() -> None:
    """Threshold lowerings and incomplete deviation entries are reported."""
    problems = sup.threshold_problems(
        "statement_coverage: 95\nextra: 1\n",
        "statement_coverage: 90\nextra: 3\nnew_key: 1\n",
        "python/profile.thresholds.yml",
    )
    assert problems == [
        "python/profile.thresholds.yml: statement_coverage lowered from 95 to 90"
    ]
    old = "deviations:\n  - id: PY-QUAL-001\n"
    new = (
        "deviations:\n  - id: PY-QUAL-001\n  - id: CPP-TEST-003\n    epic: T\n    approved_by: Lead\n"
        "  - id: CPP-LINT-004\n    epic: T\n"
    )
    assert sup.deviation_gap_problems(old, new) == [
        "docs/guardrail-deviations.yml: CPP-LINT-004 needs epic and approved_by"
    ]


def test_assertion_advisory_only_when_net_removed() -> None:
    """Replacing an assertion is quiet. Dropping one is an advisory."""
    added = [("tests/test_a.py", "assert kept")]
    removed = [("tests/test_a.py", "assert gone"), ("tests/test_a.py", "assert also")]
    assert sup.assertion_advisories(added, removed)
    assert sup.assertion_advisories(added, [("tests/test_a.py", "assert gone")]) == []
    assert sup.assertion_advisories([], [("src/app.py", "assert x")]) == []


@pytest.mark.parametrize("name", [".semgrepignore", ".gitleaksignore"])
def test_ignore_files_without_trailing_comments(name: str) -> None:
    """The citation is on the comment directly above the entry."""
    cite = (name, "# deviation: PY-QUAL-001")
    entry = (name, "vendor/")

    def found(*added: tuple[str, str]) -> int:
        return len(sup.suppression_problems(list(added), [VALID], today=TODAY, max_days=14))

    assert found(cite, entry) == 0
    assert found(entry) == 1
    assert found(cite, entry, entry) == 1
    assert found(("other", cite[1]), entry) == 1
