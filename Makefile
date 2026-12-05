# KonaSight developer commands. Run `make help` for the list.
SHELL := /bin/bash
COMPOSE := docker compose --env-file .env -f infrastructure/docker-compose.yml
LOAD_ENV := set -a && source ../.env && set +a

.PHONY: help setup env infra up down migrate dev-backend dev-frontend test test-backend test-frontend lint check audit

help: ## Show available commands
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-16s %s\n", $$1, $$2}'

setup: env ## First-time setup: .env, dependencies, database, migrations
	cd backend && uv sync
	cd frontend && pnpm install --frozen-lockfile
	$(MAKE) infra
	$(MAKE) migrate

env: ## Create .env from .env.example with a fresh auth secret (never overwrites)
	@if [ ! -f .env ]; then \
		cp .env.example .env; \
		SECRET="$$(openssl rand -base64 32)" perl -pi -e 's|^BETTER_AUTH_SECRET=.*|BETTER_AUTH_SECRET=$$ENV{SECRET}|' .env; \
		SECRET="$$(openssl rand -base64 32)" perl -pi -e 's|^APP_SECRET_KEY=.*|APP_SECRET_KEY=$$ENV{SECRET}|' .env; \
		echo "Created .env"; \
	fi

infra: ## Start Postgres, Redis and Mailpit
	$(COMPOSE) up -d --wait postgres redis mailpit

up: ## Run the full stack in containers
	$(COMPOSE) --profile app up --build

down: ## Stop all containers
	$(COMPOSE) --profile app down

migrate: ## Apply Better Auth (auth schema) and Alembic (public schema) migrations
	cd frontend && $(LOAD_ENV) && pnpm auth:migrate
	cd backend && uv run alembic upgrade head

dev-backend: ## Run FastAPI with reload on :8000
	cd backend && uv run uvicorn app.main:app --reload --port 8000

dev-worker: ## Run the Celery worker with its scheduler (integration syncs)
	cd backend && uv run celery -A app.workers.celery_app worker --beat --loglevel=INFO --concurrency=2

dev-frontend: ## Run Next.js on :3000
	cd frontend && $(LOAD_ENV) && pnpm dev

test: test-backend test-frontend ## Run all tests

test-backend: ## Backend: pytest against the konasight_test database
	cd backend && uv run pytest

test-frontend: ## Frontend: vitest
	cd frontend && pnpm test

lint: ## Lint and type-check both apps
	cd backend && uv run ruff check . && uv run ruff format --check . && uv run mypy app
	cd frontend && pnpm lint && pnpm typecheck

check: lint test ## Everything CI runs, except the production build

audit: ## Dependency vulnerability scan
	cd backend && uv run pip-audit
	cd frontend && pnpm audit --prod
