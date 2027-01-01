"""Run with the clean wheel environment's python -I, not the source checkout."""

import os
import sys
import sysconfig
import tempfile
import tomllib
from base64 import b64decode, b64encode
from importlib.metadata import version
from pathlib import Path

import fnox_py as fnox


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    expected = (root / "FNOX_VERSION.txt").read_text().strip()
    package = tomllib.loads((root / "pyproject.toml").read_text())["project"]["version"]
    if version("fnox-py") != package or not Path(fnox.__file__).is_relative_to(sys.prefix):
        raise RuntimeError("Expected fnox-py installed in the test environment")
    binary = Path(sysconfig.get_path("scripts")) / ("fnox.exe" if os.name == "nt" else "fnox")
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp).resolve()
        original = Path.cwd()
        try:
            os.chdir(home)
            for key in list(os.environ):
                if key.upper() not in {"SYSTEMROOT", "TEMP", "TMP", "TMPDIR", "WINDIR"}:
                    del os.environ[key]
            os.environ.update(
                HOME=str(home),
                USERPROFILE=str(home),
                APPDATA=str(home),
                LOCALAPPDATA=str(home),
                FNOX_NON_INTERACTIVE="true",
                FNOX_NO_DAEMON="true",
                PATH=os.pathsep.join([str(binary.parent), os.defpath]),
            )
            check_api(home, binary, expected)
        finally:
            os.chdir(original)


def check_api(home: Path, binary: Path, expected: str) -> None:
    config = home / "fnox.toml"
    text = "one\r\ntwo\n"
    payload = b"\xff\x00\n"
    config.write_text(
        'root = true\n[providers.local]\ntype = "plain"\n'
        '[secrets]\nSAMPLE = { provider = "local", value = "sample" }\n'
        '[profiles.staging.secrets]\nSAMPLE = { provider = "local", value = "stage" }\n'
        f'TEXT64 = {{ provider = "local", value = "{b64encode(text.encode()).decode()}" }}\n'
        f'BINARY64 = {{ provider = "local", value = "{b64encode(payload).decode()}" }}\n'
    )
    if Path(fnox.find_fnox_bin()) != binary or fnox.version(timeout=15) != f"fnox {expected}":
        raise RuntimeError("Incorrect bundled binary or version")
    if fnox.get("SAMPLE") != "sample" or fnox.get("SAMPLE", profile="staging") != "stage":
        raise RuntimeError("Incorrect profile resolution")
    if fnox.get("TEXT64", profile="staging", base64_decode=True) != text:
        raise RuntimeError("Decoded text changed line breaks")
    if b64decode(fnox.get("BINARY64", profile="staging"), validate=True) != payload:
        raise RuntimeError("Binary secret did not round-trip")
    if fnox.providers() != ["local"] or sorted(fnox.profiles()) != ["default", "staging"]:
        raise RuntimeError("Incorrect provider/profile names")
    if fnox.export_json()["secrets"] != {"SAMPLE": "sample"}:
        raise RuntimeError("Incorrect export")
    if os.name == "posix":
        (home / "lease.json").write_text('{"credentials":{"SAMPLE_LEASE":"demo"},"lease_id":"local"}')
        with config.open("a") as stream:
            stream.write('[leases.demo]\ntype = "command"\ncreate_command = "cat lease.json"\n')
        if fnox.lease_create("demo", duration="1m", label="test", timeout=15).get("SAMPLE_LEASE") != "demo":
            raise RuntimeError("Incorrect lease credentials")
    if not fnox.schema() or config not in map(Path, fnox.config_files()):
        raise RuntimeError("Missing schema or configuration file")


if __name__ == "__main__":
    main()
