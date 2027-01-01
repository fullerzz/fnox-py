# AGENTS.md

Guidance for coding agents working in `fnox-py`.

## Scope
- `fnox-py` is a thin Python wrapper around the `fnox` binary.
- Do not reimplement `fnox` behavior in Python; construct argv, invoke the binary, and translate results.
- Prefer small, typed, test-backed changes that preserve the current module boundaries.

## Repository Layout
- `src/fnox_py/`: library code.
- `tests/`: pytest suite.
- `scripts/build_platform_wheel.py`: release helper that builds a pure wheel, injects upstream binaries, and emits platform wheels plus a PAX-compatible sdist.
- `scripts/sync_upstream.py`: upstream version/hash sync helper (including guarded `--backfill`).
- `scripts/release_version.py`: checks version pins, lockfile, hash manifest entry, and release tag. The wheel builder verifies archive and binary hashes.
- `pyproject.toml`: package metadata plus Ruff, mypy, ty, and Pyright configuration.
- `.pre-commit-config.yaml`: local hook definitions.
- `.github/workflows/ci.yml`: canonical CI commands.
- `.github/workflows/release.yml`: release pipeline and artifact publishing flow.
- `.github/workflows/sync-upstream.yml`: rolling upstream sync PR workflow.
- `.github/workflows/automated-tags.yml`: creates release tags from `main` version bumps and dispatches Release.

## Agent Rules Files
- No `.cursor/rules/` directory was found.
- No `.cursorrules` file was found.
- No `.github/copilot-instructions.md` file was found.
- Treat this file as the canonical repo guidance unless those rule files are added later.

## Baseline Facts
- Package manager and task runner: `uv`; `just` provides project recipes.
- Build backend: `uv_build` (see `pyproject.toml` for the supported range).
- Python requirement: `>=3.12`; local version pin in `.python-version`: `3.14`; Ruff target: `py313`.
- Source layout is `src/`; import the package as `fnox_py`; console entry point is `fnox-py`.
- Runtime behavior depends on finding a real `fnox` binary or the `FNOX_PY_BINARY` override.

## Setup Commands
Run from the repo root.

```bash
uv sync --frozen
uv run --frozen just lint format-check typecheck test
```

- Use `--frozen` for CI parity. Use `uv sync` without it only when refreshing the lockfile; review the diff for unrelated changes.

## Test Commands
Primary suite:

```bash
uv run --frozen pytest -v
uv run --frozen just test
```

Useful focused runs:

```bash
uv run --frozen pytest tests/test_api.py -v
uv run --frozen pytest tests/test_api.py::test_get -q
uv run --frozen pytest tests/test_runner.py -v
uv run --frozen pytest -k version -v
uv run --frozen pytest --maxfail=1 -x
```

- Prefer a single test or single file while iterating, then run the relevant broader suite.
- Tests are mostly isolated unit tests built with `pytest`, `monkeypatch`, `capsys`, and `unittest.mock.patch`.
- Reuse helpers from `tests/conftest.py` such as `write_fake_script()` and `make_result()`.

## Lint, Format, and Type Check

```bash
uv run --frozen ruff check src tests scripts
uv run --frozen ruff check --fix src tests scripts
uv run --frozen ruff format src tests scripts
uv run --frozen ruff format --check src tests scripts
uv run --frozen mypy src tests scripts
uv run --frozen ty check src tests scripts
uv run --frozen just typecheck
uv run --frozen prek run --all-files
```

- CI and Release run pytest, Ruff lint and format checks, mypy, and ty. Keep lint and type checks scoped to `src tests scripts`.
- Changes to `main` require an up-to-date PR with all four Python jobs (3.12–3.15) passing. The 3.14 job also exercises the installed Linux wheel.
- Pre-commit hooks cover YAML validation, EOF/trailing-whitespace fixes, `uv-lock`, Ruff, and gitleaks.

## Build and Smoke Commands

```bash
uv run --frozen python scripts/release_version.py
uv run --frozen python scripts/build_platform_wheel.py --output dist/
uv run --frozen fnox-py which
uv run --frozen fnox-py version
uv run --frozen fnox-py doctor
```

- Start with an empty `dist/`. The builder uses `FNOX_VERSION.txt` and `FNOX_HASHES.json`. Plain `uv build` produces a wheel without the bundled executable; do not publish it.
- For the Linux x86-64 CI check, use this instead of the full build. Start with a fresh `.smoke` environment:

```bash
uv run --frozen python scripts/build_platform_wheel.py --platforms fnox-x86_64-unknown-linux-gnu
uv venv .smoke --python 3.14
uv pip install --python .smoke --no-index --only-binary :all: --find-links dist fnox-py
.smoke/bin/python -I tests/smoke_wheel.py
```

- The release workflow builds all platform wheels plus the sdist, then smoke-tests installed wheels on Linux, macOS, and Windows before publishing.
- Source distributions must use PAX/POSIX tar headers (`uv_build` 0.14); `tests/test_build_platform_wheel.py::test_sdist_uses_posix_headers` checks this directly.
- Branch dispatches rehearse the build and smoke tests without publishing. An approved matching `v` tag dispatch publishes to TestPyPI, then PyPI, then creates a GitHub release with `--latest=false`.

## Upstream Sync and Release

- Scheduled and manual `Sync upstream fnox` runs on `main` update one rolling `sync/fnox-latest` PR. It skips current or already-proposed versions; `version` targets a specific stable release and `force` recomputes. Configure the GitHub App with contents/PR write via Actions variable `FNOX_SYNC_APP_ID` and secret `FNOX_SYNC_APP_PRIVATE_KEY`; no auto-merge is configured.
- Manual sync: `uv run --frozen python scripts/sync_upstream.py --version X.Y.Z` then `uv run --frozen just sync-version`. Review `FNOX_VERSION.txt`, `FNOX_HASHES.json`, `pyproject.toml`, and `uv.lock` together.
- Backfills require an explicit older `--version` with `--backfill` on a separate branch; the script refuses downgrades without it, and scheduled sync cannot request one. Never merge a downgrade to `main`; test the branch and dispatch Release only on its approved `vX.Y.Z` tag.
- Merging a `FNOX_VERSION.txt` change to `main` requests publication: `automated-tags.yml` creates the tag if missing and dispatches Release only for a newly created tag. For wrapper-only fixes use a reviewed `.postN` package version and matching tag, leaving binary pins untouched.
- `release-failures.yml` opens a GitHub issue mentioning the owner on failure or timeout of sync, tagging, or Release. Repeat failures add run links to the same open issue per workflow. Verify the tag, both indexes, and GitHub Release before retrying; follow the [recovery steps](README.md#maintainer-workflow). Never move a tag or republish existing files. Close the alert after verifying recovery.

## Architecture Expectations
- Keep the wrapper thin and focused on subprocess orchestration.
- Preserve the current split: `binary.py` for discovery, `runner.py` for subprocess execution, `api.py` for convenience wrappers, `errors.py` for typed exceptions, and `cli.py` for the CLI surface.
- Prefer small functions over new abstraction layers; update `src/fnox_py/__init__.py` deliberately if the public API changes.

## Code Style

### Formatting
- Follow Ruff formatting from `pyproject.toml`.
- Use 4-space indentation and double quotes.
- Keep lines readable; configured line length is `120` and `E501` is ignored, so use judgment instead of packing lines aggressively.
- Let Ruff manage import sorting and trailing commas; default to ASCII unless the file already needs Unicode.

### Imports
- Keep `from __future__ import annotations` first when used; most modules do this.
- Order imports as standard library, third-party, then first-party.
- Prefer `collections.abc` imports such as `Mapping` and `Sequence`; use relative imports inside `src/fnox_py/` and absolute imports from `fnox_py` in tests.
- Avoid unused imports; Ruff enforces this.

### Typing
- Add type hints to new functions, methods, fixtures, and module-level values.
- Prefer built-in generics like `list[str]` and `dict[str, Any]`; prefer `Path` or `str | Path` for filesystem parameters.
- Keep public return types explicit.
- Use `TypedDict` for structured dict-like data when appropriate; the wheel builder already follows this pattern.
- Mypy is strict: `disallow_untyped_defs`, `disallow_any_generics`, `warn_return_any`, and `no_implicit_reexport` are enabled.
- If you must ignore a type error, use a precise code; `ignore-without-code` is enabled.
- Pyright is optional for editor use; CI enforces mypy and ty.

### Naming
- Use `snake_case` for modules, functions, variables, and fixtures.
- Use `PascalCase` for exceptions and dataclasses like `FnoxCommandError` and `FnoxResult`; use `UPPER_SNAKE_CASE` for constants like `PLATFORM_MAP`, `VERSION_FILE`, and `HASHES_FILE`.
- Prefix private helpers with `_`.
- Name tests `test_*` and keep names behavior-oriented.

### Error Handling
- Raise repo-specific exceptions from `src/fnox_py/errors.py`.
- Preserve subprocess context; `FnoxCommandError` stores `returncode`, `stdout`, `stderr`, and `cmd`.
- Convert timeout and missing-binary failures into `FnoxTimeoutError` and `FnoxNotFoundError`.
- Do not swallow exceptions silently; avoid broad `except Exception` unless you immediately re-raise a more specific domain error.
- Use `check=False` only when callers intentionally need a non-zero result object.
- In CLI code, print user-facing failures to stderr and exit non-zero.
- Treat `FnoxResult` and `FnoxCommandError` attributes (`cmd`, `stdout`, `stderr`) as sensitive. Default `str`/`repr` omit arguments and output, and CLI failures print only the error, not raw captured output; never log raw results, lease/export responses, or secrets. CLI passthrough forwards native output unchanged.

### Paths, Processes, and Output
- Prefer `pathlib.Path` over manual path-string manipulation.
- Match `runner.py`: use `subprocess.run(..., check=False)` and raise typed errors yourself.
- Keep platform-aware logic explicit and local rather than spreading conditionals across modules.
- Be careful with environment merging; `runner.run()` only merges onto `os.environ` when an override mapping is supplied.
- Avoid process-global state changes except at clear boundaries like `run_passthrough()`.
- Avoid `print()` in library code; `print()` is acceptable in CLI code and scripts when intentional, usually with targeted `# noqa: T201`.

### Security and Lint-Sensitive Patterns
- Ruff enables bugbear, bandit, pathlib, pytest-style, performance, simplify, and logging rules.
- Existing code uses targeted `# noqa` comments for justified subprocess and `print()` calls; keep suppressions narrow and documented by context.
- Avoid shelling out unless the wrapper or release script genuinely needs it.

### Comments and Docstrings
- Keep comments sparse and useful.
- Add docstrings for public functions and fixtures when they clarify behavior.
- Do not add narration comments for obvious code; add targeted comments only around tricky subprocess, packaging, or platform-specific logic.

## Testing Conventions
- Extend the existing pytest style instead of inventing a new harness.
- Prefer isolated unit tests with fake shell scripts and patched binary discovery over real external dependencies.
- Assert exact argv lists when testing command construction.
- When adding exceptions or result objects, test both behavior and stored attributes.
- Test that result and command-error representations hide sensitive arguments and captured output.
- For CLI behavior, assert stdout, stderr, and exit codes explicitly.

## Change Checklist
- Add or update focused tests.
- Run at least the most relevant single test or test file.
- Run `uv run --frozen ruff check src tests scripts` and `uv run --frozen ruff format --check src tests scripts` after code changes.
- Run `uv run --frozen mypy src tests scripts` and `uv run --frozen ty check src tests scripts` when typing may be affected.
- Update `src/fnox_py/__init__.py` if you changed the public surface.
- If packaging changes, review `scripts/build_platform_wheel.py`, `scripts/release_version.py`, and the release/tag/sync workflows together.
