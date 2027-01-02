"""The uv projects of the images match their locks and the script lock (CI-039)."""

import re
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PROJECTS = ("docker/ci-lint", "docker/ci-iac")
PIN = re.compile(r"^([A-Za-z0-9._-]+)(?:\[[\w,]+\])?==([\w.]+)$")


def _load(folder: str, name: str) -> dict:
    return tomllib.loads((ROOT / folder / name).read_text(encoding="utf-8"))


def _pins(lines: list[str]) -> dict[str, str]:
    """Return name and version of each line. Every line has to be an exact pin."""
    matches = {line: PIN.match(line) for line in lines}
    assert all(matches.values()), matches
    return {match[1].lower(): match[2] for match in matches.values() if match}


@pytest.mark.parametrize("folder", PROJECTS)
def test_lock_has_every_pin_with_a_hash(folder: str) -> None:
    """A changed pin without a new lock fails, and so does a package without a hash."""
    project = _load(folder, "pyproject.toml")
    lock = {package["name"]: package for package in _load(folder, "uv.lock")["package"]}
    groups = project["dependency-groups"].values()
    lines = [line for group in groups for line in group] + project["tool"]["uv"].get("override-dependencies", [])
    assert {name: lock[name]["version"] for name in _pins(lines)} == _pins(lines)
    for package in lock.values():
        if "virtual" not in package["source"]:
            assert all(wheel["hash"].startswith("sha256:") for wheel in package["wheels"]), package["name"]


def test_both_semgrep_locks_have_the_same_overrides() -> None:
    """The image and scripts/requirements.txt install one set of versions (CMN-MCP-001)."""
    text = (ROOT / "scripts/ci-overrides.txt").read_text(encoding="utf-8")
    script = [line for line in text.splitlines() if line and not line.startswith("#")]
    image = _load("docker/ci-lint", "pyproject.toml")["tool"]["uv"]["override-dependencies"]
    assert _pins(script) == _pins(image)


@pytest.mark.parametrize("dockerfile", ["ci-lint/Dockerfile", "ci-lint/Dockerfile.alpine", "ci-iac/Dockerfile"])
def test_the_image_installs_a_group_of_its_lock(dockerfile: str) -> None:
    """The build exports a group that exists, and installs it with its hashes."""
    path = ROOT / "docker" / dockerfile
    text = path.read_text(encoding="utf-8")
    groups = re.findall(r"uv export .*--frozen .*--only-group (\S+)", text)
    assert len(groups) == 1
    assert groups[0] in _load(str(path.parent.relative_to(ROOT)), "pyproject.toml")["dependency-groups"]
    assert "--no-deps --require-hashes" in text



@pytest.mark.parametrize("folder", PROJECTS)
def test_the_entry_waits_a_day_longer_than_the_lock(folder: str) -> None:
    """Dependabot proposes no release that exclude-newer makes uv refuse (GS-DEPCOOLDOWN-001).

    github-scaffold 1.25.4 reads exclude-newer only from the root pyproject.toml,
    so this test covers the image projects.
    """
    import yaml

    window = _load(folder, "pyproject.toml")["tool"]["uv"]["exclude-newer"]
    days = int(re.fullmatch(r"(\d+) days?", window)[1])
    config = yaml.safe_load((ROOT / ".github/dependabot.yml").read_text(encoding="utf-8"))
    entry = next(e for e in config["updates"] if e["package-ecosystem"] == "uv" and e.get("directory") == f"/{folder}")
    assert entry["cooldown"]["default-days"] == days + 1
