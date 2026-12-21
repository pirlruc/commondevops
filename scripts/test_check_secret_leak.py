"""The leak search finds each form it knows, and never passes on an empty source."""

from __future__ import annotations

import base64
import gzip
from collections.abc import Callable
from pathlib import Path

import check_secret_leak as leak
import pytest

VALUE = "Zoë+Quill/7731?"


@pytest.fixture
def work(tmp_path: Path) -> Path:
    """One marker and one clean source."""
    (tmp_path / "markers").write_text(f"\nname={VALUE}\n")
    (tmp_path / "dump.sql").write_text("INSERT INTO people VALUES ('x');\n")
    return tmp_path


def check(work: Path, *sources: str) -> int:
    """Search the sources."""
    lines = "\n".join(str(work / source) for source in sources)
    return leak.main(["--markers", str(work / "markers"), "--sources", lines])


def test_a_clean_source_passes_and_reports_its_size(work: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The size shows that the search read something."""
    assert check(work, "dump.sql") == 0
    assert "dump.sql: 33 bytes" in capsys.readouterr().out


@pytest.mark.parametrize("shift", range(3))
@pytest.mark.parametrize(
    ("form", "encode"),
    [
        ("plain", lambda data: data),
        ("hexadecimal", lambda data: data.hex().upper().encode()),
        ("base64", base64.b64encode),
        ("base64", base64.urlsafe_b64encode),
        ("plain", gzip.compress),
    ],
)
def test_each_form_is_found(
    work: Path, capsys: pytest.CaptureFixture[str], shift: int, form: str, encode: Callable[[bytes], bytes]
) -> None:
    """Base64 looks different at each of its three positions."""
    (work / "logs" / "deep").mkdir(parents=True)
    (work / "logs" / "deep" / "app.log").write_bytes(encode(b"x" * shift + VALUE.encode() + b" secret-context"))
    assert check(work, "dump.sql", "logs") == 1
    out = capsys.readouterr().out
    assert f"app.log has the marker name ({form})" in out
    assert "secret-context" not in out
    assert VALUE not in out


@pytest.mark.parametrize("name", ["gone", "empty"])
def test_a_source_without_content_fails(work: Path, capsys: pytest.CaptureFixture[str], name: str) -> None:
    """A dump that failed is not a clean dump (CI-035)."""
    (work / "empty").mkdir()
    assert check(work, "dump.sql", name) == 1
    assert "is missing or empty" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("markers", "sources", "message"),
    [
        ("", ("dump.sql",), "has no marker"),
        ("name=short", ("dump.sql",), "marker 1 is not name=value"),
        ("just-a-value", ("dump.sql",), "marker 1 is not name=value"),
        (f"name={VALUE}", (), "name at least one source"),
        (f"name={VALUE}", ("broken.gz",), "damaged gzip"),
    ],
)
def test_inputs_that_cannot_find_anything_fail(
    work: Path, capsys: pytest.CaptureFixture[str], markers: str, sources: tuple[str, ...], message: str
) -> None:
    """The message does not print the value."""
    (work / "markers").write_text(markers)
    (work / "broken.gz").write_bytes(b"\x1f\x8bnothing")
    assert check(work, *sources) == 1
    out = capsys.readouterr().out
    assert message in out
    assert "short" not in out


def test_the_self_test_runs_first(work: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    """A search that lost a form stops before it reports a pass."""
    real = leak.forms
    monkeypatch.setattr(leak, "forms", lambda value: {**real(value), "base64": real("another value")["plain"]})
    assert check(work, "dump.sql") == 1
    assert "the self-test failed for: base64" in capsys.readouterr().out
