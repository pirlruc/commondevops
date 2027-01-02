# Vendored from pirlruc/github-scaffold@1.25.4 (dc4d338a0062671ee3e21fb945ca6c7edddd2408).
"""CLI for issues-sync."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import yaml

from issues_sync.ids import DuplicateIdError
from issues_sync.index import DuplicateOpenIdError
from issues_sync.manifest import ManifestError, load_manifest
from issues_sync.orphans import report_orphans
from issues_sync.process import infer_repo
from issues_sync.sync import sync_repo


def _report_orphans_if_possible(repo_arg: str | None, data: dict[str, Any]) -> None:
    """List manifest orphans when a repo can be resolved. Never fails the validate."""
    try:
        # infer_repo runs git, which a lint container may not have.
        repo = repo_arg or infer_repo()
        if not repo:
            print("warn: orphan report skipped (no repo)", file=sys.stderr)
            return
        report_orphans(repo, data)
    except (ManifestError, RuntimeError, OSError) as exc:
        print(f"warn: orphan report skipped: {exc}", file=sys.stderr)


def _fail_on_orphans(repo_arg: str | None, data: dict[str, Any]) -> int:
    """Return 1 when an open issue is not in the manifest or the list cannot be read (D1b).

    Args:
        repo_arg (str | None): The ``--repo`` value, or None to read the origin remote.
        data (dict[str, Any]): The loaded manifest.

    Returns:
        int: 0 when every open issue is in the manifest, else 1.
    """
    try:
        repo = repo_arg or infer_repo()
        if not repo:
            print("error: --fail-on-orphans needs --repo or a github.com origin", file=sys.stderr)
            return 1
        count = report_orphans(repo, data)
    except (ManifestError, RuntimeError, OSError) as exc:
        print(f"error: orphan check could not list the open issues: {exc}", file=sys.stderr)
        return 1
    if count:
        print(
            f"error: {count} open issue(s) are not in the manifest; add each to it",
            file=sys.stderr,
        )
        return 1
    print(f"orphans: none in {repo}")
    return 0


def _validate(args: argparse.Namespace) -> int:
    """Load the manifest, then report or fail on orphans as the flags ask.

    Args:
        args (argparse.Namespace): The parsed command line.

    Returns:
        int: The exit status of the validate run.
    """
    data = load_manifest(
        args.yaml,
        deviations_path=args.deviations,
        guardrails_root=args.guardrails_root,
    )
    print(f"manifest ok: {args.yaml}")
    if args.fail_on_orphans:
        return _fail_on_orphans(args.repo, data)
    _report_orphans_if_possible(args.repo, data)
    return 0


def _parser() -> argparse.ArgumentParser:
    """Build the command line parser.

    Returns:
        argparse.ArgumentParser: The parser of issues-sync.py.
    """
    parser = argparse.ArgumentParser(
        description="Sync an authored docs/issues.yml to GitHub epics and tasks"
    )
    parser.add_argument("--repo", help="e.g. OWNER/REPO; defaults to the origin remote")
    parser.add_argument(
        "--yaml",
        type=Path,
        default=Path("docs/issues.yml"),
        help="path to the authored manifest (default: docs/issues.yml)",
    )
    parser.add_argument(
        "--deviations",
        type=Path,
        help="path to guardrail-deviations.yml (default: alongside --yaml)",
    )
    parser.add_argument(
        "--guardrails-root",
        type=Path,
        help=(
            "Guardrails pack root used to check deviation ids "
            "(default: docs/guardrails beside --yaml; the pack repository passes .)"
        ),
    )
    parser.add_argument(
        "--update",
        action="store_true",
        help="refresh title, body, labels, and milestone of issues that already exist",
    )
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help=(
            "parse the manifest and check ids (including deviations); "
            "list orphan open issues when GitHub is reachable (a missing token does not fail)"
        ),
    )
    parser.add_argument(
        "--fail-on-orphans",
        action="store_true",
        help=(
            "with --validate-only: fail when an open issue is not in the manifest, "
            "or when the open issues cannot be listed"
        ),
    )
    return parser


def _parse(parser: argparse.ArgumentParser) -> argparse.Namespace:
    """Parse the command line and refuse a combination that cannot run.

    Args:
        parser (argparse.ArgumentParser): The parser from ``_parser``.

    Returns:
        argparse.Namespace: The parsed arguments.
    """
    args = parser.parse_args()
    if not args.yaml.is_file():
        parser.error(f"manifest not found: {args.yaml}")
    if args.fail_on_orphans and not args.validate_only:
        parser.error("--fail-on-orphans needs --validate-only")
    return args


def main() -> None:
    """CLI entrypoint."""
    parser = _parser()
    args = _parse(parser)

    try:
        if args.validate_only:
            code = _validate(args)
            if code:
                sys.exit(code)
            return
        repo = args.repo or infer_repo()
        if not repo:
            parser.error("--repo not given and origin remote is not a github.com owner/name URL")
        stats = sync_repo(
            repo,
            args.yaml,
            dry_run=args.dry_run,
            update=args.update,
            deviations_path=args.deviations,
            guardrails_root=args.guardrails_root,
        )
    except (DuplicateIdError, DuplicateOpenIdError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)
    except (ManifestError, RuntimeError, yaml.YAMLError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)
    print(f"done: {stats}")
    if stats.get("refused"):
        sys.exit(1)
