"""Extensible locales: format-only checks instead of a fixed language list.

The product is English-only for now (global market). Languages are validated by the
API, so adding one later needs no migration. Rows using the removed Slovenian
locale fall back to English; the downgrade cannot restore them.

Revision ID: 3c1e9b7a4f20
Revises: 5afa639c7fb9
Create Date: 2026-12-05
"""

from collections.abc import Sequence

from alembic import op

revision: str = "3c1e9b7a4f20"
down_revision: str | None = "5afa639c7fb9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

LOCALE_FORMAT = "'^[a-z]{2,3}(-[A-Z]{2})?$'"


def upgrade() -> None:
    op.execute("UPDATE organizations SET default_locale = 'en' WHERE default_locale <> 'en'")
    op.execute("UPDATE users SET locale = NULL WHERE locale IS NOT NULL AND locale <> 'en'")
    op.drop_constraint(op.f("ck_organizations_locale"), "organizations", type_="check")
    op.create_check_constraint("locale", "organizations", f"default_locale ~ {LOCALE_FORMAT}")
    op.drop_constraint(op.f("ck_users_locale"), "users", type_="check")
    op.create_check_constraint("locale", "users", f"locale IS NULL OR locale ~ {LOCALE_FORMAT}")


def downgrade() -> None:
    op.drop_constraint(op.f("ck_users_locale"), "users", type_="check")
    op.create_check_constraint("locale", "users", "locale IS NULL OR locale IN ('en', 'sl')")
    op.drop_constraint(op.f("ck_organizations_locale"), "organizations", type_="check")
    op.create_check_constraint("locale", "organizations", "default_locale IN ('en', 'sl')")
