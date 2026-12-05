# ADR 0001 — Modular monolith with two applications

- **Status:** Accepted (2026-12-05)

## Context
KonaSight is an early-stage B2B SaaS. CLAUDE.md mandates a modular monolith and forbids premature
microservices. The stack is fixed: Next.js frontend, FastAPI backend, PostgreSQL.

## Decision
- One repository with `backend/` (FastAPI) and `frontend/` (Next.js). No Turborepo/Nx: two apps in
  two languages share nothing at build time. A root `Makefile` wraps common commands.
- One PostgreSQL database with two schemas: `auth` (Better Auth) and `public` (application).
- **Synchronous SQLAlchemy 2.x with psycopg 3.** FastAPI runs sync endpoints in its threadpool. This
  avoids async pitfalls (implicit lazy loads, session-per-task) and keeps the transaction-scoped
  RLS hook simple. Revisit only if profiling shows thread-pool saturation.
- Services commit their own unit of work explicitly; the request-scoped session is closed (and
  anything uncommitted rolled back) by the `get_db` dependency.
- Python 3.14, pinned via `uv.lock`; Node 24 with pnpm, versions pinned exactly in `package.json`
  plus `pnpm-lock.yaml`.

## Consequences
- Simple local development and deployment (two containers + Postgres).
- Module boundaries are enforced by package structure and review, not by the network.
