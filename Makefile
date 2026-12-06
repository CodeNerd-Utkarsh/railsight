.PHONY: help up down install migrate seed api worker api-types web dev test lint preview simulate load e2e

help:          ## Show targets
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-10s %s\n", $$1, $$2}'

up:            ## Start Postgres, Redis, SeaweedFS (S3), Mailpit
	docker compose up -d

down:          ## Stop local infrastructure
	docker compose down

install:       ## Install API, tools + web dependencies
	cd apps/api && uv sync
	cd tools && uv sync
	cd apps/web && pnpm install

migrate:       ## Apply DB migrations
	cd apps/api && uv run alembic upgrade head

seed:          ## Load mock master data (zones, divisions, MVIS sites, users)
	cd apps/api && uv run python -m app.seed

api:           ## Run API on :8000
	cd apps/api && uv run uvicorn app.main:app --reload --port 8000

worker:        ## Run the inspection worker (ARQ; consumes jobs queued by /complete)
	cd apps/api && uv run arq app.worker.WorkerSettings

api-types:     ## Regenerate OpenAPI document + web TypeScript types (commit both)
	cd apps/api && uv run python -m app.openapi_dump
	cd apps/web && pnpm gen:api

web:           ## Run web UI on :5173
	cd apps/web && pnpm dev

test:          ## Run all tests
	cd apps/api && uv run pytest -q
	cd tools && uv run pytest -q
	cd apps/web && pnpm test

lint:          ## Lint & typecheck
	cd apps/api && uv run ruff check . && uv run ruff format --check .
	cd apps/web && pnpm lint && pnpm typecheck

preview:       ## Render a gallery of synthetic images into .data/preview
	cd tools && uv run railsight-imagegen --out ../.data/preview

RAKE ?= lhb
simulate:      ## Send a simulated train through the ingestion API (RAKE=lhb|boxnhl, ARGS=...)
	cd tools && uv run railsight-sim --rake $(RAKE) $(ARGS)

load:          ## Load test: one rake through API + worker, checked against ground truth (RAKE=boxnhl600)
	cd tools && uv run railsight-load --rake $(or $(LOAD_RAKE),boxnhl600) $(ARGS)

e2e:           ## Playwright happy path (needs make up/api/worker running; uses local Chrome)
	cd apps/web && PW_CHANNEL=chrome pnpm e2e
