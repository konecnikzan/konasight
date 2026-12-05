import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAtMixin, TenantMixin, UUIDPrimaryKeyMixin
from app.models.enums import Confidence, DiscoverySource, ObservationType, sql_in
from app.models.user import User


class DiscoveryObservation(UUIDPrimaryKeyMixin, TenantMixin, CreatedAtMixin, Base):
    """One piece of discovery evidence, kept separately from the normalized tool.

    Append-only: the runtime role may only insert and read observations.
    """

    __tablename__ = "discovery_observations"
    __table_args__ = (
        CheckConstraint(f"source IN ({sql_in(DiscoverySource)})", name="source"),
        CheckConstraint(
            f"observation_type IN ({sql_in(ObservationType)})", name="observation_type"
        ),
        CheckConstraint(f"confidence IN ({sql_in(Confidence)})", name="confidence"),
        # Integrations record the same evidence once; repeated syncs are no-ops.
        Index(
            "uq_discovery_observations_fingerprint",
            "organization_id",
            "fingerprint",
            unique=True,
            postgresql_where=text("fingerprint IS NOT NULL"),
        ),
        Index(
            "ix_discovery_observations_org_tool_observed",
            "organization_id",
            "ai_tool_id",
            "observed_at",
        ),
    )

    # NO ACTION (not CASCADE): a tool with evidence cannot be deleted on its own.
    ai_tool_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ai_tools.id"), nullable=False, index=True
    )
    source: Mapped[str] = mapped_column(String(32), nullable=False)
    observation_type: Mapped[str] = mapped_column(String(32), nullable=False)
    external_id: Mapped[str | None] = mapped_column(String(255))
    subject_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    recorded_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    confidence: Mapped[str] = mapped_column(String(16), nullable=False)
    # sha256 of the evidence identity, for integration-recorded observations.
    fingerprint: Mapped[str | None] = mapped_column(String(64))
    # Source-specific evidence. Never credentials, tokens or prompt content.
    evidence: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)

    subject_user: Mapped[User | None] = relationship(lazy="joined", foreign_keys=[subject_user_id])
    recorded_by: Mapped[User | None] = relationship(
        lazy="joined", foreign_keys=[recorded_by_user_id]
    )
