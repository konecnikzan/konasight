# CLAUDE.md — AI Visibility & Governance Platform

**Product name:** KonaSight
**Product category:** B2B SaaS / AI Visibility / AI Governance  
**Market:** Global, English-first (no single-country focus)  
**Data hosting:** EU region, for all customers  
**Target customers:** SMEs and mid-market companies (50–500 employees)  
**Primary users:** IT administrators, security managers, management  
**Development approach:** Modular monolith  
**Current stage:** MVP development

---

# 1. PRODUCT OVERVIEW

## 1.1 Product Vision

We are building a lightweight AI Visibility & Governance platform that helps organizations discover, understand, assess, and govern the AI tools used by their employees.

Employees increasingly use AI services independently, often without IT or management knowing:

- ChatGPT
- Claude
- Google Gemini
- Microsoft Copilot
- Perplexity
- Midjourney
- GitHub Copilot
- Notion AI
- DeepL
- AI-powered browser extensions
- AI features embedded in SaaS applications
- Other third-party AI services

This creates organizational blind spots:

- IT does not know which AI tools employees use.
- Employees may use personal accounts instead of corporate accounts.
- Confidential business information could be shared with external providers.
- Organizations lack consistent AI usage policies.
- Management cannot easily assess AI adoption and associated risks.
- There is no centralized approval process for AI tools.
- Organizations struggle to document their AI governance practices.

Our platform provides a centralized solution without requiring customers to deploy complicated enterprise security infrastructure.

## 1.2 Core Value Proposition

The platform answers five questions:

1. **Discovery:** What AI tools are employees using?
2. **Visibility:** Who uses them, how frequently, and through which accounts?
3. **Risk:** What potential security, privacy, and governance risks exist?
4. **Governance:** Which AI tools should be approved, restricted, or blocked?
5. **Accountability:** Can management understand and document how AI is being used?

Our goal is to make AI adoption visible and manageable.

## 1.3 Product Positioning

Position the product as:

**AI Visibility & Governance for Growing Businesses.**

Core message:

Discover the AI tools your employees use, understand the associated risks, and establish clear AI usage policies — all from one simple platform.

The product is not intended to replace:
- SIEM platforms.
- Enterprise DLP platforms.
- Endpoint detection and response products.
- Enterprise identity management.
- Legal compliance consultants.
- Full-scale AI runtime security platforms.

We focus on a clearly defined problem: organizational AI visibility and governance.

## 1.4 Product Principles

- Visibility before enforcement.
- Productivity before restriction.
- Risk-based governance instead of blanket blocking.
- Privacy by design.
- Simple UX over feature complexity.
- Actionable information instead of excessive technical data.
- Evidence-based assessments.
- Automation over manual administration.
- Affordable for mid-market organizations.
- Build only functionality that supports the core product.

---

# 2. TARGET MARKET AND USERS

## 2.1 Market

The product is built for a global market from the start. It is English-first and must
not be tailored to any single country.

- Sell to organizations in any country; no country-specific defaults or assumptions.
- English is the only interface language at launch. Additional languages are added
  through the i18n mechanism (§8.4) when customer demand justifies them.
- Customer data is hosted in the EU for all customers (single region). EU data
  residency is part of the value proposition worldwide. Multi-region hosting is a
  future option, not an MVP requirement.
- Regulatory content is framework-neutral, with GDPR and the EU AI Act as the first
  supported frameworks (§7).

Ideal customer profile:

- 50–500 employees.
- Uses Microsoft 365 or Google Workspace.
- Employees use generative AI.
- No dedicated AI governance department.
- Limited internal cybersecurity resources.
- Wants to understand and control AI adoption.
- Needs practical data-protection and AI governance support (e.g. GDPR, the EU AI Act or
  comparable frameworks in its jurisdiction).

The platform should also be usable by smaller companies with approximately 20–50 employees.

## 2.2 User Personas

### IT Administrator / Security Manager

Primary user.

Responsibilities:
- Connect company systems.
- Discover AI applications.
- Review AI inventory.
- Assess potential risks.
- Approve or restrict tools.
- Configure AI usage policies.
- Review security events.
- Generate reports.

### Executive / Management

Responsibilities:
- Understand AI adoption.
- Review organizational risk.
- Evaluate governance progress.
- Make approval decisions.

Needs:
- Executive dashboard.
- AI adoption statistics.
- Risk summaries.
- Department-level insights.
- Downloadable reports.

### Department Manager

Responsibilities:
- Review department AI usage.
- Request new tools.
- Recommend approved alternatives.
- Submit exceptions.

### Employee

Responsibilities:
- Follow organizational AI usage policies.
- Request permission to use restricted services.
- Understand approved alternatives.

The employee-facing experience should remain minimal.

---

# 3. PRODUCT STRUCTURE

The product consists of two interconnected pillars.

## PILLAR A — AI DISCOVERY & VISIBILITY

**Primary objective:** Discover which AI tools are being used throughout an organization and provide centralized visibility.

### 3.1 AI Discovery Engine

The discovery engine collects information from multiple sources.

All sources must feed into a unified AI inventory.

Planned discovery sources:

1. Microsoft Entra ID.
2. Google Workspace.
3. Browser extension.
4. DNS / proxy logs.
5. Okta.
6. Manual application entries.
7. Expense and SaaS inventory imports.

Only Microsoft Entra and manual entries are part of the initial MVP.

The architecture must allow additional discovery sources to be added without changing the core inventory, risk, and governance business logic.

### 3.2 Microsoft Entra Integration

Initial real discovery integration.

Use official Microsoft Graph APIs and OAuth.

Potential capabilities:
- Discover enterprise applications.
- Retrieve relevant OAuth application grants.
- Identify AI-related applications.
- Identify assigned users where supported.
- Identify application permissions.
- Track changes in connected applications.
- Synchronize application information periodically.

Requirements:
- Secure OAuth implementation.
- Minimum required permissions.
- Clear permission explanations.
- Read-only permissions wherever possible.
- Token encryption at rest.
- Token expiration handling.
- Revocation handling.
- Synchronization history.
- API rate-limit handling.
- Error reporting.
- Manual synchronization.

Important distinctions:

An application being authorized does not prove that an employee actively uses it.

Application assignment does not prove actual usage.

The platform must distinguish:
- Application discovered.
- Application authorized.
- Application assigned.
- Actual activity observed.

Never present one type of evidence as another.

### 3.3 Manual AI Tool Discovery

Administrators must be able to manually add AI services.

Fields:
- Application name.
- Provider.
- Website.
- Category.
- Description.
- Business purpose.
- Department.
- Internal owner.
- Approval status.
- Notes.

Manual records must use the same normalized inventory as integration-discovered records.

### 3.4 Unified AI Inventory

This is the central data structure of the product.

Every discovery source feeds into the same inventory.

Each AI tool should support:

- Name.
- Vendor.
- Product description.
- Category.
- Website/domain.
- Discovery source.
- First detected date.
- Last observed date.
- Associated users.
- Departments.
- Usage frequency, if supported.
- Account classification, if known.
- Approval status.
- Risk level.
- Risk score.
- Discovery confidence.
- Review status.
- Internal owner.

Supported categories:

- General AI assistants.
- AI coding assistants.
- AI image and video generation.
- AI writing and productivity.
- AI research tools.
- AI meeting assistants.
- AI transcription.
- AI-powered SaaS features.
- AI automation platforms.
- AI agents.
- Other AI applications.

Distinguish between:
- Standalone AI applications.
- AI features embedded in other SaaS products.
- Custom internal AI applications.
- AI agents and automated workflows.

### 3.5 Discovery Observations

Maintain discovery evidence separately from normalized AI tool records.

Example:

Microsoft Entra discovers an OAuth application associated with ChatGPT.

A future browser extension observes a visit to chatgpt.com.

Both observations should be linked to the same normalized AI tool.

An observation should include:
- Organization.
- Source.
- External application identifier, if available.
- Normalized AI tool.
- Observation type.
- Associated user, if available.
- Timestamp.
- Evidence metadata.
- Confidence.
- Source-specific metadata.

Never discard original discovery evidence when updating the inventory.

### 3.6 Duplicate Detection

Different integrations may discover the same application.

Implement normalization and deduplication.

Requirements:
- Normalize vendor and product names.
- Maintain application aliases.
- Maintain domain mappings.
- Associate observations with existing tools where appropriate.
- Avoid duplicate inventory entries.
- Preserve individual observations.
- Allow manual review of uncertain matches.

Do not automatically merge records when matching confidence is insufficient.

### 3.7 Usage Visibility

The platform should show usage trends only when the discovery source provides sufficient evidence.

Potential metrics:
- Number of users.
- Active users.
- Usage frequency.
- First observed usage.
- Last observed usage.
- Department distribution.
- Adoption over time.

Clearly label the source and measurement methodology.

Never fabricate usage metrics from OAuth grants or application assignments.

### 3.8 Discovery Dashboard

The discovery dashboard should display:

- Total discovered AI services.
- Newly discovered services.
- Approved services.
- Unapproved services.
- Services requiring review.
- Associated users.
- AI adoption trends, where supported.
- Discovery source status.
- Recent discovery events.

Provide filters:
- Application.
- Vendor.
- Category.
- Department.
- Risk level.
- Approval status.
- Discovery source.
- Date range.

---

## PILLAR B — AI RISK & GOVERNANCE

**Primary objective:** Help organizations understand potential AI-related risks and establish practical internal governance.

### 3.9 AI Risk Assessment Engine

Every relevant AI tool should receive a transparent risk assessment.

Use deterministic, configurable scoring.

Do not use unexplained AI-generated risk scores.

#### Risk Factors

**A. Data Sensitivity**

Evaluate potential information exposure:

- Public information.
- Internal business information.
- Confidential information.
- Personal data.
- Customer information.
- Financial information.
- Intellectual property.
- Credentials and secrets.

Important: A discovered AI service does not prove sensitive information was submitted.

Distinguish potential exposure from observed incidents.

**B. Account Type**

- Corporate account.
- Personal account.
- Unknown.

**C. Usage Intensity**

- Rare.
- Occasional.
- Frequent.
- Heavy.

Only calculate when reliable usage data exists.

**D. Organizational Approval**

- Approved.
- Approved with restrictions.
- Under review.
- Unapproved.
- Blocked.

**E. Provider Data Handling**

Track available evidence about:
- Model training usage.
- Data retention.
- Enterprise privacy controls.
- Data processing agreements.
- Data residency.
- Encryption.
- Security certifications.

Provider capabilities and account-level configurations must be distinguished.

Do not assume that consumer and enterprise accounts have identical data-handling settings.

**F. Application Permissions**

Where relevant:
- OAuth scopes.
- Access to files.
- Access to email.
- Access to calendars.
- Read/write permissions.
- Access to organizational data.

#### Risk Scoring

Initial score: 0–100.

Suggested classifications:

| Score | Classification |
|---|---|
| 0–24 | Low |
| 25–49 | Medium |
| 50–74 | High |
| 75–100 | Critical |

Requirements:
- Centralized scoring rules.
- Configurable weights.
- Explainable scoring.
- Risk factor breakdown.
- Assessment timestamps.
- Scoring engine version.
- Assessment history.
- Administrator overrides with documented reasons.
- Reassessment when evidence changes.

Missing information must not automatically result in a low-risk classification.

Keep risk severity separate from discovery confidence.

### 3.10 AI Tool Approval Management

Every AI tool should have an approval lifecycle.

Possible statuses:

- Discovered.
- Needs review.
- Approved.
- Approved with restrictions.
- Restricted.
- Blocked.

Administrators should be able to:

- Approve services.
- Restrict services.
- Block services.
- Assign owners.
- Add internal notes.
- Define usage conditions.
- Review risk assessments.
- Review discovery evidence.
- Maintain decision history.

Every important decision must generate an audit event.

### 3.11 Exception Requests

Employees or department managers may request permission to use a restricted AI service.

Request information:
- AI service.
- Business justification.
- Intended use case.
- Type of information involved.
- Department.
- Requester.
- Requested duration.

Workflow:
1. Employee submits request.
2. Administrator is notified.
3. Administrator reviews the request.
4. Administrator approves or rejects.
5. Decision is recorded.
6. Employee receives notification.

Support expiration dates and renewal requests.

### 3.12 AI Usage Policy Management

Generate and maintain internal AI acceptable-use policies.

Support:
- English.
- Additional languages through the i18n mechanism (§8.4) when needed.

Policy topics:
- Approved AI services.
- Restricted AI services.
- Confidential information.
- Personal data.
- Customer data.
- Intellectual property.
- AI-generated content.
- Human oversight.
- External AI services.
- AI agent usage.
- Employee responsibilities.
- Approval procedures.

Capabilities:
- Template-based policy generation.
- Editable policy content.
- Version history.
- Policy ownership.
- Approval and publication dates.
- Employee acknowledgments.
- Policy export.

Generated policies must be editable and must not be presented as guaranteed legal compliance.

### 3.13 Basic AI Security and Sensitive-Data Protection

Security functionality should directly support discovery and governance.

It is not a separate product module.

Initial MVP:
- Identify OAuth permission risks where available.
- Display provider security and data-handling information.
- Flag unapproved AI services.
- Generate risk alerts.
- Maintain security-related audit events.

Future functionality:
- Browser extension.
- Sensitive-data detection.
- Local prompt inspection.
- Warning before submitting sensitive information.
- Optional blocking controls.
- Configurable redaction.

Privacy requirements:
- Do not capture full prompts by default.
- Prefer local detection.
- Avoid collecting complete browsing histories.
- Minimize employee information.
- Make monitoring transparent.
- Provide configurable retention.

Do not claim comprehensive DLP when using basic pattern detection.

### 3.14 Alerts and Notifications

Initial alerts:
- Newly discovered AI tool.
- Unapproved AI service.
- High-risk service discovered.
- Significant usage increase, if measurable.
- New application with sensitive permissions.
- Exception request submitted.
- Approval status changed.
- Integration synchronization failure.
- Expiring exception.

Support:
- In-app notifications.
- Email notifications.

### 3.15 Reporting

Provide two reporting levels.

**Executive reporting:**
- Total AI services.
- Approved services.
- Unapproved services.
- High-risk services.
- Active AI users, where measurable.
- Adoption trends.
- Department distribution.
- Governance progress.
- Open exceptions.

**Detailed reporting:**
- AI inventory.
- Discovery evidence.
- Risk assessments.
- Approval history.
- Exceptions.
- Security events.
- Integration status.

Support:
- CSV exports.
- PDF exports.
- Date filters.
- Department filters.
- Risk filters.
- Approval filters.

Reports must include the date and scope of the underlying data.

---

# 4. OUT OF SCOPE FOR THE INITIAL PRODUCT

Do not implement the following as part of the initial MVP.

### Advanced AI Security
- Universal DLP engine.
- Endpoint detection.
- Universal proxy interception.
- Prompt injection detection engine.
- AI runtime security.
- Autonomous agent interception.
- Universal agent monitoring.

### AI Agent Security
- Agent inventory as a separate module.
- MCP server security platform.
- Agent execution monitoring.
- Agent tool-call interception.
- Agent runtime guardrails.
- Agent identity management.

### Advanced Compliance
- Complete regulatory compliance management (e.g. EU AI Act).
- Legal certification.
- Comprehensive AI system classification.
- Full regulatory evidence vault.
- Automated legal assessments.

These may become future product opportunities if customer demand justifies them.

Do not introduce their database schemas, services, navigation sections, or abstractions prematurely.

Keep the architecture extensible, but focus implementation on the two core pillars.

---

# 5. TECHNICAL ARCHITECTURE

## 5.1 Architecture Strategy

Use a modular monolith.

Do not introduce microservices.

Separate responsibilities into logical modules:
- Authentication.
- Organizations.
- AI inventory.
- Discovery.
- Integrations.
- Risk assessment.
- Governance.
- Policies.
- Notifications.
- Reporting.
- Audit logging.

Business logic must remain independent of provider-specific integration code.

## 5.2 Technology Stack

### Frontend
- Next.js App Router.
- React.
- TypeScript.
- Tailwind CSS.
- shadcn/ui.
- Lucide icons.
- TanStack Query where useful.
- React Hook Form.
- Zod.

### Backend
- Python 3.12+.
- FastAPI.
- Pydantic.
- SQLAlchemy 2.x.
- Alembic.

### Database
- PostgreSQL.

### Background Jobs
- Redis.
- ARQ or Celery.

### Infrastructure
- Docker.
- Docker Compose.
- EU-region hosting for all customers (single region).
- Environment-based configuration.

### Testing
- Pytest.
- Frontend component tests.
- API integration tests.
- Authorization tests.
- Tenant isolation tests.

Use the current stable, compatible package versions when setting up the project. Pin dependencies and commit lockfiles.

## 5.3 Backend Structure

Suggested structure:

    backend/
      app/
        api/
          v1/
        core/
        models/
        schemas/
        services/
        repositories/
        integrations/
          base.py
          microsoft_entra/
        workers/
        security/
        tests/
      alembic/
      requirements/

Use feature-oriented organization where appropriate.

Avoid creating unnecessary abstractions.

## 5.4 Frontend Structure

Suggested structure:

    frontend/
      app/
      components/
        ui/
        layout/
        shared/
      features/
        dashboard/
        inventory/
        discovery/
        risk/
        governance/
        policies/
        settings/
      hooks/
      lib/
      messages/
      types/
      tests/

Keep components small and reusable.

## 5.5 Database

Use PostgreSQL, SQLAlchemy and Alembic.

Use UUID primary keys for business entities.

Initial entities:

### Identity and tenancy
- organizations
- users
- memberships
- roles
- invitations
- departments
- organization_settings

### AI inventory
- ai_tools
- ai_tool_aliases
- discovery_sources
- discovery_integrations
- discovery_observations
- user_tool_associations

### Risk
- risk_assessments
- risk_factors
- risk_rules
- risk_overrides
- risk_assessment_history

### Governance
- tool_approvals
- approval_history
- exception_requests
- exception_approvals
- policy_documents
- policy_versions
- policy_acknowledgments

### Operations
- alerts
- notification_preferences
- integration_sync_runs
- integration_sync_errors
- audit_logs

Create models incrementally.

Do not create all tables in advance.

Use appropriate foreign keys, constraints, indexes and deletion behavior.

## 5.6 Multi-Tenancy

Each customer organization is an independent tenant.

Requirements:
- Every tenant-owned record must have organization_id.
- Resolve organization access through authenticated membership.
- Never trust frontend-supplied organization identifiers.
- Scope all queries to the authenticated tenant.
- Validate ownership for every resource operation.
- Scope background jobs to the correct organization.
- Scope cache keys to the organization.
- Test cross-tenant access prevention.

Consider PostgreSQL Row-Level Security as additional defense.

Application-level authorization remains mandatory.

## 5.7 Authentication and Authorization

Evaluate established authentication solutions.

Candidates:
- Better Auth.
- Clerk.
- Auth0.

Select one based on:
- Organization support.
- Session security.
- MFA.
- SSO support.
- Invitation workflows.
- Account recovery.
- Licensing.
- Data residency and data handling (EU hosting).
- Compatibility with the chosen architecture.

Do not implement custom password authentication without a strong reason.

Initial roles:
- Owner.
- Administrator.
- Security Manager.
- Department Manager.
- Employee.
- Read-only Auditor.

Enforce authorization in the backend.

## 5.8 Integration Architecture

All discovery integrations must use a consistent interface.

Conceptually:

    DiscoveryIntegration
      connect()
      validate_connection()
      sync()
      normalize()
      disconnect()

Every integration must:
- Authenticate securely.
- Retrieve supported information.
- Normalize results.
- Store discovery observations.
- Update synchronization metadata.
- Handle errors.
- Respect rate limits.
- Support retries where appropriate.

Microsoft Entra is the first implementation.

Do not implement unused integrations.

## 5.9 Background Processing

Use Redis-backed jobs for:
- Integration synchronization.
- Periodic discovery.
- Risk reassessment.
- Alert generation.
- Email notifications.
- Report generation.
- Exception expiration checks.

Requirements:
- Idempotent processing.
- Retry handling.
- Backoff.
- Job status.
- Synchronization history.
- Failure visibility.

## 5.10 API Design

Use versioned REST endpoints.

Initial API groups:

    /api/v1/auth
    /api/v1/organizations
    /api/v1/members
    /api/v1/dashboard
    /api/v1/ai-tools
    /api/v1/discovery
    /api/v1/integrations
    /api/v1/risk
    /api/v1/governance
    /api/v1/policies
    /api/v1/alerts
    /api/v1/reports

Use Pydantic schemas for requests and responses.

Centralize:
- Error handling.
- Authentication.
- Authorization.
- Pagination.
- Validation.
- API response conventions.

Do not create endpoints without a real use case.

---

# 6. SECURITY AND PRIVACY

## 6.1 Security Requirements

- HTTPS.
- Secure session handling.
- MFA support.
- RBAC.
- Strict tenant isolation.
- Rate limiting.
- Input validation.
- Secure integration credentials.
- Encryption at rest.
- Secure backups.
- Security headers.
- Dependency vulnerability scanning.
- Audit logging.

## 6.2 Secrets

- Never commit secrets.
- Use environment variables for local configuration.
- Use a secrets manager in production.
- Encrypt OAuth tokens at rest.
- Never expose integration tokens to the browser.
- Never log credentials.
- Support token rotation and revocation.

## 6.3 Privacy

The product handles organizational and potentially employee-related information.

Requirements:
- Data minimization.
- Purpose limitation.
- Configurable retention.
- Data deletion.
- Data export.
- Access control.
- Privacy by design.
- Transparent employee monitoring.
- Avoid unnecessary prompt collection.
- Avoid complete browsing-history collection.

Do not assume every form of employee monitoring is lawful merely because an organization enables it.

## 6.4 Audit Logging

Record:
- Logins.
- Invitations.
- Role changes.
- Integration connections.
- Integration disconnections.
- AI tool approvals.
- Restrictions.
- Blocking decisions.
- Risk overrides.
- Exception requests.
- Exception decisions.
- Policy changes.
- Data exports.
- Administrative actions.

Audit logs must be tenant-scoped and protected against unauthorized modification.

---

# 7. REGULATORY CONSIDERATIONS

The platform serves customers worldwide and is hosted in the EU. It is therefore itself
subject to GDPR as a processor, whatever the customer's location.

Regulatory content is **framework-neutral**:
- Core governance features (inventory, risk, approvals, policies) do not assume a
  jurisdiction.
- Regulations are modelled as named frameworks that content can reference. GDPR and
  the EU AI Act are the first frameworks; others (e.g. UK GDPR, CCPA/CPRA, NIST AI RMF,
  ISO/IEC 42001) are added when customer demand justifies them.
- Never imply a framework applies to a customer without stating its scope (e.g. the EU
  AI Act applies to AI placed on the EU market or used in the EU).

Consider:
- Applicable data-protection law (GDPR first).
- AI-specific regulation (EU AI Act first).
- Data processing responsibilities.
- Data minimization.
- Employee monitoring requirements.
- Vendor data handling.
- AI literacy.
- Transparency.
- Human oversight.

The platform supports governance and documentation.

It does not guarantee legal compliance.

Distinguish:
- Legal obligations.
- Recommended practices.
- Internal company policies.
- Optional security controls.

Regulatory content must be based on official sources and kept up to date.

---

# 8. USER EXPERIENCE AND DESIGN

## 8.1 Design Direction

Build a premium B2B SaaS dashboard.

Design inspiration:
- Linear.
- Stripe.
- Vercel.
- Modern cybersecurity SaaS platforms.

The interface should feel:
- Professional.
- Minimal.
- Modern.
- Trustworthy.
- Technical but approachable.
- Easy to use for non-experts.

Avoid:
- Excessive gradients.
- Unnecessary animations.
- Oversized cards.
- Decorative charts.
- Excessive colors.
- Complicated navigation.

## 8.2 Main Navigation

Initial navigation:

**Overview**
- Executive dashboard.
- Recent activity.
- Risk summary.

**AI Discovery**
- AI inventory.
- Discovery sources.
- Integrations.
- Usage analytics.

**Governance**
- Approval management.
- Policies.
- Exceptions.

**Reports**
- Executive reports.
- Detailed inventory exports.

**Settings**
- Organization.
- Users and roles.
- Departments.
- Integrations.
- Notifications.
- Data retention.
- Language.

Do not add future modules to the navigation.

## 8.3 Dashboard

The main dashboard should answer:

- What AI tools are being used?
- How many are approved?
- Which require review?
- Which have elevated risk?
- How is AI adoption changing?
- What actions should the administrator take?

Prioritize useful information over visual complexity.

## 8.4 Internationalization

Support:
- English (en) at launch. It is the default and the fallback.

The product must remain ready for additional languages, but must not be tailored to
any single country.

Requirements:
- Centralized translation files.
- No hardcoded user-facing strings.
- Adding a language is a translation file plus registration in one place per app
  (see README, "Adding a language"); no schema or code changes elsewhere.
- Locale-aware dates and numbers.
- Dates and times are shown in the viewer's own time zone. Server-generated content
  (emails, reports) states its time zone explicitly (UTC unless configured).
- No country-specific assumptions: time zones, currencies, date formats, legal entity
  forms, phone or address formats.
- The default language has no URL prefix; other languages use `/<locale>/…`.
- Consistent translation in frontend, emails and generated reports.
- Language selection appears only when more than one language is available.

---

# 9. DEVELOPMENT ROADMAP

Development must follow this order.

## Phase 0 — Technical Foundation

Build:
- Monorepo.
- Next.js frontend.
- FastAPI backend.
- PostgreSQL.
- Docker Compose.
- Authentication.
- Organizations and memberships.
- RBAC.
- Tenant isolation.
- Internationalization.
- Design system.
- Testing infrastructure.
- CI checks.

Exit criteria:
- Application runs locally.
- Users can access an organization.
- Roles are enforced.
- Tenant isolation is tested.
- Database migrations work.

## Phase 1 — AI Inventory

Build:
- AI tool catalog.
- Tool categories.
- Unified inventory.
- Manual tool creation.
- Discovery observations.
- Normalization.
- Duplicate detection.
- Inventory filters.
- Tool detail page.

Exit criteria:
- Administrators can create and manage AI inventory.
- Observations are stored independently.
- Multiple observations can reference one AI tool.

## Phase 2 — Microsoft Entra Integration

Build:
- OAuth connection.
- Permission explanation.
- Connection validation.
- Enterprise application discovery.
- Application normalization.
- Discovery observations.
- Synchronization jobs.
- Sync history.
- Integration health.
- Error handling.

Exit criteria:
- Customer can connect Microsoft Entra.
- Supported applications are discovered.
- Observations are stored.
- Synchronization is repeatable and safe.

## Phase 3 — Risk Engine

Build:
- Risk factors.
- Scoring rules.
- Weighted calculations.
- Risk explanations.
- Risk history.
- Risk overrides.
- Risk filters.

Exit criteria:
- Assessments are explainable.
- Missing information is handled correctly.
- Calculations have unit tests.

## Phase 4 — Governance

Build:
- Approval lifecycle.
- Approval management.
- Tool restrictions.
- Internal owners.
- Exception requests.
- Approval history.
- Audit events.
- Notifications.

Exit criteria:
- Administrators can approve and restrict tools.
- Exceptions can be requested and reviewed.
- Decisions are recorded.

## Phase 5 — Policies and Reporting

Build:
- Policy templates.
- English policy templates (additional languages via i18n).
- Policy editor.
- Version management.
- Employee acknowledgments.
- Executive reports.
- CSV exports.
- PDF exports.

Exit criteria:
- Organizations can maintain internal AI usage policies.
- Management can review governance status.

## Phase 6 — Google Workspace

Build:
- OAuth integration.
- Application discovery.
- Supported audit-event ingestion.
- Synchronization.
- Normalization.
- Integration health.

## Phase 7 — Browser Extension and Basic Protection

Build:
- Browser extension.
- Organization enrollment.
- AI domain detection.
- User association.
- Usage observations.
- Policy notifications.
- Local sensitive-data detection.
- Optional warnings.

Perform a separate technical and privacy design before implementation.

## Future Opportunities

Only consider after validating customer demand:
- DNS/proxy discovery.
- Okta integration.
- Expense imports.
- Advanced DLP.
- AI agent governance.
- MCP security.
- Regulatory evidence management (e.g. EU AI Act).

---

# 10. DEVELOPMENT STANDARDS

## General
- Production-oriented code.
- Simple solutions.
- Strong typing.
- Small focused functions.
- Clear naming.
- Separation of concerns.
- Avoid unnecessary abstractions.
- Avoid duplicated logic.

## Frontend
- TypeScript strict mode.
- Reusable components.
- Feature-oriented organization.
- Centralized API client.
- Consistent validation.
- Accessible components.
- Proper loading, error, and empty states.

## Backend
- Python type hints.
- Pydantic schemas.
- SQLAlchemy 2.x.
- Alembic migrations.
- Explicit authorization.
- Service-layer business logic.
- Structured logging.
- Centralized error handling.

## Database
- Migrations for every schema change.
- Appropriate indexes.
- Foreign keys.
- Constraints.
- Explicit deletion behavior.
- No manual production schema modifications.

## Testing

Required:
- Unit tests.
- API tests.
- Integration tests.
- Tenant isolation tests.
- Authorization tests.
- Frontend component tests where appropriate.

Never consider a feature complete merely because the UI renders.

---

# 11. RULES FOR CLAUDE CODE

Always:

1. Read CLAUDE.md before starting work.
2. Inspect the repository before modifying files.
3. Understand existing functionality.
4. Follow the established architecture.
5. Implement only the requested task.
6. Follow the development roadmap.
7. Verify external API documentation.
8. Never invent provider capabilities.
9. Never hardcode secrets.
10. Never bypass authorization.
11. Never trust frontend tenant identifiers.
12. Write tests for important business logic.
13. Run relevant tests after changes.
14. Fix errors introduced by the implementation.
15. Update documentation when necessary.
16. Keep the application functional after each development phase.

Product-specific rules:

- Do not confuse application authorization with actual usage.
- Do not assume sensitive information was submitted without evidence.
- Do not confuse risk severity with discovery confidence.
- Do not classify unknown information as safe.
- Do not claim comprehensive DLP from pattern matching.
- Do not claim automatic legal compliance.
- Do not block services without explicit organizational configuration.
- Do not collect complete browsing histories.
- Do not store raw prompts by default.
- Preserve original discovery observations.

---

# 12. DEFINITION OF DONE

A feature is complete only when:

- Functionality matches requirements.
- Architecture is respected.
- Backend authorization is enforced.
- Tenant isolation is preserved.
- Database migrations are included.
- Relevant tests pass.
- Error handling exists.
- Loading and empty states exist.
- All user-facing text is translatable; no hardcoded language, time-zone or country
  assumptions.
- No secrets are exposed.
- Documentation is updated where needed.

---

# 13. PRODUCT SUCCESS CRITERIA

The initial product should achieve:

**Discovery**
- Organizations can connect a discovery source.
- AI tools are centralized in one inventory.
- Discovery evidence is traceable.
- Discovery limitations are transparent.

**Risk**
- Risks are understandable.
- Assessments are explainable.
- Unknown information is handled correctly.

**Governance**
- Administrators can approve, restrict, and review AI tools.
- Exceptions are documented.
- Policies can be generated and maintained.

**Usability**
- Non-technical administrators can use the platform.
- Important actions are obvious.
- Reports are easy to generate.

**Security**
- Tenant isolation.
- Secure integrations.
- Minimal data collection.
- Reliable audit logging.

---

# 14. FINAL ENGINEERING PRINCIPLE

We are building one focused product with two connected pillars:

1. AI Discovery & Visibility.
2. AI Risk & Governance.

Do not turn this into a general-purpose cybersecurity platform.

The first objective is to deliver a reliable, easy-to-use solution that helps mid-market organizations understand what AI their employees use, assess potential risks, and govern AI adoption.

Build the smallest complete product that solves this problem well.

When uncertain, prioritize simplicity, security, reliability, and actual customer value.