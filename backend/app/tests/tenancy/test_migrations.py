import uuid

from sqlalchemy import Engine, text

from alembic import command
from app.tests.conftest import alembic_config


def test_migrations_roundtrip_and_match_models(owner_engine: Engine) -> None:
    config = alembic_config()
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    # Fails if the models and the migrations have drifted apart.
    command.check(config)


def test_removed_locales_fall_back_to_english(owner_engine: Engine) -> None:
    config = alembic_config()
    command.downgrade(config, "5afa639c7fb9")  # before "extensible locales"
    org_id, user_id = uuid.uuid4(), uuid.uuid4()
    try:
        with owner_engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO organizations (id, name, slug, default_locale) "
                    "VALUES (:id, 'Acme', 'acme-locale', 'sl')"
                ),
                {"id": org_id},
            )
            conn.execute(
                text(
                    "INSERT INTO users (id, auth_user_id, email, locale) "
                    "VALUES (:id, 'auth-locale', 'locale@example.com', 'sl')"
                ),
                {"id": user_id},
            )
        command.upgrade(config, "head")
        with owner_engine.begin() as conn:
            assert (
                conn.scalar(
                    text("SELECT default_locale FROM organizations WHERE id = :id"), {"id": org_id}
                )
                == "en"
            )
            assert (
                conn.scalar(text("SELECT locale FROM users WHERE id = :id"), {"id": user_id})
                is None
            )
    finally:
        command.upgrade(config, "head")
