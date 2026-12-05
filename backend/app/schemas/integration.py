import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import Field

from app.models.enums import (
    AiToolCategory,
    DiscoveredAppReason,
    DiscoveredAppStatus,
    IntegrationProvider,
    SyncStatus,
    SyncTrigger,
)
from app.schemas.common import Schema
from app.schemas.member import MemberUserRead

ConnectionStatus = Literal["not_connected", "pending", "connected", "error", "disconnected"]


class SyncRunRead(Schema):
    id: uuid.UUID
    trigger: SyncTrigger
    status: SyncStatus
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    stats: dict[str, int]
    error_code: str | None
    requested_by: MemberUserRead | None


class IntegrationRead(Schema):
    provider: IntegrationProvider
    # False when this server has no app registration configured.
    configured: bool
    status: ConnectionStatus
    tenant_id: str | None
    connected_at: datetime | None
    connected_by: MemberUserRead | None
    last_sync_at: datetime | None
    last_success_at: datetime | None
    last_error_code: str | None
    latest_run: SyncRunRead | None
    # What the integration is allowed to read, shown before connecting.
    permissions: list[str]


class ConnectStartRead(Schema):
    url: str


class ConnectCallback(Schema):
    """The query parameters Microsoft returned to the callback page, passed through."""

    state: str = Field(min_length=16, max_length=200)
    code: str | None = Field(default=None, max_length=4000)
    tenant: str | None = Field(default=None, max_length=100)
    admin_consent: str | None = Field(default=None, max_length=10)
    error: str | None = Field(default=None, max_length=200)


class ConnectCallbackRead(Schema):
    next_url: str | None = None
    integration: IntegrationRead | None = None


class ToolRef(Schema):
    id: uuid.UUID
    name: str
    archived: bool = False


class CatalogRef(Schema):
    key: str
    name: str
    vendor: str
    category: AiToolCategory


class DiscoveredApplicationRead(Schema):
    id: uuid.UUID
    provider: IntegrationProvider
    name: str
    publisher: str | None
    app_id: str | None
    domains: list[str]
    reason: DiscoveredAppReason
    status: DiscoveredAppStatus
    tool: ToolRef | None
    suggested_tools: list[ToolRef]
    suggested_catalog: list[CatalogRef]
    signals: dict[str, Any]
    first_seen_at: datetime
    last_seen_at: datetime
    removed_at: datetime | None
    resolved_at: datetime | None


class LinkRequest(Schema):
    ai_tool_id: uuid.UUID


class CreateToolRequest(Schema):
    allow_similar: bool = False
