from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin
from app.models.enums import LOCALE_FORMAT_SQL


class User(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Application-side user profile, provisioned on first authenticated request.

    Credentials, sessions and MFA live in Better Auth's ``auth`` schema; this row
    links to it by ``auth_user_id`` (the JWT ``sub``) without a cross-schema FK.
    """

    __tablename__ = "users"
    __table_args__ = (
        Index("uq_users_email_lower", text("lower(email)"), unique=True),
        CheckConstraint(f"locale IS NULL OR locale ~ {LOCALE_FORMAT_SQL}", name="locale"),
    )

    auth_user_id: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    display_name: Mapped[str | None] = mapped_column(String(200))
    locale: Mapped[str | None] = mapped_column(String(8))
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
