"""The security orchestrator hands its image inputs to every part (CI-019).

A repository without access to the private CI images passes a public one. A part
that did not get the input would stop with "manifest unknown", so the test asks
the called workflow which inputs it has instead of listing the parts here.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

WORKFLOWS = Path(__file__).resolve().parent.parent / ".github" / "workflows"
IMAGE_INPUTS = ("container_image", "mount_runner_git", "install_runner_packages")


def _load(name: str) -> dict[Any, Any]:
    """Return one workflow. PyYAML reads the ``on`` key as true."""
    data: dict[Any, Any] = yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))
    return data


def _inputs(name: str) -> dict[str, Any]:
    """Return the inputs of a reusable workflow."""
    found: dict[str, Any] = _load(name)[True]["workflow_call"].get("inputs") or {}
    return found


def test_the_image_inputs_reach_every_part() -> None:
    """Each local part that accepts an image input gets the one of the caller."""
    reached: set[tuple[str, str]] = set()
    for job, spec in _load("devops-security-orchestrator.yml")["jobs"].items():
        uses = spec.get("uses", "")
        if not uses.startswith("./"):
            continue
        for name in set(IMAGE_INPUTS) & set(_inputs(uses.rsplit("/", 1)[-1])):
            assert f"inputs.{name}" in str(spec["with"].get(name)), f"{job}: {name}"
            reached.add((job, name))
    assert {(job, name) for job in ("secrets-sast", "supply-chain") for name in IMAGE_INPUTS} <= reached


def test_an_empty_image_keeps_the_pinned_default() -> None:
    """The fallback is a digest."""
    assert _inputs("devops-security-orchestrator.yml")["container_image"]["default"] == ""
    jobs = _load("devops-security-orchestrator.yml")["jobs"]
    for job in ("secrets-sast", "supply-chain"):
        assert "@sha256:" in jobs[job]["with"]["container_image"]


def test_the_scan_options_of_an_entry_reach_the_rescan() -> None:
    """An option that is not forwarded is lost without a message."""
    jobs = _load("devops-security-orchestrator.yml")["jobs"]
    for job in ("rescan", "posture"):
        for name in ("dockle_ignore", "dockle_accept_files", "vendor_vex"):
            assert f"matrix.scan.{name}" in jobs[job]["with"][name], f"{job}: {name}"


def test_only_advisory_scans_use_the_vendor_statements() -> None:
    """The blocking scan reports every finding."""
    given = _load("devops-security.yml")["jobs"]["security"]["with"]
    assert not any("vendor_vex" in scan for scan in yaml.safe_load(given["rescans"]))
    assert all(scan["vendor_vex"] is True for scan in yaml.safe_load(given["posture_rescans"]))
