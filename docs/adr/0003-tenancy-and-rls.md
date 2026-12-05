# ADR 0003 — Tenant isolation: application scoping plus Postgres row-level security

- **Status:** Accepted (2026-12-05)

## Context
Every customer organization is a tenant (CLAUDE.md §5.6). Cross-tenant leakage would be the most
damaging defect this product could have. CLAUDE.md requires application-level scoping and suggests
RLS as additional defence. Retrofitting RLS later is expensive.

## Decision
1. **Application layer (mandatory).** Tenant resolution happens once per request in
   `get_tenant_context`: the `X-Organization-Id` header only *selects*; access requires a
   membership, otherwise 404 (indistinguishable from a non-existent org). Services take
   `TenantContext` and filter every query by `ctx.organization_id`; referenced ids (e.g. a
   department on a member) are re-validated against the tenant.
2. **Database layer (defence in depth).**
   - Roles: `konasight_migrator` owns the schema (Alembic only); `konasight_app` is the runtime
     role — not an owner, no `BYPASSRLS`; `konasight_auth` owns only the `auth` schema.
   - Each transaction sets `app.current_org_id` / `app.current_user_id` via
     `set_config(..., is_local => true)` from a SQLAlchemy `after_begin` hook, so the scope
     survives commits within a request.
   - Policy `tenant_isolation` on every tenant table: rows visible and writable only when
     `organization_id` matches the current org. `memberships` additionally has a SELECT-only
     policy exposing the caller's own memberships (to list their organizations).
   - Invitation acceptance must find a tenant before any scope exists: a narrow
     `SECURITY DEFINER` function returns only the organization id for an exact token-hash match.
   - `audit_logs`: the runtime role has INSERT and SELECT only — append-only by construction.
3. **Roles are a fixed enum** (`owner`, `admin`, `security_manager`, `department_manager`,
   `employee`, `auditor`) with a code-level permission map, stored as a check-constrained column.
   This deviates from the `roles` table listed in CLAUDE.md §5.5; a table is introduced only if
   customers need custom roles.

## Consequences
- A missing `WHERE organization_id = …` in future code returns nothing instead of leaking data.
- Tests cover both layers: API-level cross-tenant attempts and raw SQL under the runtime role.
- New tenant tables must call `enable_tenant_rls()` and `grant_app()` in their migration and
  include an index led by `organization_id`.
- Background jobs (Phase 2) must set the same scope before touching tenant data.
