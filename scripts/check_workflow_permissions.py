#!/usr/bin/env python3
"""Check top-level GitHub Actions workflow permissions (CI-025).

OpenSSF Scorecard's Token-Permissions check emits every job-level write as an
alert whenever a workflow omits top-level ``permissions`` or grants any write
scope at the top level. Top-level ``permissions`` must therefore be empty
(``{}``), ``read-all``, or a mapping whose values are exclusively ``read`` or
``none``. Job-level permissions are ignored.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

import yaml

ALLOWED_LEVELS: frozenset[str] = frozenset({"read", "none"})
DEFAULT_WORKFLOWS_DIR = ".github/workflows"
STR_TAG = "tag:yaml.org,2002:str"
MISSING_MSG = "missing top-level 'permissions' block (CI-025)"


@dataclass(frozen=True)
class Finding:
    """One top-level workflow permissions violation.

    Attributes:
        path (str): Workflow file path emitted in the GitHub Actions annotation.
        line (int): 1-based line number from the YAML AST mark (or 1 if missing).
        message (str): Description naming the offending scope and ``CI-025``.
    """

    path: str
    line: int
    message: str

    def format_annotation(self) -> str:
        """Format this finding as a GitHub Actions error annotation.

        Returns:
            str: Single-line ``::error file=<path>,line=<n>::<message>`` string.
        """
        return f"::error file={self.path},line={self.line}::{self.message}"


@dataclass(frozen=True)
class ParseError:
    """A YAML parsing failure encountered while loading a workflow file.

    Attributes:
        path (str): Workflow file path emitted in the GitHub Actions annotation.
        line (int | None): 1-based error line if available from the YAML mark.
        message (str): Single-line error description.
    """

    path: str
    line: int | None
    message: str

    def format_annotation(self) -> str:
        """Format this parse error as a GitHub Actions error annotation.

        Returns:
            str: Single-line ``::error`` annotation string.
        """
        loc = f"{self.path},line={self.line}" if self.line is not None else self.path
        return f"::error file={loc}::{self.message}"


def _scalar_str(node: yaml.Node) -> str | None:
    """Return the string value when ``node`` is a YAML string scalar, else None."""
    if isinstance(node, yaml.ScalarNode) and node.tag == STR_TAG:
        return str(node.value)
    return None


def _describe_node(node: yaml.Node) -> str:
    """Return a compact display string for an unexpected YAML node."""
    if isinstance(node, yaml.ScalarNode):
        return str(node.value) if node.value else "null"
    return "<mapping>" if isinstance(node, yaml.MappingNode) else "<sequence>"


def _check_scope_entry(
    path: str, key_node: yaml.Node, val_node: yaml.Node
) -> Finding | None:
    """Return a finding when one top-level permission scope is not read/none."""
    scope = _scalar_str(key_node) or _describe_node(key_node)
    level = _scalar_str(val_node)
    if level in ALLOWED_LEVELS:
        return None
    if level == "write":
        detail = "is 'write'; move write scopes to job level"
    else:
        raw = _describe_node(val_node)
        detail = f"has disallowed level '{raw}'; expected 'read' or 'none'"
    return Finding(
        path=path,
        line=int(key_node.start_mark.line) + 1,
        message=f"top-level permissions scope '{scope}' {detail} (CI-025)",
    )


def _check_permissions_value(
    path: str, key_node: yaml.Node, val_node: yaml.Node
) -> list[Finding]:
    """Validate the YAML node assigned to top-level ``permissions``."""
    if isinstance(val_node, yaml.MappingNode):
        return [
            item
            for k, v in val_node.value
            if (item := _check_scope_entry(path, k, v)) is not None
        ]
    scalar = _scalar_str(val_node)
    if scalar == "read-all":
        return []
    if scalar == "write-all":
        msg = "top-level permissions 'write-all' grants write access (CI-025)"
    else:
        raw = _describe_node(val_node)
        msg = (
            f"top-level permissions value '{raw}' is not allowed; "
            "expected '{}', 'read-all', or a read-only mapping (CI-025)"
        )
    return [Finding(path=path, line=int(key_node.start_mark.line) + 1, message=msg)]


def check_workflow_text(text: str, path: str) -> list[Finding]:
    """Inspect workflow YAML text for top-level ``permissions`` violations.

    Propagates ``yaml.YAMLError`` when ``text`` cannot be parsed as a single
    YAML document.

    Args:
        text (str): Raw YAML content of a GitHub Actions workflow file.
        path (str): File path string attached to returned findings.

    Returns:
        list[Finding]: Ordered findings detected at the top level.
    """
    node = yaml.compose(text, Loader=yaml.SafeLoader)
    pairs = node.value if isinstance(node, yaml.MappingNode) else []
    perm_pairs = [(k, v) for k, v in pairs if _scalar_str(k) == "permissions"]
    if not perm_pairs:
        return [Finding(path=path, line=1, message=MISSING_MSG)]
    return [
        finding
        for key_node, val_node in perm_pairs
        for finding in _check_permissions_value(path, key_node, val_node)
    ]


def _parse_error_from_exc(path: str, exc: Exception) -> ParseError:
    """Convert a YAML or decoding exception into a single-line ParseError."""
    mark = exc.problem_mark if isinstance(exc, yaml.MarkedYAMLError) else None
    line = int(mark.line) + 1 if mark is not None else None
    detail = " ".join(str(exc).split())
    return ParseError(path=path, line=line, message=f"failed to parse YAML: {detail}")


def check_workflow_file(path: Path) -> tuple[list[Finding], ParseError | None]:
    """Read and check a single workflow YAML file.

    Args:
        path (Path): Path to the workflow file to inspect.

    Returns:
        tuple[list[Finding], ParseError | None]: Findings and optional parse error.
    """
    display = path.as_posix()
    try:
        return check_workflow_text(path.read_text(encoding="utf-8"), display), None
    except (yaml.YAMLError, UnicodeDecodeError) as exc:
        return [], _parse_error_from_exc(display, exc)


def discover_workflow_files(workflows_dir: Path) -> list[Path]:
    """Return direct ``*.yml`` and ``*.yaml`` files in ``workflows_dir``.

    Args:
        workflows_dir (Path): Directory to scan (non-recursively).

    Returns:
        list[Path]: Sorted list of workflow file paths.
    """
    candidates = [*workflows_dir.glob("*.yml"), *workflows_dir.glob("*.yaml")]
    return sorted((p for p in candidates if p.is_file()), key=lambda p: p.name)


def check_directory(
    workflows_dir: Path,
) -> tuple[int, list[Finding], list[ParseError]]:
    """Scan all direct workflow YAML files in ``workflows_dir``.

    Args:
        workflows_dir (Path): Directory containing GitHub Actions workflows.

    Returns:
        tuple[int, list[Finding], list[ParseError]]: Counts, findings, parse errors.
    """
    files = discover_workflow_files(workflows_dir)
    findings: list[Finding] = []
    parse_errors: list[ParseError] = []
    for path in files:
        file_findings, parse_err = check_workflow_file(path)
        findings.extend(file_findings)
        if parse_err is not None:
            parse_errors.append(parse_err)
    return len(files), findings, parse_errors


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser.

    Returns:
        argparse.ArgumentParser: Parser accepting an optional workflows directory.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "workflows_dir",
        nargs="?",
        default=DEFAULT_WORKFLOWS_DIR,
        help=(
            "Directory containing workflow YAML files "
            f"(default: {DEFAULT_WORKFLOWS_DIR})"
        ),
    )
    return parser


def _emit_report(
    workflows_dir: Path,
    checked: int,
    findings: list[Finding],
    parse_errors: list[ParseError],
) -> int:
    """Print GitHub Actions annotations, emit the summary line, and return exit code."""
    items: list[ParseError | Finding] = [*parse_errors, *findings]
    for item in items:
        print(item.format_annotation())
    dir_label = workflows_dir.as_posix()
    if parse_errors:
        print(
            "workflow permissions check aborted "
            f"({len(parse_errors)} YAML parse error(s) in {dir_label})"
        )
        return 2
    if findings:
        print(
            "workflow permissions check failed "
            f"({len(findings)} finding(s) in {checked} workflows)"
        )
        return 1
    print(f"workflow permissions ok ({checked} workflows checked in {dir_label})")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Run the workflow top-level permissions checker CLI.

    Args:
        argv (list[str] | None): CLI arguments excluding the program name.

    Returns:
        int: 0 when compliant, 1 on findings, 2 on usage, directory, or YAML errors.
    """
    workflows_dir = Path(build_parser().parse_args(argv).workflows_dir)
    if not workflows_dir.is_dir():
        print(
            f"error: workflows directory not found: {workflows_dir.as_posix()}",
            file=sys.stderr,
        )
        return 2
    checked, findings, parse_errors = check_directory(workflows_dir)
    if not checked:
        print(f"error: no workflow file in {workflows_dir.as_posix()} (CI-035)", file=sys.stderr)
        return 2
    return _emit_report(workflows_dir, checked, findings, parse_errors)


if __name__ == "__main__":
    raise SystemExit(main())
