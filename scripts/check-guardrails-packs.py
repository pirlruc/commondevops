#!/usr/bin/env python3
"""Fail when a language in the tree has no docs/guardrails pack (GS-PACK-001).

Vendored from github-scaffold scripts/check-guardrails-packs.py at scaffold
1.18.0. The workflow also checks out that pin before it runs the copy there.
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
        print(
            f"error: language in use has no docs/guardrails pack: {joined}",
            file=sys.stderr,
        )
        return 1
    print("guardrails packs ok")
    return 0


def _write(path: Path, text: str = "x\n") -> None:
    """Create parent directories and write UTF-8 text to ``path``."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _expect(root: Path, names: list[str], detail: str) -> bool:
    """True when missing_packs(root) equals names."""
    found = missing_packs(root)
    if found == names:
        return True
    print(f"error: {detail}: got {found}, want {names}", file=sys.stderr)
    return False


_SELF_TEST_STEPS: tuple[tuple[dict[str, str], list[str], str], ...] = (
    ({"src/a.cpp": "x\n"}, ["cpp"], "missing cpp pack"),
    ({"docs/guardrails/cpp/guardrails.md": "# C++\n"}, [], "present cpp pack"),
    (
        {
            "Proof.lean": "x\n",
            "lakefile.toml": "x\n",
            "lean-toolchain": "leanprover/lean4:v4.16.0\n",
        },
        ["lean"],
        "missing lean pack",
    ),
    (
        {
            "docs/guardrails/lean/guardrails.md": "# Lean\n",
            "model.mlx": "x\n",
            "app.mlapp": "x\n",
            "plant.slx": "x\n",
        },
        ["matlab"],
        "missing matlab pack",
    ),
    (
        {
            "docs/guardrails/matlab/guardrails.md": "# MATLAB\n",
            "stack.tofu": "x\n",
        },
        ["opentofu"],
        "missing opentofu pack",
    ),
    (
        {
            "docs/guardrails/opentofu/guardrails.md": "# OpenTofu\n",
            "specs/Clock.tla": "x\n",
        },
        [],
        "a TLA+ model must not require a pack",
    ),
)


def _self_test() -> int:
    """A language with no pack fails. A covered language and an empty tree pass."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for files, wanted, detail in _SELF_TEST_STEPS:
            for rel, text in files.items():
                _write(root / rel, text)
            if not _expect(root, wanted, detail):
                return 1
        empty = root / "empty"
        empty.mkdir()
        if not _expect(empty, [], "a tree with no language"):
            return 1
    print("guardrails pack self-test ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
