PYTHON ?= python3
TEST_ARGS ?=
TEST_PARTITIONS ?= 1
TEST_TIMEOUT ?= 3600
JS_FILES := webui/static/local-edit.js webui/static/app.js scripts/test_terminal_task_rows.cjs webui/static/workflow-library.js webui/static/colab.js webui/static/compute-parity.js scripts/test_compute_r32_poll.cjs scripts/test_session_controls_r38.js webui/docs/docs.js webui/docs/explorers.js webui/docs/tour.js webui/docs/character-session.js webui/static/i18n.js webui/static/translations-en.js webui/static/guide-translations-en.js webui/docs/landing.js webui/docs/hardware.js webui/docs/demo-drive.js webui/docs/demo-cases.js

.PHONY: lint typecheck test check

lint:
	@if $(PYTHON) -c 'import ruff' >/dev/null 2>&1; then $(PYTHON) -m ruff check run.py webui scripts tests; \
	elif command -v uvx >/dev/null 2>&1; then uvx ruff@0.17.8 check run.py webui scripts tests; \
	else echo 'pip install -r requirements-dev.txt' >&2; exit 1; fi
	@set -e; for file in $(JS_FILES); do node --check "$$file"; done
	@echo 'OK lint'

typecheck:
	@if $(PYTHON) -c 'import mypy' >/dev/null 2>&1; then $(PYTHON) -m mypy; \
	elif command -v uvx >/dev/null 2>&1; then uvx mypy@2.5.0; \
	else echo 'pip install -r requirements-dev.txt' >&2; exit 1; fi
	@echo 'OK typecheck'

test:
	$(PYTHON) scripts/dev/run_cpu_suite.py --partitions $(TEST_PARTITIONS) --timeout $(TEST_TIMEOUT) -- $(TEST_ARGS)
	@echo 'OK test'

# Recursive invocations preserve this order even under make -j.
check:
	@$(MAKE) lint
	@$(MAKE) typecheck
	@$(MAKE) test
	@echo 'OK check'
