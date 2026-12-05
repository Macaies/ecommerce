"""Shared PostgreSQL connections for the pipeline and notebooks.

Credentials come from the project's .env file (never hard-code passwords).

Usage:
    from etl.db import get_engine, get_conn
    pd.read_sql("SELECT 1", get_engine())      # SQLAlchemy engine (pandas, Power BI-style reads)
    with get_conn() as conn: ...                # raw psycopg connection (COPY, DDL scripts)

Check the connection:  python -m etl.db
"""
import os

import psycopg
from dotenv import load_dotenv
from sqlalchemy import URL, create_engine
from sqlalchemy.engine import Engine

from etl.config import ROOT

load_dotenv(ROOT / ".env")


def _params(database: str | None = None) -> dict:
    return {
        "user": os.environ["PG_USER"],
        "password": os.environ["PG_PASSWORD"],
        "host": os.getenv("PG_HOST", "localhost"),
        "port": int(os.getenv("PG_PORT", "5432")),
        "dbname": database or os.getenv("PG_DATABASE", "olist"),
    }


def get_engine(database: str | None = None) -> Engine:
    p = _params(database)
    url = URL.create("postgresql+psycopg", username=p["user"], password=p["password"],
                     host=p["host"], port=p["port"], database=p["dbname"])
    return create_engine(url)


def get_conn(database: str | None = None, autocommit: bool = False) -> psycopg.Connection:
    return psycopg.connect(**_params(database), autocommit=autocommit)


def run_sql_file(conn: psycopg.Connection, path) -> None:
    """Execute a .sql file (may contain several statements) inside the caller's transaction."""
    conn.execute(path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    with get_conn() as conn:
        db, user, version = conn.execute("SELECT current_database(), current_user, version()").fetchone()
    print(f"Connected to '{db}' as '{user}'\n{version}")
