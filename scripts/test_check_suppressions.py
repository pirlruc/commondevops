"""Tests for the suppression diff check."""

from __future__ import annotations

import datetime as dt
import subprocess
from pathlib import Path

import check_suppressions as sup


def j(*parts: str) -> str:
    """Join fragments so this file does not contain a marker."""
    return "".join(parts)


TODAY = dt.date(2026, 12, 3)
VALID = {
    "id": "PY-QUAL-001",
    "epic": "QUAL-001",
    "approved_by": "Engineering Lead",
    "review": "2026-12-10",
}


def test_parse_deviations_and_thresholds() -> None:
    """Entries keep the fields the check reads. Nested YAML is ignored."""
    text = """
deviations:
  - id: PY-QUAL-001
    epic: QUAL-001
    approved_by: "Engineering Lead"
    review: 2026-12-10
    key: statement_coverage
  note: ignored
"""
    entries = sup.parse_deviations(text)
    assert entries[0]["approved_by"] == "Engineering Lead"
    assert entries[0]["key"] == "statement_coverage"
    assert sup.parse_thresholds(
        "statement_coverage: 95\n  nested: 1\nname: core\n"
    ) == {"statement_coverage": 95.0}


def test_lint_window_default_file_and_skipped_git_dir(tmp_path: Path) -> None:
    """The window is 14, then the smallest declared value, ignoring .git."""
    assert sup.lint_window_days(tmp_path) == 14
    (tmp_path / "python.profile.thresholds.yml").write_text(
        "lint_exception_max_days: 21\n", encoding="utf-8"
    )
    git_dir = tmp_path / ".git"
    git_dir.mkdir()
    (git_dir / "profile.thresholds.yml").write_text(
        "lint_exception_max_days: 1\n", encoding="utf-8"
    )
    assert sup.lint_window_days(tmp_path) == 21


def test_diff_paths_and_test_detection() -> None:
    """Added and removed lines keep their path. Deleted diffs are skipped."""
    diff = """--- a/src/a.py
+++ b/src/a.py
-old
+new
+++ /dev/null
"""
    added, removed = sup.added_and_removed(diff)
    assert added == [("src/a.py", "new")]
    assert removed == [("src/a.py", "old")]
    assert sup.changed_paths(diff) == ["src/a.py"]
    assert sup.is_test_path("tests/test_a.py")
    assert sup.is_test_path("pkg/test_mod.py")
    assert sup.is_test_path("pkg/mod_test.py")
    assert sup.is_test_path("WidgetTest.kt")
    assert sup.is_test_path("web/app.spec.ts")
    assert sup.is_test_path("web/app.spec.js")
    assert sup.is_test_path("app/androidTest/Example.kt")
    assert not sup.is_test_path("src/app.py")


def test_markers_by_language() -> None:
    """Each language marker matches, and a prose word in the wrong suffix does not."""
    samples = {
        "a.py": j("x  # ", "noqa"),
        "b.py": j("y  # ", "type: ", "ignore"),
        "c.py": j("z  # ", "pragma: ", "no ", "cover"),
        "d.py": j("@pytest.mark.", "skip"),
        "e.py": j("except ValueError: ", "pass"),
        "f.cpp": j("int x; // ", "NOLINT"),
        "g.cc": j("GTEST_", "SKIP();"),
        "h.hpp": j("TEST(A, ", "DISABLED_", "Flaky) {}"),
        "i.h": j("// ", "cppcheck", "-suppress uninitvar"),
        "j.cpp": j("#", "pragma clang diagnostic ", "ignored", ' "-Wfoo"'),
        "k.rs": j("#", "[allow", "(dead_code)]"),
        "l.rs": j("#", "[ignore]"),
        "m.lean": j("sor", "ry"),
        "n.lean": j("ax", "iom foo : True"),
        "o.kt": j("@", "Suppress", '("UNUSED")'),
        "p.kt": j("// ", "ktlint", "-disable"),
        "q.swift": j("// ", "swiftlint", ":disable force_cast"),
        "r.sh": j("# shellcheck ", "disable=SC2086"),
        "s.js": j("// ", "eslint", "-disable no-console"),
        "t.ts": j("// @", "ts-ignore"),
        "u.ts": j("// @", "ts-expect-error"),
        "v.java": j("@", "Ignore"),
        "w.java": j("@", "Disabled"),
        "x.js": j("it.", "skip()"),
        "y.cpp": j("cat", "ch (const std::exception&) {}"),
        "z.py": j("cat", "ch () {}"),
        "aa.Dockerfile": j("# hadolint ", "ignore=DL3008"),
        "ab.Dockerfile": j("# kics-scan ", "disable=healthcheck"),
        "ac.py": j("# ", "no", "sec"),
        "ad.py": j("# ", "no", "semgrep"),
        "ae.toml": j("# gitleaks: ", "allow"),
        "af.kt": j("@", "SuppressLint", '("SdCardPath")'),
        "ag.java": j("@", "SuppressWarnings", '("unchecked")'),
        "ah.swift": j("// swiftformat: ", "disable wrap"),
        "ai.tf": j("# checkov: ", "skip=CKV_AWS_1"),
        "aj.Dockerfile": j("# trivy: ", "ignore CVE-1"),
        ".trivyignore": "CVE-2026-1",
        ".hadolint.yaml": "  - DL3008",
        ".grype.yaml": "  - vulnerability: CVE-1",
    }
    for path, line in samples.items():
        assert sup.marker_labels(path, line), path
    assert not sup.marker_labels("notes.py", j("ax", "iom is a word"))
    assert sup.marker_labels("tests/test_a.py", j("time.", "sleep(1)")) == ["sleep"]
    assert not sup.marker_labels("src/app.py", j("time.", "sleep(1)"))
    assert sup.marker_labels("detekt-baseline.xml", "  <ID>Foo</ID>") == ["baseline"]
    assert not sup.marker_labels("detekt-baseline.xml", "<?xml version='1.0'?>")


def test_suppression_problems_cover_each_rejection() -> None:
    """A marker fails closed unless the cited deviation is complete and current."""
    added = [("a.py", j("x  # ", "noqa"))]
    assert (
        "no deviation"
        in sup.suppression_problems(added, [VALID], today=TODAY, max_days=14)[0]
    )
    cited = [("a.py", j("x  # ", "noqa  # deviation: PY-QUAL-009"))]
    assert (
        "not in"
        in sup.suppression_problems(cited, [VALID], today=TODAY, max_days=14)[0]
    )
    incomplete = {**VALID, "id": "PY-QUAL-001"}
    incomplete.pop("epic")
    line = [("a.py", j("x  # ", "noqa  # deviation: PY-QUAL-001"))]
    assert (
        "needs epic"
        in sup.suppression_problems(line, [incomplete], today=TODAY, max_days=14)[0]
    )
    bad_date = {**VALID, "review": "soon"}
    assert (
        "review date"
        in sup.suppression_problems(line, [bad_date], today=TODAY, max_days=14)[0]
    )
    past = {**VALID, "review": "2026-01-01"}
    assert "past" in sup.suppression_problems(line, [past], today=TODAY, max_days=14)[0]
    far = {**VALID, "review": "2027-06-01"}
    assert (
        "more than"
        in sup.suppression_problems(line, [far], today=TODAY, max_days=14)[0]
    )
    assert sup.suppression_problems(line, [VALID], today=TODAY, max_days=14) == []
    empty = [
        ("a.py", "try:"),
        ("a.py", j("    except ValueError:")),
        ("a.py", j("        ", "pass")),
    ]
    assert any(
        "empty except" in item
        for item in sup.suppression_problems(empty, [], today=TODAY, max_days=14)
    )


def test_threshold_and_deviation_direction() -> None:
    """Coverage may rise and a cap may fall. The opposite is a lowering."""
    assert sup.weaker_change("statement_coverage", 95, 90)
    assert not sup.weaker_change("statement_coverage", 90, 95)
    assert sup.weaker_change("max_cyclomatic_complexity", 8, 12)
    assert not sup.weaker_change("max_cyclomatic_complexity", 12, 8)
    assert sup.weaker_change("mutation_score_min", 70, 60)
    assert sup.weaker_change("pr_size_soft_limit_lines", 400, 800)
    assert not sup.weaker_change("tool_name", 1, 2)
    problems = sup.threshold_problems(
        "statement_coverage: 95\nextra: 1\n",
        "statement_coverage: 90\nextra: 3\nnew_key: 1\n",
        "python/profile.thresholds.yml",
    )
    assert problems == [
        "python/profile.thresholds.yml: statement_coverage lowered from 95 to 90"
    ]
    old = "deviations:\n  - id: PY-QUAL-001\n"
    new = (
        "deviations:\n  - id: PY-QUAL-001\n  - id: CPP-TEST-003\n    epic: T\n    approved_by: Lead\n"
        "  - id: CPP-LINT-004\n    epic: T\n"
    )
    gaps = sup.deviation_gap_problems(old, new)
    assert gaps == [
        "docs/guardrail-deviations.yml: CPP-LINT-004 needs epic and approved_by"
    ]


def test_assertion_advisory_only_when_net_removed() -> None:
    """Replacing an assertion is quiet. Dropping one is an advisory."""
    added = [("tests/test_a.py", "assert kept")]
    removed = [("tests/test_a.py", "assert gone"), ("tests/test_a.py", "assert also")]
    assert sup.assertion_advisories(added, removed)
    assert sup.assertion_advisories(added, [("tests/test_a.py", "assert gone")]) == []
    assert sup.assertion_advisories([], [("src/app.py", "assert x")]) == []


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)


def _repo(tmp_path: Path) -> Path:
    _git(tmp_path, "init")
    _git(tmp_path, "config", "user.email", "test@example.com")
    _git(tmp_path, "config", "user.name", "Test")
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "guardrail-deviations.yml").write_text("deviations: []\n", encoding="utf-8")
    (tmp_path / "a.py").write_text("x = 1\n", encoding="utf-8")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "init")
    return tmp_path


def test_evaluate_and_main(tmp_path: Path, capsys) -> None:
    """The CLI fails on a new noqa and passes on a clean diff."""
    repo = _repo(tmp_path)
    problems, advisories = sup.evaluate(repo, "HEAD")
    assert problems == []
    assert advisories == []
    assert sup.main(["--base", "HEAD", "--root", str(repo)]) == 0
    (repo / "a.py").write_text(j("x = 1  # ", "noqa") + "\n", encoding="utf-8")
    _git(repo, "add", "a.py")
    _git(repo, "commit", "-m", "silence")
    assert sup.main(["--base", "HEAD~1", "--root", str(repo)]) == 1
    captured = capsys.readouterr()
    assert j("no", "qa") in captured.err
    assert sup.main(["--base", "not-a-ref", "--root", str(repo)]) == 1


def test_evaluate_threshold_deviation_and_advisory(tmp_path: Path) -> None:
    """A lowering, a gap, and a dropped assertion are all reported."""
    repo = _repo(tmp_path)
    (repo / "python.profile.thresholds.yml").write_text(
        "statement_coverage: 95\n", encoding="utf-8"
    )
    (repo / "tests").mkdir()
    (repo / "tests" / "test_a.py").write_text(
        "assert one\nassert two\n", encoding="utf-8"
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "gates")
    (repo / "python.profile.thresholds.yml").write_text(
        "statement_coverage: 90\n", encoding="utf-8"
    )
    (repo / "docs" / "guardrail-deviations.yml").write_text(
        "deviations:\n  - id: CPP-TEST-003\n", encoding="utf-8"
    )
    (repo / "tests" / "test_a.py").write_text("assert one\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "lower")
    problems, advisories = sup.evaluate(repo, "HEAD~1", today=TODAY)
    assert any("lowered" in item for item in problems)
    assert any("CPP-TEST-003" in item for item in problems)
    assert advisories
    assert sup.main(["--base", "HEAD~1", "--root", str(repo)]) == 1


def test_git_show_missing_and_read_missing(tmp_path: Path) -> None:
    """A path that is not in the ref or the tree is an empty file."""
    repo = _repo(tmp_path)
    assert sup.git_show("HEAD", "missing.py", repo) == ""
    assert sup._read(repo, "missing.py") == ""


def test_module_entrypoint(tmp_path: Path) -> None:
    """Running the file as a script reports a clean diff."""
    repo = _repo(tmp_path)
    result = subprocess.run(
        ["python3", str(Path(sup.__file__)), "--base", "HEAD", "--root", str(repo)],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert "passed" in result.stdout


def test_checker_source_is_not_a_suppression() -> None:
    """The marker table is not itself a silenced finding."""
    line = [("scripts/check_suppressions.py", "x  # noqa")]
    assert sup.suppression_problems(line, [], today=TODAY, max_days=14) == []


def test_same_basename_outside_the_script_is_a_finding() -> None:
    """A copy named check_suppressions.py is not exempt."""
    line = [("pkg/check_suppressions.py", "x  # noqa")]
    assert sup.suppression_problems(line, [], today=TODAY, max_days=14)


def test_build_directory_in_the_diff_is_scanned() -> None:
    """_SKIP_PARTS does not hide a tracked file under build/."""
    line = [("build/gen.py", "x  # noqa")]
    assert sup.suppression_problems(line, [], today=TODAY, max_days=14)


def test_deleted_file_keeps_its_own_path() -> None:
    """Removals from a deleted file are not attributed to the next file."""
    diff = (
        "diff --git a/tests/test_old.py b/tests/test_old.py\n"
        "--- a/tests/test_old.py\n"
        "+++ /dev/null\n"
        "@@ -1 +0,0 @@\n"
        "-assert kept\n"
        "diff --git a/src/a.py b/src/b.py\n"
        "--- a/src/a.py\n"
        "+++ b/src/b.py\n"
        "@@ -1 +1 @@\n"
        "-old\n"
        "+new"
    )
    added, removed = sup.added_and_removed(diff)
    assert ("tests/test_old.py", "assert kept") in removed
    assert ("src/a.py", "old") in removed
    assert ("src/b.py", "new") in added
    assert ("tests/test_old.py", "old") not in removed
    notes = sup.deleted_test_advisories(diff, removed)
    assert notes == ["advisory: deleted test file tests/test_old.py had 1 assertions"]


def test_no_deviations_file(tmp_path: Path) -> None:
    """A marker still fails when the repo has no deviations file."""
    repo = _repo(tmp_path)
    (repo / "docs" / "guardrail-deviations.yml").unlink()
    (repo / "a.py").write_text(j("x = 1  # ", "noqa") + "\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "silence")
    problems, _advisories = sup.evaluate(repo, "HEAD~1", today=TODAY)
    assert problems
