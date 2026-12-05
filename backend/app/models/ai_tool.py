import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAtMixin, TenantMixin, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.department import Department
from app.models.enums import (
    AiToolCategory,
    AiToolType,
    AliasKind,
    AliasSource,
    ApprovalStatus,
    sql_in,
)
from app.models.user import User


class AiTool(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    """A normalized AI tool in an organization's inventory.

    Evidence lives in ``discovery_observations``; tools are archived, never deleted,
    so that evidence is preserved.
    """

    __tablename__ = "ai_tools"
    __table_args__ = (
        CheckConstraint(f"category IN ({sql_in(AiToolCategory)})", name="category"),
        CheckConstraint(f"tool_type IN ({sql_in(AiToolType)})", name="tool_type"),
        CheckConstraint(f"approval_status IN ({sql_in(ApprovalStatus)})", name="approval_status"),
        Index("ix_ai_tools_org_normalized_name", "organization_id", "normalized_name"),
    )

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(200), nullable=False)
    vendor: Mapped[str | None] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    tool_type: Mapped[str] = mapped_column(String(32), nullable=False)
    website: Mapped[str | None] = mapped_column(String(500))
    catalog_key: Mapped[str | None] = mapped_column(String(64))
    approval_status: Mapped[str] = mapped_column(String(32), nullable=False)
    business_purpose: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    department_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("departments.id", ondelete="SET NULL"), index=True
    )
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    first_observed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_observed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    department: Mapped[Department | None] = relationship(lazy="joined")
    owner: Mapped[User | None] = relationship(lazy="joined", foreign_keys=[owner_user_id])


class AiToolAlias(UUIDPrimaryKeyMixin, TenantMixin, CreatedAtMixin, Base):
    """A normalized name or domain that identifies a tool. Unique per organization,
    which is what prevents duplicate inventory entries."""

    __tablename__ = "ai_tool_aliases"
    __table_args__ = (
        UniqueConstraint("organization_id", "kind", "value"),
        CheckConstraint(f"kind IN ({sql_in(AliasKind)})", name="kind"),
        CheckConstraint(f"source IN ({sql_in(AliasSource)})", name="source"),
    )

    ai_tool_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ai_tools.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    value: Mapped[str] = mapped_column(String(255), nullable=False)
    display_value: Mapped[str] = mapped_column(String(255), nullable=False)
    source: Mapped[str] = mapped_column(String(16), nullable=False)
