"""Tests for removed, non-numeric, and in-place changed gates."""

from __future__ import annotations

import check_suppressions as sup
import pytest


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("min_coverage: 95\n", "", "min_coverage removed"),
        ("shfmt_required: true\n", "shfmt_required: false\n", "from true to false"),
        ("sops_private_key_in_ci: false\n", "sops_private_key_in_ci: true\n", "to true"),
        ("vuln_fail_on_severity: high\n", "vuln_fail_on_severity: critical\n", "to critical"),
        ("hadolint_failure_threshold: warning\n", "hadolint_failure_threshold:\n", "lowered"),
        ('license_deny_list: ["A", "B"]\n', 'license_deny_list: ["A"]\n', "from A, B to A"),
        ("iac_fail_on: high,medium\n", "iac_fail_on: high\n", "from high, medium to high"),
    ],
)
def test_removed_and_non_numeric_gates(old: str, new: str, message: str) -> None:
    """A deleted key and a weaker flag, severity, or list are lowerings."""
    problems = sup.threshold_problems(old, new, "p.yml")
    assert len(problems) == 1
    assert message in problems[0]


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("shfmt_required: false\n", "shfmt_required: true\n"),
        ("vuln_fail_on_severity: high\n", "vuln_fail_on_severity: medium\n"),
        ('license_deny_list: ["A"]\n', 'license_deny_list: ["B", "A"]\n'),
        ("license_allow_list: []\n", 'license_allow_list:\n  - "MIT"\n'),
        ("x: 1  # old note\n", "x: 1  # new note\n"),
    ],
)
def test_stricter_and_neutral_gates_pass(old: str, new: str) -> None:
    """A stricter value, a caller's allow list, and a comment are not lowerings."""
    assert sup.threshold_problems(old, new, "p.yml") == []


def test_removed_key_needs_an_approved_deviation() -> None:
    """Only the named key may leave, and a lowered value never passes this way."""
    problems = ["p.yml: a removed", "p.yml: b removed", "p.yml: a lowered from 2 to 1"]
    entry = {"id": "X-001", "key": "a", "epic": "E", "approved_by": "Lead"}
    assert sup.without_recorded(problems, [entry]) == problems[1:]
    assert sup.without_recorded(problems, [{"id": "X-001", "key": "a"}]) == problems


def test_changed_deviation_entries_are_checked() -> None:
    """Loosening an old entry in place, or dropping its approver, fails."""
    old = (
        "  - id: X-001\n    key: k\n    repo_value: 90\n    epic: E\n"
        "    approved_by: Lead\n    review: 2026-12-10\n"
    )
    moved = old.replace("90", "80")
    assert "keeps its review date" in sup.deviation_gap_problems(old, moved)[0]
    assert sup.deviation_gap_problems(old, moved.replace("12-10", "12-14")) == []
    assert "needs epic" in sup.deviation_gap_problems(old, old.replace("    epic: E\n", ""))[0]
