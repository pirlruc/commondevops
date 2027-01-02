"""Which changes are compared, and where a missing licence comes from (CMN-DEPLICENSE-001)."""

from __future__ import annotations

import pytest
from dependency_changes import SOURCE, change, check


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
    # --jq prints one change per line, so the pages need no joining.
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
