"""Test helper: a reusable workflow and a caller of it.

The called workflow has one job that can run and one for each reason why a job
cannot. The caller also names another repository and a job with ``needs``.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from local_repos import repository

CALLED = """
on:
  workflow_call:
    inputs:
      word: {type: string, default: none}
env: {MODE: x}
jobs:
  say:
    runs-on: ubuntu-24.04
    steps:
      - {uses: actions/checkout@v7}
      - {run: 'test "${{ inputs.word }}" = hello'}
  quiet: {if: inputs.word == 'none', runs-on: ubuntu-24.04, steps: []}
  scan: {runs-on: ubuntu-24.04, steps: [{uses: org/scan-action@v1}]}
  swift: {runs-on: ubuntu-24.04, container: {image: 'swift:6@sha256:0'}, steps: []}
  text: {runs-on: ubuntu-24.04, container: 'debian:13', steps: []}
  put: {runs-on: ubuntu-24.04, permissions: {contents: write}, steps: []}
  mac: {runs-on: macos-15, steps: []}
  many: {runs-on: ubuntu-24.04, strategy: {}, steps: []}
  last: {runs-on: ubuntu-24.04, needs: say, steps: []}
"""


def caller_file(sha: str, word: str = "hello") -> str:
    """Return a caller of the tool repository, of itself, and of another repository."""
    return f"""
on: push
jobs:
  ops:
    uses: pirlruc/commondevops/.github/workflows/common-x.yml@{sha}
    with: {{word: {word}}}
  other: {{uses: org/repo/.github/workflows/y.yml@v1}}
  after: {{needs: ops, uses: ./.github/workflows/z.yml}}
"""


def create(tmp_path: Path) -> tuple[Path, Path, str]:
    """Create a caller and the tool repository that it pins."""
    tools, root = tmp_path / "tools", tmp_path / "caller"
    sha = repository(tools, {".github/workflows/common-x.yml": CALLED})
    repository(root, {".github/workflows/ci.yml": caller_file(sha)})
    subprocess.run(["git", "remote", "add", "origin", "git@github.com:o/caller.git"], cwd=root, check=True)
    return root, tools, sha
