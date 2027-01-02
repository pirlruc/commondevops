"""An or-later licence is not the denied only licence (CMN-DEPLICENSE-001, SC-LIC-001)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

import dependency_licenses as dl
import pytest
import yaml
from release_steps import WORKFLOWS

SOURCE = "https://github.com/o/dep"


def change(license_text: str | None, **values: Any) -> dict[str, Any]:
    """Return one added runtime change of the dependency graph."""
    base = {
        "change_type": "added", "manifest": "uv.lock", "name": "dep", "version": "1.0",
        "license": license_text, "source_repository_url": None, "scope": "runtime",
    }
    return {**base, **values}


class Gh:
    """Stand-in for ``gh``: one comparison, and the licence of each repository."""

    def __init__(self, changes: list[dict[str, Any]], repository_license: str = "", code: int = 0) -> None:
        self.changes, self.repository_license, self.code = changes, repository_license, code
        self.calls: list[list[str]] = []

    def __call__(self, command: list[str], **_: Any) -> subprocess.CompletedProcess[str]:
        self.calls.append(command)
        if command[-1] == ".license.spdx_id":
            out = self.repository_license
            return subprocess.CompletedProcess(command, 0 if out else 1, stdout=out + "\n", stderr="")
        out = "".join(json.dumps(item) + "\n" for item in self.changes)
        return subprocess.CompletedProcess(command, self.code, stdout=out, stderr="gh: Not Found")


def check(
    monkeypatch: pytest.MonkeyPatch, deny: str, changes: list[dict[str, Any]], allow: str = "", **gh: Any
) -> tuple[int, Gh]:
    """Run the script for one comparison."""
    stub = Gh(changes, **gh)
    monkeypatch.setattr(dl.subprocess, "run", stub)
    monkeypatch.setenv("DENY_LICENSES", deny)
    monkeypatch.setenv("ALLOW_LICENSES", allow)
    return dl.main(["--repository", "o/r", "--base", "a" * 40, "--head", "b" * 40]), stub


@pytest.mark.parametrize(
    ("deny", "license_text", "code"),
    [
        ("GPL-2.0-only", "GPL-2.0-only", 1),
        ("GPL-2.0-only", "GPL-2.0-or-later", 0),
        ("GPL-3.0-only", "GPL-2.0-or-later", 0),
        ("GPL-2.0-or-later", "GPL-2.0-or-later", 1),
        ("GPL-2.0-or-later", "GPL-2.0-only", 0),
        ("GPL-2.0-only, GPL-2.0-or-later", "GPL-2.0-or-later", 1),
        ("GPL-3.0-only", "MIT OR GPL-3.0-only", 0),
        ("GPL-2.0-only", "GPL-2.0-only AND MIT", 1),
        ("GPL-2.0-only", "GPL-2.0-or-later AND MIT", 0),
        ("gpl-2.0-only", "GPL-2.0-ONLY", 1),
        # The old spellings, which the licence API of GitHub still answers with.
        ("GPL-2.0-only", "GPL-2.0", 1),
        ("GPL-2.0-only", "GPL-2.0+", 0),
        ("GPL-2.0+", "GPL-2.0-or-later", 1),
        ("GPL-2.0", "GPL-2.0-only", 1),
        ("LGPL-2.1-only", "LGPL-2.1", 1),
        ("GPL-2.0-only", "LGPL-2.0-only", 0),
        ("AGPL-3.0-only", "LicenseRef-clearlydefined-OTHER", 0),
    ],
)
def test_each_form_is_denied_by_its_own_name(
    monkeypatch: pytest.MonkeyPatch, deny: str, license_text: str, code: int
) -> None:
    """A deny of one form does not reach the other."""
    assert check(monkeypatch, deny, [change(license_text)])[0] == code


def test_a_finding_names_the_package(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """The log says what to change."""
    check(monkeypatch, "GPL-2.0-only", [change("GPL-2.0-only", name="left")])
    assert "uv.lock: left@1.0: GPL-2.0-only (denied: gpl-2.0-only)" in capsys.readouterr().err


@pytest.mark.parametrize("license_text", [None, "NOASSERTION"])
def test_a_package_without_a_licence_is_named_and_passes(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], license_text: str | None
) -> None:
    """The action reports these too, and does not fail on them."""
    assert check(monkeypatch, "GPL-2.0-only", [change(license_text, name="bare")])[0] == 0
    assert "no license found for uv.lock: bare@1.0" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("answer", "code"), [("GPL-2.0", 1), ("MIT", 0), ("NOASSERTION", 0), ("", 0)]
)
def test_a_missing_licence_is_read_from_the_source_repository(
    monkeypatch: pytest.MonkeyPatch, answer: str, code: int
) -> None:
    """The dependency graph often has none, and the action then asks GitHub too."""
    changes = [change(None, source_repository_url=SOURCE)]
    result, gh = check(monkeypatch, "GPL-2.0-only", changes, repository_license=answer)
    assert result == code
    assert gh.calls[-1][2] == "repos/o/dep/license"


@pytest.mark.parametrize("url", ["https://example.org/o/dep", "https://github.com/o"])
def test_only_a_github_repository_is_asked(monkeypatch: pytest.MonkeyPatch, url: str) -> None:
    """Another host has no licence API."""
    result, gh = check(monkeypatch, "GPL-2.0-only", [change(None, source_repository_url=url)])
    assert (result, len(gh.calls)) == (0, 1)


def test_a_truncated_licence_is_read_again(monkeypatch: pytest.MonkeyPatch) -> None:
    """The dependency graph cuts a licence after 255 characters."""
    text = ("MIT AND " * 40)[:255]
    changes = [change(text, source_repository_url=SOURCE)]
    assert check(monkeypatch, "GPL-2.0-only", changes, repository_license="GPL-2.0")[0] == 1


def test_text_that_is_no_expression_fails(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Nothing can be compared with it, and the action fails on it too."""
    assert check(monkeypatch, "GPL-2.0-only", [change("see the file LICENSE")])[0] == 1
    assert "not an SPDX expression" in capsys.readouterr().err


@pytest.mark.parametrize("values", [{"change_type": "removed"}, {"scope": "development"}])
def test_only_added_runtime_dependencies_count(monkeypatch: pytest.MonkeyPatch, values: dict[str, str]) -> None:
    """The action checks the same changes."""
    assert check(monkeypatch, "GPL-2.0-only", [change("GPL-2.0-only", **values)])[0] == 0


def test_a_change_without_a_scope_is_runtime(monkeypatch: pytest.MonkeyPatch) -> None:
    """As in the action."""
    item = change("GPL-2.0-only")
    del item["scope"]
    assert check(monkeypatch, "GPL-2.0-only", [item])[0] == 1


def test_the_comparison_is_of_the_pull_request(monkeypatch: pytest.MonkeyPatch) -> None:
    """All pages of base...head."""
    _, gh = check(monkeypatch, "GPL-2.0-only", [])
    assert gh.calls == [[
        "gh", "api", "--paginate", f"repos/o/r/dependency-graph/compare/{'a' * 40}...{'b' * 40}", "--jq", ".[]",
    ]]


def test_a_comparison_that_fails_is_not_a_pass(monkeypatch: pytest.MonkeyPatch) -> None:
    """CI-035."""
    assert check(monkeypatch, "GPL-2.0-only", [], code=1)[0] == 2


@pytest.mark.parametrize(
    ("deny", "allow"),
    [(",", ""), ("GPL-2.0-only OR MIT", ""), ("(MIT)", ""), ("GPL-2.0-only", "MIT")],
)
def test_a_list_that_cannot_be_checked_fails(monkeypatch: pytest.MonkeyPatch, deny: str, allow: str) -> None:
    """An empty list, an expression, or both lists, which the action refused too."""
    result, gh = check(monkeypatch, deny, [], allow=allow)
    assert (result, gh.calls) == (2, [])


def review() -> dict[str, Any]:
    """Return the parsed workflow."""
    return dict(yaml.safe_load((WORKFLOWS / "common-dependency-review.yml").read_text(encoding="utf-8")))


def test_the_action_does_not_get_the_deny_list() -> None:
    """The action reads GPL-2.0-or-later as a match of GPL-2.0-only."""
    steps = review()["jobs"]["review"]["steps"]
    action = next(step for step in steps if "dependency-review-action" in step.get("uses", ""))
    assert "deny-licenses" not in action["with"]
    compare = next(step for step in steps if step.get("name") == "Denied licenses")
    assert compare["env"]["DENY_LICENSES"] == "${{ inputs.deny_licenses }}"
    assert compare["if"] == "${{ !cancelled() && inputs.deny_licenses != '' }}"


def test_no_input_exempts_a_package() -> None:
    """A caller cannot leave a package out without a recorded reason."""
    workflow = review()
    assert set(workflow[True]["workflow_call"]["inputs"]) == {
        "fail_on_severity", "deny_licenses", "allow_licenses", "runs_on",
    }
    text = (WORKFLOWS / "common-dependency-review.yml").read_text(encoding="utf-8")
    assert "allow-dependencies-licenses" not in text
    assert "config-file" not in text


def test_the_script_runs_as_it_is_checked_out() -> None:
    """The sparse checkout lists the script and the matcher that it imports."""
    steps = review()["jobs"]["review"]["steps"]
    checkout = next(step for step in steps if step.get("with", {}).get("path") == "_commondevops")
    assert checkout["with"]["sparse-checkout"].split() == [
        "scripts/dependency_licenses.py", "scripts/license_gate.py",
    ]
    assert Path(dl.__file__).name == "dependency_licenses.py"
