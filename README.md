# KonaSight

AI visibility & governance for growing businesses. Product scope and engineering rules live in
[CLAUDE.md](CLAUDE.md); architecture in [docs/architecture.md](docs/architecture.md) and the
[ADRs](docs/adr/).

**Status:** Phase 0 (technical foundation) — authentication, organizations, memberships, RBAC,
tenant isolation (application + Postgres RLS), i18n (en/sl), design system, tests and CI.

## Repository layout

```
backend/         FastAPI modular monolith (Python 3.14, SQLAlchemy 2, Alembic)
frontend/        Next.js 16 App Router (Better Auth, next-intl, TanStack Query, shadcn/ui)
infrastructure/  Docker Compose for local development, Postgres role bootstrap
docs/            Architecture overview and ADRs
```

## Prerequisites

Docker, [uv](https://docs.astral.sh/uv/), Node 24 with pnpm (`corepack enable pnpm`), GNU make.

## Local development

```bash
make setup          # creates .env (with a fresh auth secret), installs deps, starts Postgres + Mailpit, migrates
make dev-backend    # http://localhost:8000  (API docs: /api/docs)
make dev-frontend   # http://localhost:3000
```

Or run everything in containers: `make up` (after `make setup` has created `.env` and migrated).

| Service           | URL                              |
| ----------------- | -------------------------------- |
| Web app           | http://localhost:3000            |
| API (via the app) | http://localhost:3000/api/v1     |
| API docs          | http://localhost:8000/api/docs   |
| Mailpit (emails)  | http://localhost:8025            |

First run: sign up at `/en/sign-up`, open the verification email in Mailpit, then create your
organization. Invite teammates from **Settings → Users and roles**; their invitation emails also
land in Mailpit.

## Checks

```bash
make lint    # ruff, mypy --strict, eslint, tsc
make test    # pytest (real Postgres, incl. RLS + tenant isolation) and vitest
make audit   # pip-audit, pnpm audit
```

Backend tests use the `konasight_test` database created by the Postgres init script.

## Configuration

All configuration is environment-based; see [.env.example](.env.example). Never commit `.env`.

| Variable | Used by | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | backend | Runtime role `konasight_app` (RLS enforced) |
| `MIGRATION_DATABASE_URL` | backend (Alembic) | Schema owner `konasight_migrator` |
| `AUTH_JWKS_URL`, `AUTH_JWT_ISSUER`, `AUTH_JWT_AUDIENCE` | backend | Better Auth JWT verification |
| `APP_BASE_URL` | backend | Links in invitation emails |
| `SMTP_*`, `EMAIL_FROM` | both | Outgoing email |
| `BETTER_AUTH_URL`, `BETTER_AUTH_SECRET` | frontend | Better Auth base URL (also JWT issuer/audience) and secret |
| `AUTH_DATABASE_URL` | frontend | Role `konasight_auth`, owner of the `auth` schema only |
| `BACKEND_INTERNAL_URL` | frontend | Target of the `/api/v1/*` rewrite |
| `MICROSOFT_*`, `GOOGLE_*` | frontend | Optional social sign-in; enabled only when set |
