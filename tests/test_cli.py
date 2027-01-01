from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import patch

import pytest

from fnox_py.cli import main


def test_which(fake_fnox: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setenv("FNOX_PY_BINARY", str(fake_fnox))
    with patch.object(sys, "argv", ["fnox-py", "which"]):
        main()
    if capsys.readouterr().out.strip() != str(fake_fnox):
        pytest.fail("which did not return the resolved path")


@pytest.mark.parametrize("command", ["doctor", "version"])
def test_diagnostics(
    command: str, fake_fnox: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("FNOX_PY_BINARY", str(fake_fnox))
    fake_fnox.write_text("#!/bin/sh\necho fnox 1.0.0\n")
    with patch.object(sys, "argv", ["fnox-py", command]):
        main()
    out = capsys.readouterr().out
    if "fnox-py" not in out or "fnox 1.0.0" not in out:
        pytest.fail("expected wrapper and binary versions")
    if command == "doctor" and ("Python" not in out or str(fake_fnox) not in out or "Bundled" in out):
        pytest.fail("doctor should report Python and the resolved path without guessing its origin")


@pytest.mark.parametrize("command", ["doctor", "version"])
def test_failed_version_hides_output(
    command: str, fake_fnox: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("FNOX_PY_BINARY", str(fake_fnox))
    fake_fnox.write_text("#!/bin/sh\necho sensitive\necho sensitive >&2\nexit 2\n")
    with patch.object(sys, "argv", ["fnox-py", command]), pytest.raises(SystemExit, match=r"^1$"):
        main()
    captured = capsys.readouterr()
    if "exit code 2" not in captured.err or "sensitive" in captured.err + captured.out:
        pytest.fail("expected a sanitized non-zero version diagnostic")


@pytest.mark.parametrize("args", [[], ["get", "TEST"], ["which"], ["doctor"], ["version"]])
def test_missing_binary(
    args: list[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("FNOX_PY_BINARY", str(tmp_path / "missing"))
    with patch.object(sys, "argv", ["fnox-py", *args]), pytest.raises(SystemExit, match=r"^1$"):
        main()
    error = capsys.readouterr().err
    if "does not exist" not in error or "Traceback" in error:
        pytest.fail("expected a concise missing-binary diagnostic")


@pytest.mark.parametrize("args", [[], ["get", "TEST"], ["doctor"], ["version"]])
def test_non_executable_binary(
    args: list[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    binary = tmp_path / "fnox"
    binary.touch()
    monkeypatch.setenv("FNOX_PY_BINARY", str(binary))
    with patch.object(sys, "argv", ["fnox-py", *args]), pytest.raises(SystemExit, match=r"^1$"):
        main()
    error = capsys.readouterr().err
    if not error or "Traceback" in error:
        pytest.fail("expected a concise non-executable diagnostic")
