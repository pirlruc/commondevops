"""List inputs are read whole, not up to the first line break (CMN-LISTALL-001).

``read -ra`` stops at the first newline, so a list input with one item per line
lost every item after the first. Each step now joins the lines before it splits.
"""

from __future__ import annotations

from pathlib import Path

from release_steps import shell, step, stub


def test_every_image_line_is_validated(tmp_path: Path) -> None:
    """An invalid ref on the second line stops the job before any registry call."""
    script = step("common-release-digests.yml", "digests", "Append digest table")
    env = {"EVENT": "push", "ACTION": "", "TAG": "v1.0.0", "OWNER": "o", "DEPRECATED_SCRIPTS_REF": ""}
    result = shell(script, tmp_path, **env, IMAGES="ghcr.io/o/a:v1.0.0\nnot-an-image")
    assert result.returncode == 1
    assert "not-an-image is not a ghcr.io/o image tag" in result.stdout


def test_yamllint_gets_every_path(tmp_path: Path) -> None:
    """Each line of yamllint_paths reaches yamllint."""
    stub(tmp_path, "yamllint", 'printf "%s\\n" "$@" > args.txt')
    script = step("common-infra-lint.yml", "lint", "yamllint")
    result = shell(script, tmp_path, YAMLLINT_PATHS="a.yml b.yml\nc.yml\n\nd.yml")
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "args.txt").read_text().split() == ["a.yml", "b.yml", "c.yml", "d.yml"]
