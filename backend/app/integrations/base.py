"""The provider-neutral contract every discovery integration implements."""

from dataclasses import dataclass, field
from typing import Protocol


class IntegrationError(Exception):
    """A provider call failed. ``code`` is stable and safe to show; never provider payloads."""

    def __init__(self, code: str, *, retryable: bool = False, retry_after: float | None = None):
        super().__init__(code)
        self.code = code
        self.retryable = retryable
        self.retry_after = retry_after


@dataclass(frozen=True)
class SourceApplication:
    """An application as found in the source, normalized."""

    external_id: str
    name: str
    app_id: str | None = None
    publisher: str | None = None
    domains: tuple[str, ...] = ()
    enabled: bool = True
    assignment_required: bool | None = None


@dataclass(frozen=True)
class ApplicationSignals:
    """What the source says about an application's reach. Not evidence of usage."""

    assigned_users: int = 0
    assigned_groups: int = 0
    assignments_truncated: bool = False
    # Application (app-only) permissions granted to the application, e.g.
    # "Microsoft Graph: Mail.Read".
    application_permissions: tuple[str, ...] = field(default_factory=tuple)


class DiscoveryClient(Protocol):
    """A connected source for one organization.

    The connect and disconnect steps are interactive (OAuth) and provider-specific;
    see ``app.services.integrations``.
    """

    def validate_connection(self) -> None:
        """Raise ``IntegrationError`` unless the source can be read."""

    def list_applications(self) -> list[SourceApplication]:
        """Every application visible in the source, normalized."""

    def get_signals(self, application: SourceApplication) -> ApplicationSignals:
        """Assignments and permissions for one application (called for AI-related ones only)."""
