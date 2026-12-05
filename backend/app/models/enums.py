from enum import StrEnum


class MembershipRole(StrEnum):
    OWNER = "owner"
    ADMIN = "admin"
    SECURITY_MANAGER = "security_manager"
    DEPARTMENT_MANAGER = "department_manager"
    EMPLOYEE = "employee"
    AUDITOR = "auditor"


class Locale(StrEnum):
    """Supported interface languages. Adding one: a value here, a frontend message
    catalog, and an email template per language (see README, "Adding a language")."""

    EN = "en"


DEFAULT_LOCALE = Locale.EN

# Format-only check in the database, so adding a language needs no migration;
# the API validates against ``Locale``.
LOCALE_FORMAT_SQL = "'^[a-z]{2,3}(-[A-Z]{2})?$'"


def locale_path(locale: Locale, path: str) -> str:
    """URL path for ``locale``. The default locale has no prefix (``/invite/x``)."""
    return path if locale is DEFAULT_LOCALE else f"/{locale.value}{path}"


def sql_in(values: type[StrEnum]) -> str:
    """Render enum values for a CHECK constraint: ``'a', 'b'``."""
    return ", ".join(f"'{v.value}'" for v in values)


class AiToolCategory(StrEnum):
    GENERAL_ASSISTANT = "general_assistant"
    CODING_ASSISTANT = "coding_assistant"
    IMAGE_VIDEO_GENERATION = "image_video_generation"
    WRITING_PRODUCTIVITY = "writing_productivity"
    RESEARCH = "research"
    MEETING_ASSISTANT = "meeting_assistant"
    TRANSCRIPTION = "transcription"
    SAAS_AI_FEATURE = "saas_ai_feature"
    AUTOMATION_PLATFORM = "automation_platform"
    AI_AGENT = "ai_agent"
    OTHER = "other"


class AiToolType(StrEnum):
    STANDALONE = "standalone"
    EMBEDDED_FEATURE = "embedded_feature"
    INTERNAL = "internal"
    AGENT_WORKFLOW = "agent_workflow"


class ApprovalStatus(StrEnum):
    DISCOVERED = "discovered"
    NEEDS_REVIEW = "needs_review"
    APPROVED = "approved"
    APPROVED_WITH_RESTRICTIONS = "approved_with_restrictions"
    RESTRICTED = "restricted"
    BLOCKED = "blocked"


class AliasKind(StrEnum):
    NAME = "name"
    DOMAIN = "domain"


class AliasSource(StrEnum):
    TOOL = "tool"  # derived from the tool's own name or website; maintained automatically
    CATALOG = "catalog"
    MANUAL = "manual"


class DiscoverySource(StrEnum):
    MANUAL = "manual"
    MICROSOFT_ENTRA = "microsoft_entra"


class ObservationType(StrEnum):
    """What an observation proves. Each type is distinct evidence and must never be
    presented as another (e.g. an authorization is not usage)."""

    MANUAL_ENTRY = "manual_entry"
    APPLICATION_DISCOVERED = "application_discovered"
    APPLICATION_AUTHORIZED = "application_authorized"
    APPLICATION_ASSIGNED = "application_assigned"
    ACTIVITY_OBSERVED = "activity_observed"


class Confidence(StrEnum):
    """Confidence that an observation refers to the linked tool. Not a risk measure."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class IntegrationProvider(StrEnum):
    MICROSOFT_ENTRA = "microsoft_entra"


class IntegrationStatus(StrEnum):
    PENDING = "pending"  # connect flow started, not finished
    CONNECTED = "connected"
    ERROR = "error"  # connected, but the last sync failed in a way that needs attention
    DISCONNECTED = "disconnected"


class ConnectStep(StrEnum):
    """Where a pending connect flow is (see services/integrations.py)."""

    SIGN_IN = "sign_in"
    CONSENT = "consent"


class SyncTrigger(StrEnum):
    INITIAL = "initial"
    MANUAL = "manual"
    SCHEDULED = "scheduled"


class SyncStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class DiscoveredAppStatus(StrEnum):
    """How an application found by an integration relates to the inventory."""

    MATCHED = "matched"  # linked automatically by an exact name/domain/catalog match
    LINKED = "linked"  # linked by an administrator
    PENDING_REVIEW = "pending_review"  # possibly AI, needs a decision
    IGNORED = "ignored"  # an administrator decided it is not an AI tool to track


class DiscoveredAppReason(StrEnum):
    """Why an application was considered AI-related."""

    TOOL_DOMAIN = "tool_domain"
    TOOL_NAME = "tool_name"
    CATALOG_DOMAIN = "catalog_domain"
    CATALOG_NAME = "catalog_name"
    SIMILAR_NAME = "similar_name"
    AI_KEYWORD = "ai_keyword"
    AMBIGUOUS = "ambiguous"  # matched more than one inventory tool
