#!/usr/bin/env python3
"""Sync an authored docs/issues.yml to GitHub epics/tasks with native sub-issue links.

Vendored from github-scaffold 1.18.0 so Actions does not clone that private repo.

Issue content lives in the consuming repo's manifest, never in this script. Guardrail
deviations come from docs/guardrail-deviations.yml and are rendered into the Epic that
authorizes them.

Schema: docs/issues-schema.md
"""

from __future__ import annotations

import sys
from pathlib import Path


def _run() -> None:
    """Insert scripts/ on sys.path and dispatch to the package CLI."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from issues_sync.cli import main

    main()


if __name__ == "__main__":
    _run()
