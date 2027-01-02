# Vendored from pirlruc/github-scaffold@1.25.4 (dc4d338a0062671ee3e21fb945ca6c7edddd2408).
"""GraphQL issue fetch and sub-issue linking."""

from __future__ import annotations

from typing import Any

from issues_sync.index import indexed_parent
from issues_sync.process import gh_json, repo_parts, run


def _require_graphql_issue(data: Any, repo: str, number: int) -> dict[str, Any]:
    """Return the issue object from a GraphQL payload, or fail closed."""
    if not isinstance(data, dict):
        raise RuntimeError(f"empty GraphQL response for {repo}#{number}")
    errors = data.get("errors")
    if errors:
        raise RuntimeError(f"GraphQL errors for {repo}#{number}: {errors}")
    repo_data = (data.get("data") or {}).get("repository")
    if not repo_data:
        raise RuntimeError(f"repository missing in GraphQL response for {repo}#{number}")
    issue: dict[str, Any] | None = repo_data.get("issue")
    if not issue:
        raise RuntimeError(f"issue {repo}#{number} not found")
    return issue


def graphql_issue(repo: str, number: int, fields: str) -> dict[str, Any]:
    """Fetch GraphQL issue fields; fail closed on a null payload."""
    owner, name = repo_parts(repo)
    # The repository and the number are variables, never text of the query (GS-BUG-04).
    query = (
        "query($owner: String!, $name: String!, $number: Int!) "
        f"{{ repository(owner: $owner, name: $name) {{ issue(number: $number) {{ {fields} }} }} }}"
    )
    data = gh_json(
        [
            "api",
            "graphql",
            "-f",
            f"query={query}",
            "-f",
            f"owner={owner}",
            "-f",
            f"name={name}",
            "-F",
            f"number={number}",
        ]
    )
    return _require_graphql_issue(data, repo, number)


def _child_state(repo: str, child: int) -> tuple[str, int | None]:
    """Return the node id of ``child`` and the number of its parent, or None."""
    child_issue = graphql_issue(repo, child, "id parent { number }")
    number = (child_issue.get("parent") or {}).get("number")
    return str(child_issue["id"]), int(number) if number is not None else None


def current_parent(repo: str, child: int) -> int | None:
    """Return the number of the parent issue of ``child``, or None. Read-only."""
    listed = indexed_parent(repo, child)
    return _child_state(repo, child)[1] if listed is None else listed


def add_sub_issue(repo: str, parent: int, child: int) -> bool:
    """Link child as a sub-issue of parent. Return True when a new link is made."""
    if indexed_parent(repo, child) == parent:
        return False
    child_id, current = _child_state(repo, child)
    if current == parent:
        return False
    if current is not None:
        raise RuntimeError(
            f"task #{child} already has parent #{current}; not re-parenting to #{parent}"
        )
    parent_issue = graphql_issue(repo, parent, "id")
    mutation = (
        "mutation($parentId: ID!, $childId: ID!) {"
        " addSubIssue(input: {issueId: $parentId, subIssueId: $childId}) { clientMutationId }"
        "}"
    )
    run(
        [
            "gh",
            "api",
            "graphql",
            "-f",
            f"query={mutation}",
            "-f",
            f"parentId={parent_issue['id']}",
            "-f",
            f"childId={child_id}",
        ],
        retry=False,
    )
    return True
