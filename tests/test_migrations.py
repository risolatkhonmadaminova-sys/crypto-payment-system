"""
Database migrations (DEF-011).

Covers test case TC-DB-001: the Alembic migrations create exactly the
schema described by the models, and can be rolled back and applied again.

Needs PostgreSQL (TEST_DATABASE_URL); skipped on SQLite.
"""

from pathlib import Path

import pytest
from sqlalchemy import inspect, text

pytest.importorskip("alembic")

from alembic import command  # noqa: E402
from alembic.autogenerate import compare_metadata  # noqa: E402
from alembic.config import Config  # noqa: E402
from alembic.migration import MigrationContext  # noqa: E402

from app.db.database import Base  # noqa: E402
from tests.conftest import TEST_DATABASE_URL  # noqa: E402


ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"

pytestmark = pytest.mark.skipif(
    not TEST_DATABASE_URL,
    reason="Migration tests need PostgreSQL (set TEST_DATABASE_URL)"
)


def run(connection, action, revision):
    config = Config(str(ALEMBIC_INI))
    config.attributes["connection"] = connection
    action(config, revision)


# TC-DB-001: Migrations match the models and can be rolled back
def test_tc_db_001_migrations_match_models(db_engine):
    Base.metadata.drop_all(db_engine)

    with db_engine.begin() as connection:
        connection.execute(text("DROP TABLE IF EXISTS alembic_version"))

    with db_engine.begin() as connection:
        run(connection, command.upgrade, "head")

    with db_engine.connect() as connection:
        differences = compare_metadata(
            MigrationContext.configure(connection),
            Base.metadata
        )
        assert differences == []

    # Roll back to the first version and apply again
    with db_engine.begin() as connection:
        run(connection, command.downgrade, "0001")

    assert "wallet_verified_at" not in [
        column["name"]
        for column in inspect(db_engine).get_columns("customers")
    ]

    with db_engine.begin() as connection:
        run(connection, command.upgrade, "head")

    assert "wallet_verified_at" in [
        column["name"]
        for column in inspect(db_engine).get_columns("customers")
    ]

    with db_engine.begin() as connection:
        connection.execute(text("DROP TABLE IF EXISTS alembic_version"))
