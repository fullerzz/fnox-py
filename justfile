alias fmt := format

_default:
    @just --list

# Sync dependencies from the lockfile
setup:
    uv sync --frozen

# Run pytest test suite
test:
    uv run --frozen pytest tests

# Run ruff linter
lint:
    uv run --frozen ruff check src tests scripts

# Run mypy and ty type checkers
typecheck:
    uv run --frozen mypy src tests scripts
    uv run --frozen ty check src tests scripts

# Format Python sources
format:
    uv run --frozen ruff format src tests scripts

# Verify formatting without editing files
format-check:
    uv run --frozen ruff format --check src tests scripts

# Run python script with uv that updates version in pyproject.toml to match FNOX_VERSION.txt
_update-pyproject:
    #!/usr/bin/env -S uv run --script
    from pathlib import Path
    import re

    version = Path("FNOX_VERSION.txt").read_text().strip()
    pyproject = Path("pyproject.toml")
    updated, count = re.subn(r"(?m)^version = \".*\"$", f"version = \"{version}\"", pyproject.read_text(), count=1)
    if count != 1:
        raise ValueError("project version not found")
    pyproject.write_text(updated)

# Sync pyproject version with the bundled fnox version and refresh uv.lock
sync-version: _update-pyproject
    uv sync
