.PHONY: help up down install migrate seed api web dev test lint

help:          ## Show targets
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-10s %s\n", $$1, $$2}'

up:            ## Start Postgres, Redis, SeaweedFS (S3), Mailpit
	docker compose up -d

down:          ## Stop local infrastructure
	docker compose down

install:       ## Install API + web dependencies
	cd apps/api && uv sync
	cd apps/web && pnpm install

migrate:       ## Apply DB migrations
	cd apps/api && uv run alembic upgrade head

seed:          ## Load mock master data (zones, divisions, MVIS sites, users)
	cd apps/api && uv run python -m app.seed

api:           ## Run API on :8000
	cd apps/api && uv run uvicorn app.main:app --reload --port 8000

web:           ## Run web UI on :5173
	cd apps/web && pnpm dev

test:          ## Run all tests
	cd apps/api && uv run pytest -q
	cd apps/web && pnpm test

lint:          ## Lint & typecheck
	cd apps/api && uv run ruff check . && uv run ruff format --check .
	cd apps/web && pnpm lint && pnpm typecheck
