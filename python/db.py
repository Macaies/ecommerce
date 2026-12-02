"""Shared PostgreSQL connection for scripts and notebooks.

Credentials come from the project's .env file (never hard-code passwords).

Usage:
    from db import get_engine
    engine = get_engine()
    pd.read_sql("SELECT 1", engine)
"""
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import URL, create_engine
from sqlalchemy.engine import Engine

PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")


def get_engine(database: str | None = None) -> Engine:
    url = URL.create(
        "postgresql+psycopg",
        username=os.environ["PG_USER"],
        password=os.environ["PG_PASSWORD"],
        host=os.getenv("PG_HOST", "localhost"),
        port=int(os.getenv("PG_PORT", "5432")),
        database=database or os.getenv("PG_DATABASE", "olist"),
    )
    return create_engine(url)


if __name__ == "__main__":
    from sqlalchemy import text

    with get_engine().connect() as conn:
        db, user, version = conn.execute(text("SELECT current_database(), current_user, version()")).one()
    print(f"Connected to '{db}' as '{user}'\n{version}")
