from __future__ import annotations

import json
import unicodedata
from collections.abc import Mapping
from pathlib import Path
from typing import Any, NotRequired, TypedDict, cast

from . import runner
from .errors import FnoxError


class ExportData(TypedDict):
    secrets: dict[str, str]
    metadata: NotRequired[dict[str, object] | None]


def _json_object(stdout: str) -> dict[str, Any]:
    try:
        data = json.loads(stdout)
    except json.JSONDecodeError:
        raise FnoxError("Invalid JSON from fnox") from None
    if not isinstance(data, dict):
        raise FnoxError("Invalid fnox response: expected a JSON object")
    return data


def get(
    key: str,
    *,
    profile: str | None = None,
    base64_decode: bool = False,
    env: Mapping[str, str] | None = None,
    cwd: str | Path | None = None,
    timeout: float | None = None,
) -> str:
    """Get a text secret. For binary data, decode the returned base64 string yourself."""
    args: list[str] = ["get"]
    if profile is not None:
        args.extend(["--profile", profile])
    if base64_decode:
        args.append("--base64-decode")
    args.append(key)
    result = runner.run(args, env=env, cwd=cwd, timeout=timeout)
    # fnox writes binary payloads without a delimiter, even if they end in LF.
    if base64_decode and any(c not in "\t\r\n" and unicodedata.category(c) == "Cc" for c in result.stdout):
        raise FnoxError("Expected text, got binary output from fnox")
    return result.stdout.removesuffix("\n")


def export_json(
    *,
    profile: str | None = None,
    env: Mapping[str, str] | None = None,
    cwd: str | Path | None = None,
    timeout: float | None = None,
) -> ExportData:
    """Return the fnox export document, including secrets and optional metadata."""
    args: list[str] = ["export"]
    if profile is not None:
        args.extend(["--profile", profile])
    args.extend(["--format", "json"])
    result = runner.run(args, env=env, cwd=cwd, timeout=timeout)
    data = _json_object(result.stdout)
    secrets = data.get("secrets")
    if not isinstance(secrets, dict) or not all(isinstance(value, str) for value in secrets.values()):
        raise FnoxError("Invalid fnox export: expected a mapping of secret names to strings")
    if data.get("metadata") is not None and not isinstance(data["metadata"], dict):
        raise FnoxError("Invalid fnox export metadata")
    return cast(ExportData, data)


def schema(
    *,
    timeout: float | None = None,
) -> dict[str, Any]:
    """Return the fnox JSON schema."""
    result = runner.run(["schema"], timeout=timeout)
    return _json_object(result.stdout)


def profiles(
    *,
    env: Mapping[str, str] | None = None,
    cwd: str | Path | None = None,
    timeout: float | None = None,
) -> list[str]:
    """List available profiles."""
    result = runner.run(["profiles", "--complete"], env=env, cwd=cwd, timeout=timeout)
    return result.stdout.strip().splitlines()


def providers(
    *,
    env: Mapping[str, str] | None = None,
    cwd: str | Path | None = None,
    timeout: float | None = None,
) -> list[str]:
    """List available providers."""
    result = runner.run(["provider", "list"], env=env, cwd=cwd, timeout=timeout)
    return result.stdout.strip().splitlines()


def config_files(
    *,
    env: Mapping[str, str] | None = None,
    cwd: str | Path | None = None,
    timeout: float | None = None,
) -> list[str]:
    """List config file paths."""
    result = runner.run(["config-files"], env=env, cwd=cwd, timeout=timeout)
    return result.stdout.strip().splitlines()


def lease_create(
    backend: str,
    *,
    duration: str | None = None,
    label: str | None = None,
    env: Mapping[str, str] | None = None,
    cwd: str | Path | None = None,
    timeout: float | None = None,
) -> dict[str, Any]:
    """Create a lease and return its credentials and lease details."""
    args: list[str] = ["lease", "create"]
    if duration is not None:
        args.extend(["--duration", duration])
    if label is not None:
        args.extend(["--label", label])
    args.extend(["--format", "json", backend])
    result = runner.run(args, env=env, cwd=cwd, timeout=timeout)
    return _json_object(result.stdout)


def version(
    *,
    timeout: float | None = None,
) -> str:
    """Return the fnox version string."""
    result = runner.run(["version"], timeout=timeout)
    return result.stdout.strip()
