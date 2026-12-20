
import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

load_dotenv()


def normalize_database_url(url: str) -> str:
    """
    Use the psycopg 3 driver.

    Hosting providers (Render, Railway, Heroku) give URLs that start with
    postgres:// or postgresql://. SQLAlchemy would pick psycopg2 for them,
    which is not installed.
    """

    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]

    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]

    return url


# Database connection URL
DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError(
        "DATABASE_URL is not configured"
    )

DATABASE_URL = normalize_database_url(DATABASE_URL)

# Log SQL statements only when explicitly enabled (SQL_ECHO=true).
SQL_ECHO = os.getenv("SQL_ECHO", "false").lower() in ("1", "true", "yes")


# Create database engine
engine = create_engine(
    DATABASE_URL,
    echo=SQL_ECHO,
    pool_pre_ping=True
)


# Create database sessions
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False
)


# Base class for database models
class Base(DeclarativeBase):
    pass


# Database session dependency
def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()


# Import models to register them with SQLAlchemy
from app.db import models  # noqa: E402,F401
