# ADR 0005 — Microsoft Entra discovery and background jobs

- **Status:** Accepted (2026-12-05)

## Context
Phase 2 adds the first real discovery source. KonaSight needs to read which AI applications
exist in a customer's Microsoft tenant, repeatedly and safely, without reading content and
without presenting authorization as usage. Synchronization must run outside requests.

## Decision
1. **App-only access with tenant-wide admin consent.** One multi-tenant app registration.
   The customer's administrator grants the Microsoft Graph *application* permission
   `Application.Read.All` (read-only) through the v2 admin-consent endpoint. Sync uses the
   client-credentials flow (`https://graph.microsoft.com/.default`). No delegated user
   tokens or refresh tokens are stored, so there is nothing to encrypt at rest yet; the
   client secret lives in the environment only.
2. **The tenant is verified before consent.** The admin-consent redirect is not signed, so
   its `tenant` parameter alone could link a foreign tenant. Connecting therefore starts
   with an OIDC sign-in (authorization code + PKCE, nonce). KonaSight reads `tid` from the
   ID token it receives directly from the token endpoint over TLS (OIDC Core 3.1.3.7),
   rejects personal Microsoft accounts and guests (`acct` claim), and requires the
   consent callback's `tenant` to match. A Graph call then proves the consent works. A
   tenant can feed only one organization (unique partial index).
3. **Connect state** is random, stored only as a SHA-256 hash, bound to the organization and
   the user, and expires after 15 minutes. The PKCE verifier and nonce are derived from it
   with HMAC (`APP_SECRET_KEY`), so neither is stored.
4. **Evidence, not usage.** Sync records `application_discovered`, `application_authorized`
   (application permissions) and `application_assigned` (user/group *counts*) observations.
   Observations are fingerprinted and inserted idempotently; a change adds a new observation
   and old ones are never rewritten. Sign-in activity is not read, so no usage is shown.
5. **Classification is deterministic.** Order: inventory domain alias, inventory name alias,
   catalog by domain, catalog by name, similar names, AI keyword. Only exact catalog matches
   with no similar inventory tool create a `discovered` tool; anything uncertain goes to a
   review queue. Applications that do not look AI-related are not stored.
6. **Celery 5 + Redis** for jobs. ARQ is in maintenance mode. Redis is the broker only (no
   result backend); tasks are `acks_late`, prefetch 1, and retried up to three attempts
   with backoff that honours Graph's `Retry-After`. Beat enqueues due syncs every
   15 minutes; each integration syncs every 6 hours. Cross-tenant scheduling under RLS uses
   two narrow `SECURITY DEFINER` functions instead of a privileged role.

## Consequences
- Delegated (user-consented) OAuth grants are not visible: reading them needs
  `Directory.Read.All`, a broader permission. Deferred until customers ask.
- Real-tenant verification is outstanding: the integration was built against Microsoft's
  documentation with faked Graph responses.
- Beat must run as a single instance in production.
