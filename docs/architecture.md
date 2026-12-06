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
| `catalog/` | Versioned catalog of well-known AI tools (identifying facts only: name, vendor, category, domains) |
| `api/v1/` | Thin routers |
| `tests/` | `unit/`, `api/`, `tenancy/` (isolation, RLS, migrations) |

Errors always use `{"error": {"code", "message", "details"}}`; the frontend translates `code`.

## Frontend layout (`frontend`)

| Path | Responsibility |
| --- | --- |
| `app/[locale]/(auth)` | Centered pages: sign-in/up, verification, password reset, 2FA, onboarding, invitations |
| `app/[locale]/(app)` | Authenticated shell: overview, AI inventory and settings |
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

## AI inventory (Phase 1)

The inventory is the product's central data structure (CLAUDE.md §3.4). Three tables:

- **`ai_tools`** — one normalized record per tool and organization: identity (name, vendor,
  website, category, type), governance (approval status, department, internal owner, notes) and
  `first/last_observed_at`. Tools are never deleted by the API (no DELETE grant); they are
  archived, which keeps their evidence and history.
- **`ai_tool_aliases`** — the normalized names and domains that identify a tool, unique per
  organization. The tool's own name and website domain are kept in sync automatically (`source`
  `tool`); catalog domains (`catalog`) and administrator additions (`manual`) can be removed.
  Aliases are how future discovery sources match a finding to an existing tool.
- **`discovery_observations`** — the evidence, append-only for the runtime role. Each row states
  what it proves through `observation_type` (`manual_entry`, `application_discovered`,
  `application_authorized`, `application_assigned`, `activity_observed`), with its source and
  confidence. Only `activity_observed` is evidence of use; the UI labels every other type as not
  being usage evidence, and no usage figures are shown until a source provides activity.

**Duplicate detection** (`services/matching.py`). Names are normalized (case, accents,
punctuation, `&`→`and`), vendors without legal suffixes, domains via IDNA without `www`, ports or
paths. On creation:

- an exact name or domain alias match is rejected with `409 duplicate_tool` (the existing tool is
  returned in `details.matches`);
- a similar name (containment or ≥ 0.85 similarity) returns `409 possible_duplicate`; the
  administrator can review the matches and resend with `allow_similar: true`.

Nothing is merged automatically. Merging two existing records is not implemented yet.

**Permissions.** `inventory:read`: owner, administrator, security manager, department manager,
read-only auditor. `inventory:manage`: owner, administrator, security manager. Employees have
neither.

**Dashboard.** `GET /dashboard/summary` returns counts by approval status and category and the
most recently added tools. The overview labels them as inventory counts, not measured usage.

## Microsoft Entra discovery (Phase 2)

See [ADR 0005](adr/0005-entra-integration-and-jobs.md) for the decisions.

**Modules.** `app/integrations/` holds provider code only: `base.py` (the `DiscoveryClient`
protocol, `SourceApplication`, `ApplicationSignals`, `IntegrationError`) and
`microsoft_entra/` (Graph client, OAuth sign-in, normalization). Business logic is
provider-neutral: `services/integrations.py` (connect, disconnect, sync requests,
scheduling), `services/discovery_sync.py` (classification, evidence, the sync run) and
`services/discovered_apps.py` (the review queue). Jobs live in `app/workers/`.

**Tables.** `discovery_integrations` (one per organization and provider; connect state;
status), `integration_sync_runs` (history, stats, error code, attempts) and
`discovered_applications` (AI-related source applications, their signals, classification
reason, review status and linked tool). `discovery_observations` gains a `fingerprint` for
idempotent inserts. All three tables have RLS; the runtime role cannot delete from them.

**Connect flow.** `POST /integrations/microsoft-entra/connect` returns the Microsoft
sign-in URL. Microsoft redirects to the frontend callback page, which relays the query
parameters to `POST …/callback`. After sign-in the response carries the admin-consent URL;
after consent it carries the connected integration and the first sync is queued.

**Sync.** Lists service principals, keeps AI-related ones, reads assignment counts and
application permissions for those only, records observations, and marks applications that
disappeared (`removed_at`). Failures are stored as error codes and shown on the
Integrations page; the integration status becomes `error` until a sync succeeds.

**Review queue.** `/discovery/applications` with `link`, `create-tool`, `ignore` and `reopen`
actions (view: `inventory:read`; act: `inventory:manage`). Linking or adding records the
application's evidence on the tool.

**Permissions.** `integrations:read`: owner, administrator, security manager, read-only
auditor. `integrations:manage`: owner, administrator, security manager.

## Audit trail

`audit_logs` is append-only for the runtime role (INSERT/SELECT only). Phase 0 records
organization changes, invitations, joins, role/department changes, removals and department
changes. Phase 1 adds `ai_tool.created`, `ai_tool.updated` (lists the changed fields),
`ai_tool.approval_status_changed` (from/to), `ai_tool.archived`/`restored` and
`ai_tool.alias_added`/`alias_removed`. Login history is kept by Better Auth's `session` table; an org-scoped audit viewer and
login events come with the Phase 4 governance work.

## Deliberately deferred

| Item | When | Why |
| --- | --- | --- |
| Delegated OAuth grants (user consent) | On customer demand | Needs `Directory.Read.All`; Phase 2 reads only `Application.Read.All`. |
| Sign-in activity / usage metrics from Entra | On customer demand | Needs audit-log permissions and licensing; no usage is shown without it. |
| Real-tenant verification of Entra | Before release | Built against documented APIs with faked Graph responses. |
| Email notifications for sync failures | Phase 4 | Failures are visible on the Integrations page. |
| API rate limiting (FastAPI) | Before production | Better Auth already rate-limits auth endpoints. |
| Audit-log viewer | Phase 4 | No Phase 0 use case. |
| `organization_settings` table | When settings exist | `default_locale` lives on `organizations`. |
| Playwright E2E | Phase 3 | Phase 0–2 flows are covered by API and component tests. |
| Merging duplicate tools | When needed | Entra sync never auto-creates a tool when a similar one exists; uncertain matches go to the review queue. |
| Inventory date-range filter | With usage data | `first/last_observed_at` only reflect manual entries today. |
| Dark mode | Later | Tokens are ready; not a Phase 0 need. |
