# Setshine developer tasks. Run `make help` for the list.
.PHONY: help setup models ui app install-app audit flow-check page-check run chat voice doctor test test-hardware lint format typecheck check benchmark audio sync-design-system clean

help:  ## Show this help
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-20s %s\n", $$1, $$2}'

setup:  ## Install Python and UI dependencies (local voice included; cloud SDKs for tests)
	uv sync --extra kokoro --extra cloud
	cd ui && npm ci --no-audit --no-fund
	$(MAKE) ui

models:  ## Download the recommended voice models (asks first, shows sizes)
	uv run python scripts/setup_models.py

ui:  ## Type-check and build the interface into src/setshine/ui/static
	cd ui && npm run build

app:  ## Build dist/Setshine.app (double-clickable; runs from this checkout)
	uv run python packaging/macos/build_app.py

install-app:  ## Build Setshine.app and copy it to ~/Applications
	uv run python packaging/macos/build_app.py --install

run:  ## Open the Setshine window
	uv run setshine

chat:  ## Text conversation in the terminal
	uv run setshine chat

voice:  ## Push-to-talk voice conversation in the terminal
	uv run setshine voice

doctor:  ## Check models, audio and permissions
	uv run setshine doctor

test:  ## Run the default test suite (no hardware, no network, no paid APIs)
	uv run pytest

test-hardware:  ## Run tests that need the real local models
	uv run pytest -m hardware tests/integration -s

lint:  ## Lint Python
	uv run ruff check src tests scripts

format:  ## Format Python
	uv run ruff format src tests scripts

typecheck:  ## Static type checks (Python and TypeScript)
	uv run pyright
	cd ui && npm run typecheck

check: lint typecheck test  ## Everything CI would run

audit:  ## Check dependencies for known vulnerabilities
	uv export --extra kokoro --extra cloud --no-dev --no-hashes --no-emit-project --format requirements-txt -q > .audit-requirements.txt
	uvx pip-audit -r .audit-requirements.txt --disable-pip --no-deps; status=$$?; rm -f .audit-requirements.txt; exit $$status
	cd ui && npm audit

flow-check:  ## Drive the real app through the full user flow (needs Ollama and the models)
	uv run python scripts/ui_flow_check.py

page-check:  ## Run the browser page script in WebKit against a test form
	uv run python scripts/browser_page_check.py

benchmark:  ## Measure local models on this Mac
	uv run python scripts/benchmark_models.py --markdown

audio:  ## Check microphone and speaker
	uv run python scripts/diagnose_audio.py --play-tone

sync-design-system:  ## Re-copy setshine-design-system into the UI
	uv run python scripts/sync_design_system.py

clean:  ## Remove build output and caches (never user data)
	rm -rf .pytest_cache .ruff_cache src/setshine/ui/static dist build
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
