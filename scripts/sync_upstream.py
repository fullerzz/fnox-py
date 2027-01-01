#!/usr/bin/env python3
"""Sync bundled fnox hashes from the latest stable release or a specific --version."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import tarfile
import tempfile
import zipfile
from pathlib import Path
from typing import TypedDict
from urllib.request import Request, urlopen

from rich.traceback import install

install()

REPO_ROOT = Path(__file__).resolve().parent.parent
VERSION_FILE = REPO_ROOT / "FNOX_VERSION.txt"
HASHES_FILE = REPO_ROOT / "FNOX_HASHES.json"

GITHUB_API_URL = "https://api.github.com/repos/jdx/fnox/releases"
GITHUB_RELEASE_URL = "https://github.com/jdx/fnox/releases/download"

ASSET_NAMES: list[str] = [
    "fnox-aarch64-apple-darwin",
    "fnox-aarch64-pc-windows-msvc",
    "fnox-aarch64-unknown-linux-gnu",
    "fnox-x86_64-apple-darwin",
    "fnox-x86_64-pc-windows-msvc",
    "fnox-x86_64-unknown-linux-gnu",
]


class ReleaseInfo(TypedDict):
    version: str
    digests: dict[str, str | None]


class AssetHashes(TypedDict):
    archive_sha256: str
    binary_sha256: str


def _normalize_version(tag: str) -> str:
    if not isinstance(tag, str) or not re.fullmatch(r"v?(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}", tag):
        raise ValueError("Expected a stable fnox version (vX.Y.Z or X.Y.Z)")
    return tag.removeprefix("v")


def _fetch_release(token: str | None = None, version: str | None = None) -> ReleaseInfo:
    endpoint = "latest" if version is None else f"tags/v{_normalize_version(version)}"
    req = Request(f"{GITHUB_API_URL}/{endpoint}")  # noqa: S310
    req.add_header("Accept", "application/vnd.github+json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")

    with urlopen(req) as resp:  # noqa: S310
        data = json.loads(resp.read().decode())

    resolved = _normalize_version(data["tag_name"])
    if data.get("draft") or data.get("prerelease"):
        raise ValueError("Expected a published stable release")
    if version is not None and resolved != version:
        raise ValueError("Release tag does not match requested version")
    return ReleaseInfo(
        version=resolved,
        digests={asset["name"]: asset.get("digest") for asset in data.get("assets", [])},
    )


def _read_current_version() -> str | None:
    if not VERSION_FILE.is_file():
        return None
    text = VERSION_FILE.read_text().strip()
    return _normalize_version(text) if text else None


def _archive_url(version: str, asset_name: str) -> str:
    ext = ".zip" if "windows" in asset_name else ".tar.gz"
    return f"{GITHUB_RELEASE_URL}/v{version}/{asset_name}{ext}"


def _download_archive(url: str, dest: Path) -> None:
    subprocess.run(["curl", "-fsSL", "-o", str(dest), url], check=True)


def _sha256_digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def _extract_binary_and_hash(archive: Path, asset_name: str, work_dir: Path) -> str:
    """Open tar/zip archive, find fnox binary, extract it, and return its SHA256."""
    is_windows = "windows" in asset_name
    binary_name = "fnox.exe" if is_windows else "fnox"

    if is_windows:
        with zipfile.ZipFile(archive) as zf:
            for name in zf.namelist():
                if name.endswith(binary_name):
                    extracted = work_dir / binary_name
                    with zf.open(name) as src, extracted.open("wb") as dst:
                        dst.write(src.read())
                    return _sha256_digest(extracted)
    else:
        with tarfile.open(archive) as tf:
            for member in tf.getmembers():
                if member.name.endswith(binary_name):
                    f = tf.extractfile(member)
                    if f is None:
                        continue
                    extracted = work_dir / binary_name
                    extracted.write_bytes(f.read())
                    return _sha256_digest(extracted)

    msg = f"Could not find {binary_name} in archive {archive.name}"
    raise FileNotFoundError(msg)


def _compute_platform_hashes(version: str, work_dir: Path, digests: dict[str, str | None]) -> dict[str, AssetHashes]:
    """Download and hash all platform archives and binaries."""
    hashes: dict[str, AssetHashes] = {}

    for asset_name in ASSET_NAMES:
        url = _archive_url(version, asset_name)
        ext = ".zip" if "windows" in asset_name else ".tar.gz"
        archive_path = work_dir / f"{asset_name}{ext}"

        print(f"  Downloading {asset_name}...")
        _download_archive(url, archive_path)
        archive_hash = _sha256_digest(archive_path)

        expected = digests.get(archive_path.name)
        if expected is not None and expected != f"sha256:{archive_hash}":
            raise ValueError(f"GitHub digest mismatch for {archive_path.name}")

        binary_dir = work_dir / asset_name
        binary_dir.mkdir()
        binary_hash = _extract_binary_and_hash(archive_path, asset_name, binary_dir)

        hashes[asset_name] = AssetHashes(
            archive_sha256=archive_hash,
            binary_sha256=binary_hash,
        )
        print(f"    archive: {archive_hash}")
        print(f"    binary:  {binary_hash}")

    return hashes


def _write_version_file(version: str) -> None:
    VERSION_FILE.write_text(version + "\n")


def _write_hashes_file(version: str, hashes: dict[str, AssetHashes]) -> None:
    data = {version: hashes}
    HASHES_FILE.write_text(json.dumps(data, indent=2) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync fnox-py with latest upstream jdx/fnox release")
    parser.add_argument("--version", type=_normalize_version, help="Fetch a specific stable release")
    parser.add_argument("--backfill", action="store_true", help="Allow an older --version on a separate release branch")
    parser.add_argument("--proposed-version", type=_normalize_version, help="Version already proposed by the open PR")
    parser.add_argument("--token", help="GitHub API token (or set GH_TOKEN / GITHUB_TOKEN env var)")
    parser.add_argument("--dry-run", action="store_true", help="Fetch and compute but do not write files")
    parser.add_argument("--force", action="store_true", help="Update even if version matches")
    args = parser.parse_args()
    if args.backfill and not args.version:
        parser.error("--backfill requires --version")

    token = args.token or os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")

    release = _fetch_release(token, args.version)
    version = release["version"]
    current = _read_current_version()

    print(f"VERSION={version}")
    print(f"RELEASE_URL=https://github.com/jdx/fnox/releases/tag/v{version}")
    if current and not args.backfill and tuple(map(int, version.split("."))) < tuple(map(int, current.split("."))):
        print(f"Skipping downgrade from {current}.")
        print("UPDATED=false")
        return
    if not args.force and version in (current, args.proposed_version):
        print("Already current or proposed.")
        print("UPDATED=false")
        return

    print(f"Computing hashes for v{version}...")
    with tempfile.TemporaryDirectory() as work_dir:
        hashes = _compute_platform_hashes(version, Path(work_dir), release["digests"])

    if not args.dry_run:
        _write_version_file(version)
        _write_hashes_file(version, hashes)
        print(f"Updated FNOX_VERSION.txt and FNOX_HASHES.json to {version}")
    else:
        print("Dry run — files not written.")

    print("UPDATED=true")


if __name__ == "__main__":
    main()
