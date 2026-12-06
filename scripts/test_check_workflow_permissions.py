"""Tests for top-level workflow permissions YAML analysis (CI-025)."""

from __future__ import annotations

import check_workflow_permissions as cwp
import pytest


@pytest.mark.parametrize(
    "workflow",
    [
        "name: Empty\non: push\npermissions: {}\njobs: {}\n",
        "name: ReadAll\non: push\npermissions: read-all\njobs: {}\n",
        (
            "name: Scoped\non: push\npermissions:\n"
            "  contents: read\n  packages: none\n  actions: read\njobs: {}\n"
        ),
        (
            "name: JobWrites\non: push\npermissions: {}\njobs:\n"
            "  publish:\n    runs-on: ubuntu-24.04\n    permissions:\n"
            "      contents: write\n      packages: write\n"
            "      id-token: write\n      security-events: write\n    steps: []\n"
            "  write_all_job:\n    runs-on: ubuntu-24.04\n"
            "    permissions: write-all\n    steps: []\n"
        ),
    ],
)
def test_accepts_safe_top_level_and_job_level_writes(workflow: str) -> None:
    """Empty, read-all, read/none mappings, and job-level writes pass.

    Args:
        workflow (str): Compliant workflow YAML text.
    """
    assert cwp.check_workflow_text(workflow, "ok.yml") == []


@pytest.mark.parametrize(
    "workflow",
    [
        "name: NoPerms\non: push\njobs:\n  build:\n    permissions:\n      contents: read\n",
        "",
        "# comment only\n",
        "- item1\n- item2\n",
        "just a scalar\n",
    ],
)
def test_flags_missing_or_non_mapping_permissions_at_line_one(workflow: str) -> None:
    """Missing permissions, empty files, and non-mapping roots report line 1.

    Args:
        workflow (str): Non-compliant workflow YAML text.
    """
    findings = cwp.check_workflow_text(workflow, ".github/workflows/missing.yml")
    assert [(f.path, f.line) for f in findings] == [
        (".github/workflows/missing.yml", 1)
    ]
    assert "CI-025" in findings[0].message


@pytest.mark.parametrize(
    ("workflow", "expected_line", "expected_token"),
    [
        (
            (
                "name: WriteAll\non:\n  push:\n    branches: [main]\n\n"
                "permissions: write-all\n\njobs: {}\n"
            ),
            6,
            "write-all",
        ),
        ("name: Null\non: push\npermissions:\njobs: {}\n", 3, "null"),
        ("name: Seq\non: push\npermissions:\n  - read\njobs: {}\n", 3, "<sequence>"),
    ],
)
def test_flags_disallowed_top_level_permissions_values(
    workflow: str, expected_line: int, expected_token: str
) -> None:
    """Top-level write-all, null, and sequence permissions fail on their key line.

    Args:
        workflow (str): Workflow YAML with invalid top-level permissions value.
        expected_line (int): 1-based line number of ``permissions``.
        expected_token (str): Expected offending token in the finding message.
    """
    findings = cwp.check_workflow_text(workflow, "wf/bad.yml")
    assert [f.line for f in findings] == [expected_line]
    assert expected_token in findings[0].message
    assert "CI-025" in findings[0].message
    assert (
        findings[0]
        .format_annotation()
        .startswith(f"::error file=wf/bad.yml,line={expected_line}::")
    )


def test_flags_each_top_level_write_scope_with_exact_line() -> None:
    """Each offending top-level write scope emits its own line-accurate finding."""
    workflow = (
        "name: DevOps Security\non:\n  workflow_dispatch:\n\n"
        "permissions:\n  contents: read\n  packages: read\n"
        "  security-events: write\n  actions: none\n  id-token: write\n\n"
        "jobs:\n  scan:\n    permissions:\n      security-events: write\n"
        "    runs-on: ubuntu-24.04\n    steps: []\n"
    )
    findings = cwp.check_workflow_text(workflow, ".github/workflows/sec.yml")
    assert [(f.line, f.path) for f in findings] == [
        (8, ".github/workflows/sec.yml"),
        (10, ".github/workflows/sec.yml"),
    ]
    assert "security-events" in findings[0].message and "CI-025" in findings[0].message
    assert "id-token" in findings[1].message and "CI-025" in findings[1].message


def test_flags_invalid_scope_values_and_non_string_keys() -> None:
    """Unknown scalar, mapping, boolean value, and numeric key are rejected."""
    workflow = (
        "name: BadScope\non: push\npermissions:\n"
        "  contents: admin\n  issues: {}\n  packages: true\n  123: write\njobs: {}\n"
    )
    findings = cwp.check_workflow_text(workflow, "bad-scope.yml")
    assert [f.line for f in findings] == [4, 5, 6, 7]
    expected = ("admin", "<mapping>", "true", "123")
    assert all(tok in f.message for tok, f in zip(expected, findings, strict=True))


def test_line_numbers_come_from_yaml_marks_not_text_search() -> None:
    """Comments mentioning permissions or write do not shift reported line numbers."""
    workflow = (
        "# permissions: write-all\n# security-events: write\n"
        "name: CommentsFirst\non: push\n"
        "# Another comment about security-events: write\n"
        "permissions:\n  contents: read\n"
        "  # security-events: write (commented out)\n"
        "  security-events: write\njobs: {}\n"
    )
    findings = cwp.check_workflow_text(workflow, "comments.yml")
    assert [f.line for f in findings] == [9]
    assert "security-events" in findings[0].message
