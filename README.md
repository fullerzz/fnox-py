# fnox-py

[![CI](https://github.com/fullerzz/fnox-py/actions/workflows/ci.yml/badge.svg)](https://github.com/fullerzz/fnox-py/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/fnox-py)](https://pypi.org/project/fnox-py/)
[![Python](https://img.shields.io/pypi/pyversions/fnox-py)](https://pypi.org/project/fnox-py/)

`fnox-py` is a thin Python wrapper around the [`fnox`](https://github.com/jdx/fnox) secrets management tool.

It does not reimplement `fnox` behavior in Python. Instead, it:

- locates a real `fnox` binary
- builds argv for common commands
- runs the binary
- returns parsed results or typed errors

Python requirement: `>=3.12`

> [!NOTE]
> Official fnox project links:
> - GitHub repo: [**jdx/fnox**](https://github.com/jdx/fnox)
> - Fnox docs: [https://fnox.jdx.dev](https://fnox.jdx.dev/)

## Installation

### uv

```bash
uv tool install fnox-py
```

### pip

```bash
pip install fnox-py
```

### Bundled binary vs source install

Wheels bundle `fnox` for Linux (glibc), macOS and Windows on x86-64 and ARM64.

If you install from source instead of a platform wheel, `fnox-py` requires a real `fnox` executable to be available via:

- `PATH`, or
- `FNOX_PY_BINARY=/absolute/path/to/fnox`

Examples:

```bash
pip install --no-binary fnox-py fnox-py
```

```bash
FNOX_PY_BINARY=/usr/local/bin/fnox python -c "import fnox_py; print(fnox_py.version())"
```

## Binary Resolution

At runtime, `fnox-py` resolves the `fnox` binary in this order:

1. `FNOX_PY_BINARY`
2. bundled/installed locations in the current environment
3. bundled/installed fallback locations associated with the base or target install
4. user scheme script location
5. `PATH`

If `FNOX_PY_BINARY` is set but points to a missing file, `fnox-py` raises `FnoxNotFoundError`.

## Python API

```python
from fnox_py import (
    config_files,
    export_json,
    get,
    lease_create,
    profiles,
    providers,
    schema,
    version,
)

value = get("MY_SECRET")
all_values = export_json()["secrets"]
schema_doc = schema()
profile_names = profiles()
provider_names = providers()
config_paths = config_files()
lease = lease_create("vault", duration="1h", label="local-dev")
fnox_version = version()
```

### Common examples

Get a single value:

```python
from fnox_py import get

token = get("API_TOKEN")
```

Get a value from a specific profile:

```python
from fnox_py import get

token = get("API_TOKEN", profile="prod")
```

Decode base64 text. `get()` returns a string and preserves line breaks in the secret.
For binary data stored inline, fetch the encoded value and decode it directly to bytes:

```python
from base64 import b64decode

from fnox_py import get

decoded = get("TLS_CERT", base64_decode=True)
keystore = b64decode(get("KEYSTORE"), validate=True)
```

Export eligible secrets as JSON. The result preserves the upstream document, including optional `metadata`:

```python
from fnox_py import export_json

data = export_json(profile="dev")
values = data["secrets"]
```

Inspect schema, profiles, providers, and config files:

```python
from fnox_py import config_files, profiles, providers, schema

print(schema())
print(profiles())
print(providers())
print(config_files())
```

Create a lease:

```python
from fnox_py import lease_create

lease = lease_create("vault", duration="30m", label="ci-job")
```

Get the underlying `fnox` version:

```python
from fnox_py import version

print(version())
```

## CLI

The package installs the `fnox-py` console script.

### Built-in subcommands

Locate the resolved binary:

```bash
fnox-py which
```

Show the wrapper version and attempt to print the underlying `fnox` version:

```bash
fnox-py version
```

Print basic environment diagnostics:

```bash
fnox-py doctor
```

### Passthrough behavior

Any arguments other than `which`, `version`, and `doctor` are passed directly through to `fnox`.

For example:

```bash
fnox-py get MY_SECRET
fnox-py profiles
fnox-py export --format json
```

With no arguments, `fnox-py` runs `fnox` with no extra argv.

## Public API

`fnox-py` currently exports:

- `ExportData` (typed export document)
- `config_files`
- `export_json`
- `get`
- `lease_create`
- `profiles`
- `providers`
- `schema`
- `version`
- `find_fnox_bin`
- `run`
- `FnoxResult`
- `FnoxCommandError`
- `FnoxError`
- `FnoxNotFoundError`
- `FnoxTimeoutError`

## Errors

Library calls raise typed exceptions:

- `FnoxNotFoundError` when the binary cannot be found
- `FnoxCommandError` when `fnox` exits non-zero
- `FnoxTimeoutError` on subprocess timeout
- `FnoxError` as the base exception type

Command failures and result representations omit arguments and captured output. The
`cmd`, `stdout` and `stderr` attributes still contain raw data; do not log them or
lease/export responses. CLI passthrough forwards the native command’s output unchanged.

## Development

This project uses `uv`, `pytest`, `ruff`, and `mypy`.

Install dependencies:

```bash
uv sync
```

Run tests:

```bash
uv run pytest -v
```

Run a single test:

```bash
uv run pytest tests/test_api.py::test_get -q
```

Lint:

```bash
uv run ruff check src tests scripts
```

Type-check:

```bash
uv run --frozen just typecheck
```

Build distributions:

```bash
uv build
```

## Release / Platform Wheel Build

`scripts/build_platform_wheel.py` builds platform-specific wheels by:

1. building a pure Python wheel
2. downloading upstream `fnox` release binaries
3. injecting the binary into the wheel
4. rewriting wheel metadata
5. building an sdist

Build and exercise a Linux x86-64 wheel from the pinned release:

```bash
uv run --frozen python scripts/build_platform_wheel.py --platforms fnox-x86_64-unknown-linux-gnu
uv venv .smoke --python 3.14
uv pip install --python .smoke --no-index --only-binary :all: --find-links dist fnox-py
.smoke/bin/python -I tests/smoke_wheel.py
```

Use an empty `dist/` directory. The smoke test uses a temporary home, a plain provider,
two profiles and (on POSIX) a local command lease. No cloud credentials are needed.

### Maintainer workflow

- The scheduled sync updates one `sync/fnox-latest` PR. It skips a version already
  on `main` or proposed. Use **Sync upstream fnox** on `main` with a specific stable
  version to target a missed release newer than `main`; `force` recomputes the pins.
- For automatic PR checks, install a repository-scoped GitHub App with contents and
  pull requests write access. Set `FNOX_SYNC_APP_ID` as an Actions variable and
  `FNOX_SYNC_APP_PRIVATE_KEY` as an Actions secret. Without them, the default token
  may require approval for PR CI. No automatic merging is configured.
- For a manual update, run `uv run --frozen python scripts/sync_upstream.py --version X.Y.Z`
  then `uv run just sync-version`. Review the version file, archive and executable
  hashes, `pyproject.toml` and `uv.lock` together. The builder verifies both hashes.
- For an older, unpublished version, use a separate branch and add `--backfill` to
  the manual sync command. Never merge that downgrade to `main`. Verify the pins,
  test the branch and dispatch Release only on its approved `vX.Y.Z` tag. Scheduled
  sync cannot request a backfill.
- **Merging a change to `FNOX_VERSION.txt` into `main` requests publication.**
  The tag workflow dispatches Release on the new tag. A branch dispatch only builds
  and tests. Tag builds must pass installed-wheel checks on Linux, macOS and Windows
  before TestPyPI and then PyPI. Verify both indexes after publishing.
- For a wrapper-only correction, leave the binary pins unchanged, set the package
  version to `X.Y.Z.post1` (or the next post number), refresh `uv.lock` and review.
  After approval, tag the reviewed commit `vX.Y.Z.post1` and dispatch Release on that
  tag manually. Never move an existing tag or republish an existing file.
- If dispatch failed after tagging, first check the tag’s commit and both indexes.
  Dispatch Release on the original tag only when nothing uploaded. Otherwise retry
  only failed jobs using the original artifacts; if an index has a partial set,
  reconcile file hashes before continuing. Do not skip conflicting uploads.

## Notes

- `fnox-py` is intentionally small and wrapper-focused.
- For behavior, flags, and command semantics, prefer the upstream `fnox` documentation.
- If you need lower-level control, use `run()` directly and inspect `FnoxResult`.
