"""Discovery integrations, their sync runs and the applications they find."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.ai_tool import AiTool
from app.models.base import Base, CreatedAtMixin, TenantMixin, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import (
    ConnectStep,
    DiscoveredAppReason,
    DiscoveredAppStatus,
    IntegrationProvider,
    IntegrationStatus,
    SyncStatus,
    SyncTrigger,
    sql_in,
)
from app.models.user import User


class DiscoveryIntegration(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    """One connection from an organization to an external discovery source.

    Holds no customer credentials: Microsoft Entra uses app-only tokens issued to
    KonaSight's own app registration for the consented tenant.
    """

    __tablename__ = "discovery_integrations"
    __table_args__ = (
        UniqueConstraint("organization_id", "provider"),
        CheckConstraint(f"provider IN ({sql_in(IntegrationProvider)})", name="provider"),
        CheckConstraint(f"status IN ({sql_in(IntegrationStatus)})", name="status"),
        CheckConstraint(
            f"pending_step IS NULL OR pending_step IN ({sql_in(ConnectStep)})", name="pending_step"
        ),
        # One external tenant feeds at most one KonaSight organization.
        Index(
            "uq_discovery_integrations_active_tenant",
            "provider",
            "external_tenant_id",
            unique=True,
            postgresql_where=text("status IN ('connected', 'error')"),
        ),
    )

    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    # Verified tenant ID (from the signed-in administrator's ID token).
    external_tenant_id: Mapped[str | None] = mapped_column(String(64))

    # Pending connect flow. The state itself is never stored, only its hash.
    pending_step: Mapped[str | None] = mapped_column(String(16))
    pending_state_hash: Mapped[str | None] = mapped_column(String(64))
    pending_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    pending_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    connected_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    connected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    disconnected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error_code: Mapped[str | None] = mapped_column(String(64))

    connected_by: Mapped[User | None] = relationship(
        lazy="joined", foreign_keys=[connected_by_user_id]
    )


class IntegrationSyncRun(UUIDPrimaryKeyMixin, TenantMixin, CreatedAtMixin, Base):
    __tablename__ = "integration_sync_runs"
    __table_args__ = (
        CheckConstraint(f"trigger IN ({sql_in(SyncTrigger)})", name="trigger"),
        CheckConstraint(f"status IN ({sql_in(SyncStatus)})", name="status"),
        Index("ix_integration_sync_runs_org_integration", "organization_id", "integration_id"),
    )

    integration_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("discovery_integrations.id", ondelete="CASCADE"), nullable=False
    )
    trigger: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    requested_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Counters only, e.g. {"applications_scanned": 412, "ai_applications": 5}.
    stats: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    # A stable code for the UI; never raw provider responses or secrets.
    error_code: Mapped[str | None] = mapped_column(String(64))
    attempts: Mapped[int] = mapped_column(nullable=False, default=0)

    requested_by: Mapped[User | None] = relationship(lazy="joined")


class DiscoveredApplication(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    """An AI-related application found by an integration, and its link to the inventory.

    Applications that are not AI-related are not stored (data minimization).
    """

    __tablename__ = "discovered_applications"
    __table_args__ = (
        UniqueConstraint("integration_id", "external_id"),
        CheckConstraint(f"status IN ({sql_in(DiscoveredAppStatus)})", name="status"),
        CheckConstraint(f"reason IN ({sql_in(DiscoveredAppReason)})", name="reason"),
        Index("ix_discovered_applications_org_status", "organization_id", "status"),
    )

    integration_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("discovery_integrations.id", ondelete="CASCADE"), nullable=False
    )
    external_id: Mapped[str] = mapped_column(String(255), nullable=False)
    app_id: Mapped[str | None] = mapped_column(String(255))
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    publisher: Mapped[str | None] = mapped_column(String(300))
    domains: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    reason: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    # Matching hints for the reviewer (tool ids / catalog key); not a link.
    suggestions: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    # Latest provider-neutral signals: assignments, application permissions.
    signals: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    ai_tool_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("ai_tools.id"), index=True)
    resolved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # Set when a sync no longer finds the application in the source.
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    ai_tool: Mapped[AiTool | None] = relationship(lazy="joined")
