# Development

Use Python 3.12, GNU Make, coreutils `timeout` and Node.js. Install the runtime and development dependencies in your development environment:

```bash
python -m pip install -r requirements-webui.txt -r requirements-dev.txt
make lint
make typecheck
make test
```

The root `pyproject.toml` contains tool settings only, with no package or build metadata. For ad hoc uv commands, use `uv run --no-project --with pytest pytest ...` to retain interpreter-only behavior; uv 0.11 may otherwise create a local `.venv` and lockfile for tool-only metadata. Pytest still uses the repository root.

`PYTHON` defaults to `python3`; set `make lint typecheck PYTHON=.venv/bin/python` to select another interpreter. The lint and typecheck targets use that interpreter's installed Ruff/mypy, then fall back to `uvx ruff@0.17.8` / `uvx mypy@2.5.0`. If neither is available they print the development requirements installation command. `make check` runs lint, typecheck and test in order, including with parallel Make enabled. Each successful target ends with `OK <target>`.

The core-correctness gate in `pyproject.toml` covers `run.py`, `webui`, `scripts` and `tests` with both Ruff and mypy. Ruff selects `E4`, `E7`, `E9` and `F` for syntax, undefined names, unused imports and related correctness checks. Style-only rule families are intentionally not selected. Five legacy layout rules are ignored: `E401` permits compact imports, `E402` permits scripts to bootstrap `sys.path` before local imports, `E701` and `E702` retain intentional one-line/semicolon statements, and `E731` retains assigned lambdas. Do not run an unconfigured auto-fix across the source. Mypy uses explicit package bases and skips imported implementations. With `no_site_packages = true`, mypy checks only first-party code and treats third-party imports as opaque even when their stubs are installed. Lint also runs Node's syntax checker on the first-party JavaScript files checked by CI.

`make test` runs `scripts/dev/run_cpu_suite.py`. The sole curated CPU list is `scripts/dev/cpu-suite.txt`, also used by CI. Every entry must exist and be unique. The runner expands directories to test files and creates independent disk temporary directories under `${PYTEST_DISK_TMP_ROOT:-$HOME/agent-work/tmp/pytest}`; it rejects tmpfs roots and removes temporary state on exit. It uses `~/.local/bin/pytest-disktmp` when installed, with an internal disk-directory fallback for CI. The default is one partition with a 3600-second limit. Use `make test TEST_TIMEOUT=5400` to change the limit for each partition. When running the script directly, pass `--timeout 5400` or set `CPU_SUITE_TIMEOUT_SECONDS=5400`. The limit must be an integer of at least 60 seconds. An invalid `CPU_SUITE_TIMEOUT_SECONDS` stops the runner even when `--timeout` is supplied. Any failure or timeout fails the command. Optional browser/dependency checks can skip when their prerequisites are unavailable. This suite does not qualify GPU generation.

```bash
make test TEST_PARTITIONS=6
make test TEST_ARGS='-k config_env'
python scripts/dev/run_cpu_suite.py --partitions 6 -- -x
```

For a targeted invocation, preserve disk-backed test state:

```bash
timeout 1200 ~/.local/bin/pytest-disktmp python -m pytest -q -p no:cacheprovider tests/test_config_env.py
```

For browser tests, install `pytest playwright Pillow` in the chosen environment, install Chromium (`python -m playwright install chromium`) or put a `chromium` executable on `PATH`, then run:

```bash
PYTHONPATH=.:webui timeout 1200 ~/.local/bin/pytest-disktmp python -m pytest -q -p no:cacheprovider scripts/test_docs_browser.py tests/test_first_launch_browser.py
```

Browser fixtures start temporary servers on loopback and ephemeral ports. A missing Playwright/browser dependency may skip tests; inspect the summary before claiming browser validation. Publication checks remain separate: `python scripts/check_public_release.py` and `python scripts/build_docs.py && python scripts/check_public_release.py --root .site`.
