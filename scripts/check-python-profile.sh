#!/bin/sh
# Enforce the org Python quality profile (PY-CPLX-001, PY-CPLX-002, PY-DOC-001)
# on tracked scripts under scripts/. Thresholds come solely from
# docs/guardrails/python/profile.thresholds.yml (CI-021).
set -eu

SCRIPT_DIR="$(dirname "$0")"
SCRIPT_DIR="$(cd "${SCRIPT_DIR}" && pwd)"
ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${ROOT}"

PYTHON="${PYTHON:-python3}"
THRESHOLDS="docs/guardrails/python/profile.thresholds.yml"

if [ ! -f "${THRESHOLDS}" ]; then
	echo "error: missing ${THRESHOLDS} (initialize docs/guardrails submodule)" >&2
	exit 1
fi

"${PYTHON}" - "${THRESHOLDS}" <<'PY'
from __future__ import annotations

import json
import re
import statistics
import subprocess
import sys
from pathlib import Path

try:
    import yaml
except ImportError as exc:
    print(f"error: pyyaml is required ({exc})", file=sys.stderr)
    sys.exit(2)

REQUIRED_KEYS = (
    "max_cyclomatic_complexity",
    "avg_cyclomatic_complexity",
    "min_maintainability_index",
    "avg_maintainability_index",
    "doc_coverage",
)


def load_thresholds(path: Path) -> dict[str, float]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        print(f"error: {path} must be a YAML mapping", file=sys.stderr)
        sys.exit(1)
    thresholds: dict[str, float] = {}
    missing = [key for key in REQUIRED_KEYS if key not in data]
    if missing:
        print(f"error: {path} missing keys: {', '.join(missing)}", file=sys.stderr)
        sys.exit(1)
    for key in REQUIRED_KEYS:
        val = data[key]
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            print(f"error: {path} key '{key}' must be numeric", file=sys.stderr)
            sys.exit(1)
        thresholds[key] = float(val)
    return thresholds


def tracked_python_files() -> list[str]:
    # A new file counts before git add, so a local run agrees with CI.
    proc = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "scripts/*.py"],
        check=False,
        capture_output=True,
    )
    if proc.returncode != 0:
        msg = proc.stderr.decode("utf-8", errors="replace").strip()
        print(f"error: git ls-files failed: {msg}", file=sys.stderr)
        sys.exit(1)
    files = [
        item.decode("utf-8")
        for item in proc.stdout.split(b"\0")
        if item
    ]
    if not files:
        print("error: git ls-files 'scripts/*.py' matched no files", file=sys.stderr)
        sys.exit(1)
    return files


def run_radon_json(subcmd: str, files: list[str]) -> dict[str, object]:
    proc = subprocess.run(
        [sys.executable, "-m", "radon", subcmd, "-j", *files],
        check=False,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip()
        print(f"error: radon {subcmd} failed: {detail}", file=sys.stderr)
        sys.exit(1)
    try:
        parsed = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        print(f"error: invalid JSON from radon {subcmd}: {exc}", file=sys.stderr)
        sys.exit(1)
    if not isinstance(parsed, dict):
        print(f"error: unexpected radon {subcmd} output", file=sys.stderr)
        sys.exit(1)
    return parsed


def format_block(path: str, entry: dict[str, object]) -> str:
    classname = entry.get("classname")
    name = str(entry.get("name", "<unknown>"))
    qual = f"{classname}.{name}" if classname else name
    lineno = entry.get("lineno", "?")
    return f"{path}:{lineno} {qual}"


def main() -> int:
    thresholds = load_thresholds(Path(sys.argv[1]))
    files = tracked_python_files()

    cc_data = run_radon_json("cc", files)
    blocks: list[tuple[str, int]] = []
    failures: list[str] = []

    for path, entries in cc_data.items():
        if isinstance(entries, dict) and "error" in entries:
            failures.append(f"PY-CPLX-001: {path}: radon cc error: {entries['error']}")
            continue
        if not isinstance(entries, list):
            failures.append(f"PY-CPLX-001: {path}: unexpected radon cc entry")
            continue
        for entry in entries:
            complexity = int(entry["complexity"])
            label = format_block(path, entry)
            blocks.append((label, complexity))
            if complexity > thresholds["max_cyclomatic_complexity"]:
                failures.append(
                    f"PY-CPLX-001: {label} CC={complexity} > "
                    f"max_cyclomatic_complexity ({thresholds['max_cyclomatic_complexity']:g})"
                )

    if not blocks:
        print("error: radon cc produced no blocks to measure", file=sys.stderr)
        return 1

    cc_max = max(val for _, val in blocks)
    cc_avg = statistics.mean(val for _, val in blocks)
    if cc_avg > thresholds["avg_cyclomatic_complexity"]:
        failures.append(
            f"PY-CPLX-001: avg CC={cc_avg:.2f} > "
            f"avg_cyclomatic_complexity ({thresholds['avg_cyclomatic_complexity']:g})"
        )

    mi_data = run_radon_json("mi", files)
    mi_scores: dict[str, float] = {}
    for path, info in mi_data.items():
        if not isinstance(info, dict) or "error" in info or "mi" not in info:
            err = info.get("error", info) if isinstance(info, dict) else info
            failures.append(f"PY-CPLX-002: {path}: radon mi error: {err}")
            continue
        score = float(info["mi"])
        mi_scores[path] = score
        if score < thresholds["min_maintainability_index"]:
            failures.append(
                f"PY-CPLX-002: {path} MI={score:.2f} < "
                f"min_maintainability_index ({thresholds['min_maintainability_index']:g})"
            )

    if not mi_scores:
        print("error: radon mi produced no files to measure", file=sys.stderr)
        return 1

    worst_file = min(mi_scores, key=lambda item: mi_scores[item])
    mi_min = mi_scores[worst_file]
    mi_avg = statistics.mean(mi_scores.values())
    if mi_avg < thresholds["avg_maintainability_index"]:
        failures.append(
            f"PY-CPLX-002: avg MI={mi_avg:.2f} < "
            f"avg_maintainability_index ({thresholds['avg_maintainability_index']:g}) "
            f"(worst: {worst_file} MI={mi_min:.2f})"
        )

    doc_floor = thresholds["doc_coverage"]
    ig_proc = subprocess.run(
        [sys.executable, "-m", "interrogate", "--fail-under", f"{doc_floor:g}", *files],
        check=False,
        capture_output=True,
        text=True,
    )
    ig_output = (ig_proc.stdout + "\n" + ig_proc.stderr).strip()
    match = re.search(r"actual:\s*([0-9]+(?:\.[0-9]+)?)%", ig_output)
    doc_actual = f"{match.group(1)}%" if match else "unknown"
    if ig_proc.returncode != 0:
        failures.append(f"PY-DOC-001: interrogate failed (< {doc_floor:g}%): {ig_output}")

    print(
        f"python-profile: files={len(mi_scores)} cc_max={cc_max} "
        f"cc_avg={cc_avg:.2f} mi_min={mi_min:.2f} ({worst_file}) "
        f"mi_avg={mi_avg:.2f} doc_coverage={doc_actual}"
    )

    if failures:
        print("python-profile gate failed:", file=sys.stderr)
        for item in failures:
            print(f"  {item}", file=sys.stderr)
        return 1
    return 0


sys.exit(main())
PY
