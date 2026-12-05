# ADR 0002 — Authentication with Better Auth; authorization in FastAPI

- **Status:** Accepted (2026-12-05)

## Context
CLAUDE.md §5.7 asks to evaluate Better Auth, Clerk and Auth0 and forbids custom password
authentication. The product is EU-first and handles governance data, so data residency and
processor count matter. Authorization must be enforced in the backend.

## Decision
- **Better Auth** (MIT, self-hosted) runs inside Next.js at `/api/auth/*`. It stores users,
  credentials, sessions, 2FA and signing keys in our own Postgres (`auth` schema, role
  `konasight_auth`), so no additional data processor is involved.
- Enabled: email + password (min. 12 chars) with mandatory email verification, password reset,
  TOTP two-factor with backup codes, built-in rate limiting, optional Microsoft/Google sign-in
  (only when credentials are configured), UUID ids.
- **JWT plugin:** 15-minute EdDSA (Ed25519) tokens with minimal claims (`sub`, `email`,
  `emailVerified`, `name`), issuer/audience = `BETTER_AUTH_URL`. JWKS at `/api/auth/jwks`.
- **Better Auth's organization plugin is not used.** Organizations, memberships, invitations and
  RBAC belong to FastAPI so authorization has a single owner.
- The backend verifies tokens itself (PyJWT): algorithm allow-list, required claims, cached JWKS
  with refetch on unknown `kid` (rate-limited to protect against forged-`kid` floods).
- The JWT is kept in browser memory only and requested from `/api/auth/token`; the session cookie
  stays httpOnly.

## Alternatives
- **Clerk:** best DX, but a US-hosted processor without clear EU residency.
- **Auth0 (EU tenant):** strong features, but B2B/enterprise SSO features sit on higher tiers, cost
  grows per user, and it adds a processor.

> **Update (2026-12-05):** the market is now global ([ADR 0004](0004-global-market.md)), but all
> data stays in one EU region. Self-hosting identity in our own EU database remains the deciding
> factor.

## Consequences
- We operate and patch the auth layer ourselves (dependency updates via Dependabot).
- Two runtimes access Postgres, each with its own least-privilege role and schema.
- The Better Auth CLI cannot load modules that import `server-only` or `@/` aliases, so
  `lib/auth.ts` and its imports use relative paths and are server-only by convention.
- SSO (SAML/OIDC per customer) can be added later with Better Auth's SSO plugin.
