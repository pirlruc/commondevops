"""The uv projects of the images lock one runtime, alone, with one updater entry each."""

import re

import pytest
import yaml
from test_image_locks import PROJECTS, ROOT, _load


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
