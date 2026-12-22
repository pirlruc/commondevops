"""The harness gives a caller the permissions that the reusable jobs declare (CMN-HARNESS-003).

A caller must grant the strongest level that any job of the reusable asks for.
When two jobs name the same scope, a later read must not replace an earlier
write, or the generated caller fails at startup.
"""

from __future__ import annotations

from pathlib import Path

import caller_harness as ch
import yaml


def test_the_strongest_level_of_each_scope_is_kept(tmp_path: Path) -> None:
    """A later read job does not take back an earlier write (CMN-HARNESS-003)."""
    root = tmp_path / "rel"
    path = root / ".github/workflows/release.yml"
    path.parent.mkdir(parents=True)
    jobs = {
        "publish": {"permissions": {"contents": "write", "id-token": "write"}},
        "verify": {"permissions": {"contents": "read", "packages": "read"}},
        "quiet": {"permissions": {"packages": "none", "actions": "none"}},
    }
    path.write_text(yaml.safe_dump({True: {"workflow_call": {}}, "jobs": jobs}))
    _, permissions = ch.Source("o/rel", root).interface("release")
    assert permissions == {"contents": "write", "id-token": "write", "packages": "read", "actions": "none"}
