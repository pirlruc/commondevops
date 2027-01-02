"""The uv projects of the images match their locks and the script lock (CI-039)."""

import re
import tomllib
from pathlib import Path

import pytest
import yaml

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
def test_the_version_file_names_the_runtime_of_the_lock(folder: str) -> None:
    """The updater reads .python-version, and the lock resolves that version only (SC-DEP-013)."""
    version = (ROOT / folder / ".python-version").read_text(encoding="utf-8").strip()
    assert _load(folder, "pyproject.toml")["project"]["requires-python"] == f"=={version}.*"
    assert _load(folder, "uv.lock")["requires-python"] == f"=={version}.*"
    for dockerfile in (ROOT / folder).glob("Dockerfile*"):
        images = re.findall(r"dhi\.io/python:([\d.]+)-", dockerfile.read_text(encoding="utf-8"))
        assert images and set(images) == {version}, dockerfile.name


@pytest.mark.parametrize("folder", PROJECTS)
def test_the_lock_stands_on_its_own(folder: str) -> None:
    """No requirements file, and no other project, feeds the lock (SC-DEP-013)."""
    assert not list((ROOT / folder).glob("requirements*"))
    uv_table = _load(folder, "pyproject.toml")["tool"]["uv"]
    assert not {"workspace", "sources", "constraint-dependencies"} & set(uv_table)


def test_dependabot_has_one_uv_entry_for_each_project() -> None:
    """Each project has its own uv entry, and no pip entry is left for it (SC-DEP-001)."""
    config = yaml.safe_load((ROOT / ".github/dependabot.yml").read_text(encoding="utf-8"))
    entries = [(entry["package-ecosystem"], entry.get("directory")) for entry in config["updates"]]
    assert sorted(folder for ecosystem, folder in entries if ecosystem == "uv") == sorted(f"/{p}" for p in PROJECTS)
    assert not [folder for ecosystem, folder in entries if ecosystem == "pip" and str(folder).startswith("/docker/")]
