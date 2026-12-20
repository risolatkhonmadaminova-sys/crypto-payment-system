"""
Create or upgrade the database schema.

Runs the Alembic migrations in migrations/versions:

- empty database: creates all tables;
- database created by the old create_tables.py (tables exist but
  no migration history): marks it as revision 0001 and upgrades it;
- up-to-date database: does nothing.

Usage:
    python create_tables.py
"""

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from app.db.database import engine


ALEMBIC_INI = Path(__file__).resolve().parent / "alembic.ini"


def main():
    config = Config(str(ALEMBIC_INI))

    tables = set(inspect(engine).get_table_names())

    if "payments" in tables and "alembic_version" not in tables:
        print("Existing database without migration history found.")
        print("Marking it as the initial schema (0001).")
        command.stamp(config, "0001")

    command.upgrade(config, "head")

    print("Database schema is up to date.")


if __name__ == "__main__":
    main()
