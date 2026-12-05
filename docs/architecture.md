# Architecture

KonaSight is a modular monolith: one FastAPI backend, one Next.js frontend, one PostgreSQL
database. See [ADR 0001](adr/0001-modular-monolith.md).

```
Browser ──► Next.js (frontend, :3000)
              ├─ /api/auth/*  Better Auth: sign-up, sessions, 2FA, JWT + JWKS  ──► Postgres schema `auth`
              ├─ /api/v1/*    rewrite (same origin, no CORS) ─────────────────┐
              └─ pages        App Router, next-intl, TanStack Query           │
                                                                              ▼
                                         FastAPI (backend, :8000) ──► Postgres schema `public`
                                           verifies JWT via JWKS               (row-level security)
```

## Identity, tenancy and authorization

- **Identity** (credentials, sessions, MFA) is owned by Better Auth inside Next.js and stored in
  the `auth` schema under its own role. See [ADR 0002](adr/0002-auth-better-auth.md).
- **Tenancy and authorization** are owned by the backend. The browser obtains a short-lived
  (15 min) EdDSA JWT from Better Auth and sends it as a bearer token. FastAPI verifies the
  signature against the cached JWKS (refetching on an unknown `kid`, rate-limited), plus `iss`,
  `aud` and `exp`, then provisions/updates the `users` row keyed by the JWT `sub`.
- The client sends `X-Organization-Id` as a **selector only**. `get_tenant_context` loads the
  caller's membership for it and returns 404 when absent. `TenantContext` is the only source of
  `organization_id` for services; request bodies never carry it.
- Permissions are a fixed role → permission map (`backend/app/security/permissions.py`), enforced
  by `require_permission(...)` dependencies. Owner rules (only owners touch the owner role; the
  last owner cannot be demoted or removed) live in `services/members.py`.
- **Defence in depth:** Postgres row-level security on every tenant table, with the API running as
  a non-owner role. See [ADR 0003](adr/0003-tenancy-and-rls.md).

## Backend layout (`backend/app`)

| Package | Responsibility |
| --- | --- |
| `core/` | config, DB engine/session + RLS scope hook, error envelope, JSON logging, migration helpers |
| `security/` | JWT/JWKS verification, permission map, auth/tenant dependencies |
| `models/` | SQLAlchemy models (UUIDv7 keys) |
| `schemas/` | Pydantic request/response models, pagination |
| `services/` | Business logic; each service commits its own unit of work and writes audit events in the same transaction |
| `api/v1/` | Thin routers |
| `tests/` | `unit/`, `api/`, `tenancy/` (isolation, RLS, migrations) |

Errors always use `{"error": {"code", "message", "details"}}`; the frontend translates `code`.

## Frontend layout (`frontend`)

| Path | Responsibility |
| --- | --- |
| `app/[locale]/(auth)` | Centered pages: sign-in/up, verification, password reset, 2FA, onboarding, invitations |
| `app/[locale]/(app)` | Authenticated shell: overview and settings |
| `features/*` | Feature modules: data hooks (`api.ts`) and components |
| `lib/api/client.ts` | The only HTTP client: bearer token (memory only), org selector, error mapping |
| `lib/auth.ts` | Better Auth server configuration |
| `messages/<locale>.json` | All user-facing strings, incl. auth emails. English only for now; a test enforces that every catalog matches English |
| `proxy.ts` | Locale routing + optimistic (cookie-presence) auth redirect — UX only |

Query keys for tenant data start with `["org", orgId, …]`, so cached data never crosses tenants.

## Global market

KonaSight is English-first and not tailored to any country ([ADR 0004](adr/0004-global-market.md)).
The supported languages are listed once per app (`frontend/i18n/routing.ts` and the backend
`Locale` enum). The database only checks the locale format, so a new language needs no
migration. English URLs are unprefixed. The browser shows dates in the viewer's own time zone
(`BrowserTimeZone`); the server renders in UTC, and emails label their times as UTC. All data is
hosted in one EU region for every customer.

## Audit trail

`audit_logs` is append-only for the runtime role (INSERT/SELECT only). Phase 0 records
organization changes, invitations, joins, role/department changes, removals and department
changes. Login history is kept by Better Auth's `session` table; an org-scoped audit viewer and
login events come with the Phase 4 governance work.

## Deliberately deferred

| Item | When | Why |
| --- | --- | --- |
| Redis + background worker | Phase 2 (Entra sync) | Nothing in Phase 0 needs a queue; emails are sent synchronously. ARQ is in maintenance mode — choose ARQ vs. Celery then. |
| API rate limiting (FastAPI) | Before production | Better Auth already rate-limits auth endpoints. |
| Audit-log viewer | Phase 4 | No Phase 0 use case. |
| `organization_settings` table | When settings exist | `default_locale` lives on `organizations`. |
| Playwright E2E | After Phase 1 | Phase 0 flows were verified manually end-to-end. |
| Dark mode | Later | Tokens are ready; not a Phase 0 need. |
