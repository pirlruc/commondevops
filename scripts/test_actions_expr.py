"""Tests for the workflow expression subset.

The local runner decides with these expressions which steps run and which values
they get. A wrong result would make a local run differ from CI without a sign,
so each operator has a case, and everything outside the subset has to raise.
"""

from __future__ import annotations

import actions_expr as ae
import actions_render as ar
import pytest

CONTEXTS = {
    "inputs": {"on": True, "off": False, "name": "a b", "empty": "", "days": 14},
    "github": {"event": {"pull_request": {"user": {"login": "me"}}}, "sha": "abc"},
    "steps": {"thr": {"outputs": {"level": "error"}}},
}


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("inputs.on && 'x,y' || 'z'", "x,y"),
        ("inputs.off && 'x' || 'z'", "z"),
        ("inputs.empty != ''", False),
        ("inputs.missing == ''", True),
        ("!inputs.off", True),
        ("inputs.on == true", True),
        ("inputs.name == 'A B'", True),
        ("github.event.pull_request.user.login != 'dependabot[bot]'", True),
        ("github.event.issue.number", None),
        ("always() && (inputs.on || inputs.off)", True),
        ("format('-{0}-{1}', inputs.name, 'it''s')", "-a b-it's"),
        ("fromJSON('[1, 2]')", [1, 2]),
        ("inputs.days == 14", True),
        ("1.5", 1.5),
        ("null", None),
    ],
)
def test_evaluate(source: str, expected: object) -> None:
    """The result matches Actions."""
    assert ae.evaluate(source, CONTEXTS) == expected


@pytest.mark.parametrize(
    "source",
    ["hashFiles('x')", "secrets.token", "a[0]", "inputs.on inputs.off", "(inputs.on", "", "&& true", "format('a' 'b')"],
)
def test_the_rest_is_an_error(source: str) -> None:
    """An unknown part is never treated as empty."""
    with pytest.raises(ae.ExpressionError):
        ae.evaluate(source, CONTEXTS)


def test_render_keeps_the_type_of_a_lone_expression() -> None:
    """Text around it turns the value into text."""
    assert ar.render("${{ inputs.on }}", CONTEXTS) is True
    assert ar.render("${{ inputs.on }}-${{ inputs.empty }}x", CONTEXTS) == "true-x"
    assert ar.render("n${{ steps.thr.outputs.none }}", CONTEXTS) == "n"
    assert ar.render("${{ toJSON(steps.thr) }}!", CONTEXTS).startswith("{")
    assert ar.render(5, CONTEXTS) == 5
    assert ae.text_of([1]) == "[1]"


def test_condition() -> None:
    """The braces are optional in an if, and a missing if is true."""
    assert ar.condition(None, CONTEXTS)
    assert ar.condition("inputs.on", CONTEXTS)
    assert not ar.condition("${{ inputs.off }}", CONTEXTS)
    assert ar.condition(True, CONTEXTS)
