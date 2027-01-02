.PHONY: setup database migrate trial-release stand-in-release api-types dev api web outline-worker type-worker check check-backend check-frontend format labels verify-data outlines verify-outlines radiomics train-radiomics verify-radiomics verify-runs review-mistakes cubes train-networks hospital-check verify-networks mlflow backup check-design

# Finds our code even when macOS hides .venv files (see AGENTS.md, Gotchas).
export PYTHONPATH := src

# Experiment scripts sit outside backend/, so they need its lint settings named.
PYTHON := --config pyproject.toml . ../experiments

setup: ## Install everything
	cd backend && uv sync
	cd frontend && pnpm install

# Linked worktrees share one Postgres, so they take the main checkout's password.
.env:
	@main="$$(git rev-parse --path-format=absolute --git-common-dir)/../.env"; \
	if [ -f "$$main" ]; then cp "$$main" .env; \
	else umask 077; echo "POSTGRES_PASSWORD=$$(openssl rand -hex 24)" > .env; fi

database: .env ## Start Postgres, in Docker. It keeps its records when stopped
	docker compose up --detach --wait

migrate: database ## Bring the database's tables up to date
	cd backend && uv run python -m brainseg.database.migrate

trial-release: migrate ## Use the real outline model, with a made-up type: export BRAINSEG_STAND_IN=1 first
	cd backend && uv run python -m brainseg.releases.stand_in trial

stand-in-release: migrate ## Use only made-up models: export BRAINSEG_STAND_IN=1 first, for make dev too
	cd backend && uv run python -m brainseg.releases.stand_in stand-in

dev: migrate ## Run the API, the website and both workers together
	$(MAKE) -j4 api web outline-worker type-worker

api:
	cd backend && uv run fastapi dev src/brainseg/api/main.py --port 8710 --reload-dir src

web:
	cd frontend && pnpm dev

outline-worker:
	cd backend && uv run python -m brainseg.workers.outline_worker

type-worker:
	cd backend && uv run python -m brainseg.workers.type_worker

api-types: ## Write the website's types from the API. Run it after changing what the API sends
	cd backend && uv run python -m brainseg.tools.website_types

format: ## Fix formatting and every lint problem that can be fixed automatically
	cd backend && uv run ruff check --fix $(PYTHON) && uv run ruff format $(PYTHON)
	cd frontend && pnpm lint --fix && pnpm format

check: check-backend check-frontend ## Everything that must pass before a commit

check-backend: database
	cd backend && uv run ruff format --check $(PYTHON) && uv run ruff check $(PYTHON) && uv run mypy && uv run pytest -q

check-frontend:
	cd frontend && pnpm format:check && pnpm lint && pnpm test && pnpm build

check-design: ## Check the TLA+ models of our design (needs Java; about a minute)
	cd backend && uv run python -m brainseg.tools.design_models

labels: ## Build the label table and the split from the hospitals' tables
	cd backend && uv run python -m brainseg.patients.table

verify-data: ## Check the label table, the split and that the hospital files are unchanged
	cd backend && uv run python -m brainseg.patients.verify

outlines: ## Outline the tumor for every patient (about 30 minutes; safe to stop and restart)
	cd backend && uv run python -m brainseg.outlines.draw_all

verify-outlines: ## Compare every outline with the hospital's and draw some to look at
	cd backend && uv run python -m brainseg.outlines.verify

radiomics: ## Measure every development patient's tumor
	cd backend && uv run python -m brainseg.classify.radiomics.measure

train-radiomics: ## Train the radiomics models through all five folds
	cd backend && uv run python -m brainseg.classify.radiomics.train

verify-radiomics: ## Shuffled labels must score like guessing, and a repeat must match
	cd backend && uv run python -m brainseg.classify.radiomics.verify

verify-runs: ## Recount every saved run's scores with separate code
	cd backend && uv run python -m brainseg.classify.scoring.verify_runs

review-mistakes: ## Draw the most confident mistakes, for a person to look at
	cd backend && uv run python -m brainseg.classify.scoring.mistakes

cubes: ## Cut the cube around every development patient's tumor
	cd backend && uv run python -m brainseg.classify.networks.cubes

train-networks: ## Train both networks through all five folds (many hours; safe to stop and restart)
	cd backend && uv run python -m brainseg.classify.networks.train

hospital-check: ## Train on one hospital and test on the other
	cd backend && uv run python -m brainseg.classify.networks.hospital_check

verify-networks: ## Check that each network can learn, before spending hours on it
	cd backend && uv run python -m brainseg.classify.networks.verify

mlflow: ## Browse every saved run at http://localhost:5711
	cd backend && MLFLOW_DISABLE_TELEMETRY=true uv run mlflow ui --port 5711 --backend-store-uri sqlite:///../data/mlflow/mlflow.db

backup: export TO := $(TO)
backup: ## Copy the trained models and their records to another drive: make backup TO=/Volumes/MyDrive
	cd backend && uv run python -m brainseg.tools.backup
