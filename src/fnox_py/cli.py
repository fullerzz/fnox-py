from __future__ import annotations

import sys
from importlib.metadata import version as pkg_version

from .binary import find_fnox_bin
from .errors import FnoxError
from .runner import run, run_passthrough


def main() -> None:
    args = sys.argv[1:]
    subcmd = args[0] if args else None
    try:
        if subcmd == "which":
            print(find_fnox_bin())  # noqa: T201
        elif subcmd in ("version", "doctor"):
            print(f"fnox-py {pkg_version('fnox-py')}")  # noqa: T201
            if subcmd == "doctor":
                print(f"Python  {sys.version}")  # noqa: T201
                print(f"Binary  {find_fnox_bin()}")  # noqa: T201
            print(run(["version"]).stdout.strip())  # noqa: T201
        else:
            run_passthrough(args)
    except (FnoxError, OSError) as exc:
        print(str(exc), file=sys.stderr)  # noqa: T201
        sys.exit(1)
