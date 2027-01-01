from __future__ import annotations

import dataclasses
import os
import subprocess
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import NoReturn

from .binary import find_fnox_bin
from .errors import FnoxCommandError, FnoxError, FnoxNotFoundError, FnoxTimeoutError


@dataclasses.dataclass(frozen=True, slots=True)
class FnoxResult:
    returncode: int
    stdout: str = dataclasses.field(repr=False)
    stderr: str = dataclasses.field(repr=False)
    cmd: list[str] = dataclasses.field(repr=False)


def run(
    args: Sequence[str],
    *,
    env: Mapping[str, str] | None = None,
    cwd: str | Path | None = None,
    check: bool = True,
    timeout: float | None = None,
    input: str | None = None,
) -> FnoxResult:
    """Capture UTF-8 output without translating newlines inside secrets."""
    fnox = find_fnox_bin()
    cmd = [fnox, *args]

    run_env: dict[str, str] | None = None
    if env is not None:
        run_env = {**os.environ, **env}

    try:
        proc = subprocess.run(  # noqa: S603
            cmd,
            capture_output=True,
            env=run_env,
            cwd=cwd,
            timeout=timeout,
            input=input.encode() if input is not None else None,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise FnoxTimeoutError(f"fnox timed out after {exc.timeout}s") from None
    except FileNotFoundError as exc:
        raise FnoxNotFoundError(str(exc)) from exc

    try:
        stdout = proc.stdout.decode(errors="replace" if proc.returncode else "strict")
    except UnicodeDecodeError:
        raise FnoxError("Expected UTF-8 text, got binary output from fnox") from None
    stderr = proc.stderr.decode(errors="replace")

    if check and proc.returncode != 0:
        raise FnoxCommandError(proc.returncode, stdout, stderr, cmd)

    return FnoxResult(proc.returncode, stdout, stderr, cmd)


def run_passthrough(
    args: Sequence[str],
    *,
    env: Mapping[str, str] | None = None,
    cwd: str | Path | None = None,
) -> NoReturn:
    """Run fnox, forwarding stdio directly. On Unix, replaces the process."""
    fnox = find_fnox_bin()
    cmd = [fnox, *args]

    if sys.platform == "win32":
        try:
            proc = subprocess.run(cmd, env=env, cwd=cwd, check=False)  # noqa: S603
        except KeyboardInterrupt:
            sys.exit(2)
        sys.exit(proc.returncode)
    else:
        if env is not None:
            os.environ.update(env)
        if cwd is not None:
            os.chdir(cwd)
        os.execvp(fnox, cmd)  # noqa: S606
