# Autonomous HR Assistant — developer shortcuts
# (Cross-platform: works with GNU make on Linux/macOS and via Git Bash on Windows.)

.PHONY: help up up-llm down logs build seed test lint fmt dev-backend dev-install

help:                ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN{FS=":.*?## "}{printf "  \033[36m%-14s\033[0m %s\n",$$1,$$2}'

up:                  ## Start the stack (DB + backend + frontend), API LLM mode
	docker compose up -d --build

up-llm:              ## Start the stack INCLUDING a local Ollama LLM container
	docker compose --profile local-llm up -d --build

down:                ## Stop and remove the stack
	docker compose down

logs:                ## Tail logs from all services
	docker compose logs -f

build:               ## Rebuild images
	docker compose build

seed:                ## Force a re-seed of the database
	docker compose exec backend python -m app.seed.seed_data --force

migrate:             ## Apply database migrations (Alembic) to the latest revision
	docker compose exec backend alembic upgrade head

migration:           ## Autogenerate a new migration: make migration m="add table x"
	cd backend && alembic revision --autogenerate -m "$(m)"

test:                ## Run the backend test suite
	cd backend && python -m pytest -q

lint:                ## Lint the backend with ruff
	cd backend && python -m ruff check .

fmt:                 ## Auto-format the backend with ruff
	cd backend && python -m ruff format .

dev-install:         ## Install backend deps into the current environment
	cd backend && python -m pip install -r requirements.txt

dev-backend:         ## Run the backend locally (needs a reachable Postgres)
	cd backend && uvicorn app.main:app --reload --port 8000
