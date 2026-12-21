"""Run the trigger check of common-release-digests for each event."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
import yaml

WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/common-release-digests.yml"


@pytest.mark.parametrize(
    ("event", "action", "tag", "accepted"),
    [
        ("release", "published", "v1.0.0", True),
        ("push", "", "v1.0.0", True),
        ("push", "", "", False),
        ("release", "edited", "v1.0.0", False),
        ("workflow_dispatch", "", "v1.0.0", False),
    ],
)
def test_digest_triggers(tmp_path: Path, event: str, action: str, tag: str, accepted: bool) -> None:
    """A published release and a tag push reach the image check. Others stop."""
    parsed = yaml.safe_load(WORKFLOW.read_text())
    script = parsed["jobs"]["digests"]["steps"][0]["run"]
    values = {"DEPRECATED_SCRIPTS_REF": "", "IMAGES": "", "OWNER": "o"}
    result = subprocess.run(
        ["bash", "-c", script],
        cwd=tmp_path,
        env={"PATH": os.environ["PATH"], "EVENT": event, "ACTION": action, "TAG": tag, **values},
        capture_output=True,
        text=True,
        check=False,
    )
    assert ("pass at least one image ref" in result.stdout) is accepted
