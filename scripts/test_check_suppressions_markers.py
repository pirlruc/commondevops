"""Tests for language suppression markers and special-case filters."""

from __future__ import annotations

import check_suppressions as sup
import pytest


def j(*parts: str) -> str:
    """Join fragments so this file does not contain a marker."""
    return "".join(parts)


_SAMPLES = [
    ("a.py", j("x  # ", "noqa")),
    ("b.py", j("y  # ", "type: ", "ignore")),
    ("c.py", j("z  # ", "pragma: ", "no ", "cover")),
    ("d.py", j("@pytest.mark.", "skip")),
    ("e.py", j("except ValueError: ", "pass")),
    ("f.cpp", j("int x; // ", "NO", "LINT")),
    ("g.cc", j("GTEST_", "SKIP();")),
    ("h.hpp", j("TEST(A, ", "DISABLED_", "Flaky) {}")),
    ("i.h", j("// ", "cppcheck", "-suppress uninitvar")),
    ("j.cpp", j("#", "pragma clang diagnostic ", "ignored", ' "-Wfoo"')),
    ("k.rs", j("#", "[allow", "(dead_code)]")),
    ("l.rs", j("#", "[ignore]")),
    ("m.lean", j("sor", "ry")),
    ("n.lean", j("ax", "iom foo : True")),
    ("o.kt", j("@", "Suppress", '("UNUSED")')),
    ("p.kt", j("// ", "ktlint", "-disable")),
    ("q.swift", j("// ", "swiftlint", ":disable force_cast")),
    ("r.sh", j("# shellcheck ", "disable=SC2086")),
    ("s.js", j("// ", "eslint", "-disable no-console")),
    ("t.ts", j("// @", "ts-ignore")),
    ("u.ts", j("// @", "ts-expect-error")),
    ("v.java", j("@", "Ignore")),
    ("w.java", j("@", "Disabled")),
    ("x.js", j("it.", "skip()")),
    ("y.cpp", j("cat", "ch (const std::exception&) {}")),
    ("z.py", j("cat", "ch () {}")),
    ("aa.Dockerfile", j("# hadolint ", "ignore=DL3008")),
    ("ab.Dockerfile", j("# kics-scan ", "disable=healthcheck")),
    ("ac.py", j("# ", "no", "sec")),
    ("ad.py", j("# ", "no", "semgrep")),
    ("ae.toml", j("# gitleaks: ", "allow")),
    ("af.kt", j("@", "SuppressLint", '("SdCardPath")')),
    ("ag.java", j("@", "SuppressWarnings", '("unchecked")')),
    ("ah.swift", j("// swiftformat: ", "disable wrap")),
    ("ai.tf", j("# checkov: ", "skip=CKV_AWS_1")),
    ("aj.Dockerfile", j("# trivy: ", "ignore CVE-1")),
    ("ak.kt", j("x() // ", "NO", "SONAR")),
    ("al.yml", j("uses: a/b@v1 # zizmor", ": ", "ignore[unpinned-uses]")),
    (".trivyignore", "CVE-2026-1"),
    (".semgrepignore", "vendor/"),
    (".gitleaksignore", "abc123:file:rule:1"),
    (".hadolint.yaml", "  - DL3008"),
    (".grype.yaml", "  - vulnerability: CVE-1"),
]


@pytest.mark.parametrize(("path", "line"), _SAMPLES)
def test_markers_by_language(path: str, line: str) -> None:
    """Each language marker matches its configured pattern."""
    assert sup.marker_labels(path, line)


@pytest.mark.parametrize(
    ("path", "line", "expected"),
    [
        ("notes.py", j("ax", "iom is a word"), []),
        ("tests/test_a.py", j("time.", "sle", "ep(1)"), ["sleep"]),
        ("src/app.py", j("time.", "sle", "ep(1)"), []),
        ("detekt-baseline.xml", "  <ID>Foo</ID>", ["baseline"]),
        ("detekt-baseline.xml", "<?xml version='1.0'?>", []),
        (".trivyignore", "# comment", []),
        (".grype.yaml", "ignore: []", []),
        (".hadolint.yaml", "ignored:", []),
    ],
)
def test_marker_special_cases(path: str, line: str, expected: list[str]) -> None:
    """Suffix guards, test sleeps, baselines, and ignore headers behave accurately."""
    assert sup.marker_labels(path, line) == expected
