from sqlalchemy import CheckConstraint, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import LOCALE_FORMAT_SQL, Locale


class Organization(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A customer tenant. Access is resolved only through memberships."""

    __tablename__ = "organizations"
    __table_args__ = (CheckConstraint(f"default_locale ~ {LOCALE_FORMAT_SQL}", name="locale"),)

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    default_locale: Mapped[str] = mapped_column(String(8), nullable=False, default=Locale.EN)
