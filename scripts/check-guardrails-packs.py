#!/usr/bin/env python3
"""Fail when a language in the tree has no docs/guardrails pack (GS-PACK-001).

Vendored from github-scaffold scripts/check-guardrails-packs.py at scaffold
1.23.0. The workflow also checks out that pin before it runs the copy there.
"""

from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

_SKIP = {
    ".git",
    "docs/guardrails",
    ".github/scaffold",
    "node_modules",
    "build",
    "build-host",
    "third_party",
    "vendor",
    ".venv",
}

# A manifest or extension that means the language is in use, and the pack dir it needs.
_RULES: tuple[tuple[str, str], ...] = (
    ("*.cpp", "cpp"),
    ("*.cc", "cpp"),
    ("*.cxx", "cpp"),
    ("*.hpp", "cpp"),
    ("pyproject.toml", "python"),
    ("setup.py", "python"),
    ("*.kt", "kotlin"),
    ("build.gradle", "kotlin"),
    ("build.gradle.kts", "kotlin"),
    ("AndroidManifest.xml", "android"),
    ("*.java", "java"),
    ("*.swift", "swift"),
    ("Package.swift", "swift"),
    ("Dockerfile", "docker"),
    ("Dockerfile.*", "docker"),
    ("*.tf", "opentofu"),
    ("*.tofu", "opentofu"),
    ("*.proto", "protobuf"),
    ("ansible.cfg", "ansible"),
    ("go.mod", "go"),
    ("Cargo.toml", "rust"),
    ("package.json", "node"),
    ("*.lean", "lean"),
    ("lakefile.lean", "lean"),
    ("lakefile.toml", "lean"),
    ("lean-toolchain", "lean"),
    ("*.mlx", "matlab"),
    ("*.mlapp", "matlab"),
    ("*.slx", "matlab"),
    # The packs name their own signal: a migration directory, and an HTML entry page.
    ("alembic.ini", "sql"),
    ("migrations/*.sql", "sql"),
    ("index.html", "web"),
    # *.m is not a MATLAB signal. Objective-C uses the same suffix.
    # *.tla has no pack. A committed model is CI-068 (GR-SPEC-001).
)


def _skipped(path: Path, root: Path) -> bool:
    """True when path sits under a tree this check does not own."""
    rel = path.relative_to(root).as_posix()
    return any(rel == name or rel.startswith(f"{name}/") for name in _SKIP)


def languages_in_use(root: Path) -> set[str]:
    """Return pack names implied by manifests and source files under root."""
    found: set[str] = set()
    for pattern, pack in _RULES:
        for path in root.rglob(pattern):
            if not path.is_file() or _skipped(path, root):
                continue
            rel = path.relative_to(root).as_posix()
            if pack == "node" and rel.startswith(".github/dependencies/"):
                continue
            found.add(pack)
    return found


def missing_packs(root: Path) -> list[str]:
    """Return languages in use that have no guardrails.md in the pin."""
    used = languages_in_use(root)
    if not used:
        return []
    guardrails = root / "docs" / "guardrails"
    if not guardrails.is_dir():
        return sorted(used)
    missing = []
    for pack in sorted(used):
        if not (guardrails / pack / "guardrails.md").is_file():
            missing.append(pack)
    return missing


def main(argv: list[str] | None = None) -> int:
    """CLI entry. --self-test uses a temporary tree and does not scan the repo."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    if args.self_test:
        return _self_test()
    missing = missing_packs(args.root.resolve())
    if missing:
        joined = ", ".join(missing)
        print(f"error: language in use has no docs/guardrails pack: {joined}", file=sys.stderr)
        return 1
    print("guardrails packs ok")
    return 0


def _write(path: Path, text: str = "x\n") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _expect(root: Path, names: list[str], detail: str) -> bool:
    """True when missing_packs(root) equals names."""
    found = missing_packs(root)
    if found == names:
        return True
    print(f"error: {detail}: got {found}, want {names}", file=sys.stderr)
    return False


# Files to add, the packs then missing, and what a wrong answer means. A step that
# reports a missing pack adds that pack before the next step.
_STEPS: tuple[tuple[tuple[str, ...], list[str], str], ...] = (
    (("src/a.cpp",), ["cpp"], "missing cpp pack"),
    ((), [], "present cpp pack"),
    (("Proof.lean", "lakefile.toml", "lean-toolchain"), ["lean"], "missing lean pack"),
    (("model.mlx", "app.mlapp", "plant.slx"), ["matlab"], "missing matlab pack"),
    (("stack.tofu",), ["opentofu"], "missing opentofu pack"),
    (("schema.sql",), [], "a .sql file alone must not require a pack"),
    (("db/migrations/V1__init.sql", "web/index.html"), ["sql", "web"], "missing sql and web packs"),
    (("specs/Clock.tla",), [], "a TLA+ model must not require a pack"),
)


def _self_test() -> int:
    """A language with no pack fails. A covered language and an empty tree pass."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        if not _expect(root, [], "a tree with no language"):
            return 1
        for names, missing, detail in _STEPS:
            for name in names:
                _write(root / name)
            if not _expect(root, missing, detail):
                return 1
            for pack in missing:
                _write(root / "docs" / "guardrails" / pack / "guardrails.md")
    print("guardrails pack self-test ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
