from sqlalchemy import Engine

from alembic import command
from app.tests.conftest import alembic_config


def test_migrations_roundtrip_and_match_models(owner_engine: Engine) -> None:
    config = alembic_config()
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    # Fails if the models and the migrations have drifted apart.
    command.check(config)
