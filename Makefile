.PHONY: setup dev api web check check-backend check-frontend

# Finds our code even when macOS hides .venv files (see AGENTS.md, Gotchas).
export PYTHONPATH := src

setup: ## Install everything
	cd backend && uv sync
	cd frontend && pnpm install

dev: ## Run the API and the website together
	$(MAKE) -j2 api web

api:
	cd backend && uv run fastapi dev src/brainseg/main.py --port 8710 --reload-dir src

web:
	cd frontend && pnpm dev

check: check-backend check-frontend ## Everything that must pass before a commit

check-backend:
	cd backend && uv run ruff format --check . && uv run ruff check . && uv run mypy && uv run pytest -q

check-frontend:
	cd frontend && pnpm lint && pnpm test && pnpm build
