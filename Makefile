# JARVIS OS developer tasks. Linux/macOS/WSL2. Windows users can run the underlying commands.

PY := uv run python
PYTEST := uv run pytest
RUFF := uv run ruff

.PHONY: help setup backend frontend test test-contracts lint typecheck build ci clean migrate backup wipe

help:
	@echo "setup          Install Python and frontend dependencies"
	@echo "backend        Run the control plane on 127.0.0.1:8765"
	@echo "frontend       Run the Vite dev server on 127.0.0.1:5173"
	@echo "test           Run the Python test suite"
	@echo "test-contracts Run Python contract tests only"
	@echo "lint           Run Ruff"
	@echo "typecheck      Run Python and TypeScript typechecks"
	@echo "build          Build the frontend"
	@echo "ci             Run the full local CI pipeline"
	@echo "migrate        Apply database migrations"
	@echo "backup         Back up the database (OUTPUT=path)"
	@echo "wipe           Delete local user data (CONFIRM=yes)"

setup:
	uv sync --all-packages
	cd frontend && npm install

backend:
	$(PY) -m jarvis

frontend:
	cd frontend && npm run dev

test:
	$(PYTEST) -q

test-contracts:
	$(PYTEST) tests/contract -q

lint:
	$(RUFF) check backend executor tests

typecheck:
	uv run mypy
	cd frontend && npm run typecheck

build:
	cd frontend && npm run build

ci: lint typecheck test test-contracts build

migrate:
	$(PY) -m jarvis.admin migrate

backup:
	$(PY) -m jarvis.admin backup --output $(OUTPUT)

wipe:
	$(PY) -m jarvis.admin wipe $(if $(filter yes,$(CONFIRM)),--yes,)

clean:
	rm -rf frontend/dist .pytest_cache .ruff_cache
