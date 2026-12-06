# JARVIS OS developer tasks. Linux/macOS/WSL2. Windows users can run the underlying commands.

PY := uv run python
PYTEST := uv run pytest
RUFF := uv run ruff

.PHONY: help setup backend frontend test test-contracts lint typecheck build clean

help:
	@echo "setup          Install Python and frontend dependencies"
	@echo "backend        Run the control plane on 127.0.0.1:8765"
	@echo "frontend       Run the Vite dev server on 127.0.0.1:5173"
	@echo "test           Run the Python test suite"
	@echo "test-contracts Run Python contract tests only"
	@echo "lint           Run Ruff"
	@echo "typecheck      Run TypeScript typecheck"
	@echo "build          Build the frontend"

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

clean:
	rm -rf frontend/dist .pytest_cache .ruff_cache
