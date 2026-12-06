# KonaSight

AI visibility & governance for growing businesses, worldwide. Product scope and engineering rules live in
[CLAUDE.md](CLAUDE.md); architecture in [docs/architecture.md](docs/architecture.md) and the
[ADRs](docs/adr/).

**Status:** Phase 1 (AI inventory) on top of the Phase 0 foundation (authentication,
organizations, memberships, RBAC, tenant isolation with Postgres RLS, i18n, design system, tests
and CI). Administrators can record AI tools manually, starting from a built-in catalog; duplicates
are detected by name and domain; every entry keeps its discovery evidence. No discovery
integration is connected yet (Microsoft Entra is Phase 2).

## Repository layout

```
backend/         FastAPI modular monolith (Python 3.15, SQLAlchemy 2, Alembic)
frontend/        Next.js 16 App Router (Better Auth, next-intl, TanStack Query, shadcn/ui)
infrastructure/  Docker Compose for local development, Postgres role bootstrap
docs/            Architecture overview and ADRs
```

## Prerequisites

Docker, [uv](https://docs.astral.sh/uv/), Node 26 LTS (24 also works) with pnpm (`corepack enable pnpm`), GNU make.

## Local development

```bash
make setup          # creates .env (with a fresh auth secret), installs deps, starts Postgres + Mailpit, migrates
make dev-backend    # http://localhost:8000  (API docs: /api/docs)
make dev-frontend   # http://localhost:3000
make dev-worker     # Celery worker + beat (integration syncs); needs Redis from `make infra`
```

Or run everything in containers: `make up` (after `make setup` has created `.env` and migrated).

| Service           | URL                              |
| ----------------- | -------------------------------- |
| Web app           | http://localhost:3000            |
| API (via the app) | http://localhost:3000/api/v1     |
| API docs          | http://localhost:8000/api/docs   |
| Mailpit (emails)  | http://localhost:8025            |

First run: sign up at `/sign-up`, open the verification email in Mailpit, then create your
organization. Invite teammates from **Settings → Users and roles**; their invitation emails also
land in Mailpit.

## Checks

```bash
make lint    # ruff, mypy --strict, eslint, tsc
make test    # pytest (real Postgres, incl. RLS + tenant isolation) and vitest
make audit   # pip-audit, pnpm audit
```

Backend tests use the `konasight_test` database created by the Postgres init script.

## Adding a language

English is the only language at launch ([ADR 0004](docs/adr/0004-global-market.md)). To add one,
e.g. German (`de`):

1. `frontend/i18n/routing.ts` — add `"de"` to `locales`.
2. `frontend/messages/de.json` — copy `en.json` and translate. The catalog test fails until
   every key and placeholder matches English. Add `"de": "Deutsch"` under `locales` in every
   catalog.
3. `frontend/lib/server/mailer.ts` — register the catalog for auth emails.
4. `backend/app/models/enums.py` — add `DE = "de"` to `Locale`.
5. `backend/app/emails/` — add `invitation.de.txt` for each template.

No database migration is needed: locale columns only check the format. The language
selectors in onboarding, organization settings and the profile appear automatically once
there is more than one language. German URLs get a `/de/` prefix; English URLs stay unprefixed.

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
| `APP_SECRET_KEY` | backend | Derives the PKCE verifier and nonce for integration connects (`make env` generates it) |
| `REDIS_URL` | backend, worker | Celery broker |
| `ENTRA_CLIENT_ID`, `ENTRA_CLIENT_SECRET` | backend, worker | Microsoft Entra discovery; the integration shows "not set up" until both are set |

## Microsoft Entra integration

KonaSight reads enterprise applications from a customer's tenant with one multi-tenant app
registration (see [ADR 0005](docs/adr/0005-entra-integration-and-jobs.md)). To set it up:

1. In the Microsoft Entra admin center, go to **App registrations → New registration**.
   Choose *Accounts in any organizational directory (multitenant)*.
2. Add a **Web** redirect URI: `<APP_BASE_URL>/integrations/microsoft-entra/callback`
   (locally `http://localhost:3000/integrations/microsoft-entra/callback`).
3. **API permissions → Add a permission → Microsoft Graph → Application permissions →
   `Application.Read.All`.** Do not add other permissions; KonaSight requests only this one.
4. **Token configuration → Add optional claim → ID → `acct`.** KonaSight uses it to reject
   guest accounts; without it, connecting fails with "integration misconfigured".
5. **Certificates & secrets → New client secret.** Put the application (client) ID and the
   secret value in `.env` as `ENTRA_CLIENT_ID` and `ENTRA_CLIENT_SECRET`. Never commit them.
6. Restart the backend and run `make dev-worker`. In the app, open **AI discovery →
   Integrations** and connect. The administrator who connects must be able to grant
   tenant-wide admin consent for application permissions.

Status: built and tested against Microsoft's documented APIs with faked Graph responses.
It has not yet been verified against a real tenant.
