"""Check the version pins before creating a tag or publishing distributions."""

import json
import os
import re
import tomllib
from pathlib import Path


def validate_versions(upstream: str, package: str, locked: str, tag: str | None) -> None:
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", upstream):
        raise ValueError("Invalid upstream version")
    if not re.fullmatch(re.escape(upstream) + r"(?:\.post[1-9][0-9]*)?", package) or package != locked:
        raise ValueError("Package version must match uv.lock and the bundled version (optional .postN)")
    if tag is not None and tag != f"v{package}":
        raise ValueError("Tag does not match package version")


def main() -> None:
    upstream = Path("FNOX_VERSION.txt").read_text().strip()
    package = tomllib.loads(Path("pyproject.toml").read_text())["project"]["version"]
    lock = tomllib.loads(Path("uv.lock").read_text())["package"]
    [locked] = [item["version"] for item in lock if item["name"] == "fnox-py"]
    tag = os.environ["GITHUB_REF_NAME"] if os.getenv("GITHUB_REF_TYPE") == "tag" else None
    validate_versions(upstream, package, locked, tag)
    if upstream not in json.loads(Path("FNOX_HASHES.json").read_text()):
        raise ValueError("Missing hashes for the bundled version")
    print(package)


if __name__ == "__main__":
    main()
