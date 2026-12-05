# ADR 0004 — Global market: English-first, EU-hosted, framework-neutral

- **Status:** Accepted (2026-12-05)
- **Supersedes:** the Slovenia/EU-first market assumptions in earlier versions of CLAUDE.md

## Context
KonaSight was specified for Slovenia first, then the EU: Slovenian and English UI, a fixed
Europe/Ljubljana time zone, EU-only regulation. The product owner decided to target a global
market instead. That change is cheapest at the end of Phase 0, before inventory, policy and
report content exist.

## Decision
1. **Languages.** English only at launch. The multi-language plumbing stays:
   - one list of supported languages per app;
   - a catalog test that holds every language to English's keys and placeholders;
   - format-only locale checks in the database;
   - language selectors that appear only when there is a choice.

   Slovenian was removed. Existing Slovenian preferences fall back to English (migration
   `3c1e9b7a4f20`).
2. **URLs.** The default language has no prefix (`/overview`). Other languages would use
   `/<locale>/…`. Old `/en/…` links redirect.
3. **Time zones.** Dates are shown in the viewer's own time zone. Server-rendered output uses
   UTC, and emails label times as UTC. Server-generated reports (Phase 5) will need an
   organization time-zone setting; it is not built yet.
4. **Hosting.** One EU region for all customers. EU data residency is part of the value
   proposition worldwide. Multi-region hosting is a future option.
5. **Regulation.** Core governance features are jurisdiction-neutral. Regulations are named
   frameworks that content references, with their scope stated. GDPR and the EU AI Act come
   first; others (e.g. UK GDPR, CCPA/CPRA, NIST AI RMF, ISO/IEC 42001) are added on demand.

## Consequences
- Adding a language takes five small steps (README, "Adding a language") and no migration.
- Content must avoid country-specific assumptions: legal entity forms, currencies, phone and
  address formats, date formats.
- Customers outside the EU may need cross-border transfer documentation from us (we are their
  processor in the EU). Sales and legal should prepare it; it is not a product feature.
