"""BRONZE -> SILVER: read bronze, apply etl/transform_silver.py, load typed tables.

Flow (fail-fast, atomic):
  1. Read the 9 bronze tables (COPY TO STDOUT -> pandas)
  2. Transform + validate in memory; stop if any of the 18 checks fails (DB untouched)
  3. In ONE transaction: recreate silver DDL, COPY each table in FK order,
     record ops.cleaning_log + ops.validation_results, commit
  4. Also write data/processed/*.csv (used by notebooks; git-ignored)
"""
import io

import pandas as pd
from psycopg import sql

from etl.config import PROCESSED_DIR, RAW_FILES, SQL_DIR
from etl.db import get_conn, run_sql_file
from etl.runlog import log_step
from etl.transform_silver import read_bronze, transform_all

# Load order respects foreign keys. Value = bronze source table (for rows_in in the run log).
LOAD_ORDER = {
    "dim_date": None,
    "geolocation": "geolocation",
    "customers": "customers",
    "sellers": "sellers",
    "products": "products",
    "orders": "orders",
    "order_items": "order_items",
    "payments": "order_payments",
    "reviews": "order_reviews",
}
INTEGER_TYPES = {"smallint", "integer", "bigint"}


def _target_columns(conn, table: str) -> list[tuple[str, str]]:
    return conn.execute(
        "SELECT column_name, data_type FROM information_schema.columns "
        "WHERE table_schema = 'silver' AND table_name = %s ORDER BY ordinal_position", (table,)).fetchall()


def _copy_frame(conn, table: str, df: pd.DataFrame) -> int:
    """COPY a DataFrame into silver.<table>, matching the DDL column order and integer types."""
    cols = _target_columns(conn, table)
    names = [c for c, _ in cols]
    if set(names) != set(df.columns):  # schema-drift guard
        raise ValueError(f"silver.{table}: DDL vs DataFrame columns differ: {set(names) ^ set(df.columns)}")

    out = df[names].copy()
    for col, dtype in cols:
        if dtype in INTEGER_TYPES:  # pandas holds nullable ints as float (3.0); Postgres wants 3
            out[col] = pd.to_numeric(out[col]).round().astype("Int64")

    # Explicit NULL marker: otherwise '' (e.g. review without a title) and NULL are both
    # written as an empty field and Postgres reads both as NULL.
    buf = io.StringIO()
    out.to_csv(buf, index=False, header=False, na_rep=r"\N")
    buf.seek(0)
    stmt = sql.SQL(r"COPY {} ({}) FROM STDIN WITH (FORMAT csv, NULL '\N')").format(
        sql.Identifier("silver", table), sql.SQL(", ").join(map(sql.Identifier, names)))
    with conn.cursor().copy(stmt) as copy:
        while chunk := buf.read(1 << 20):
            copy.write(chunk)
    return conn.execute(sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier("silver", table))).fetchone()[0]


def run(run_id: str) -> None:
    # 1-2. Extract from bronze, transform and validate in memory
    with log_step(run_id, "silver", "transform + validate") as step, get_conn() as conn:
        raw = {t: read_bronze(conn, t) for t in RAW_FILES.values()}
        tables, cleaning_log, checks = transform_all(raw)
        step.rows_in = sum(len(df) for df in raw.values())
        step.rows_out = sum(len(df) for df in tables.values())
        failed = checks[~checks["passed"]]
        step.message = f"{int(checks['passed'].sum())}/{len(checks)} checks passed"
        if len(failed):
            raise ValueError("validation failed: " + "; ".join(f"{r.check} ({r.detail})" for r in failed.itertuples()))

    # 3. Atomic load
    with get_conn() as conn:
        run_sql_file(conn, SQL_DIR / "silver" / "01_tables.sql")
        for table, source in LOAD_ORDER.items():
            with log_step(run_id, "silver", f"silver.{table}") as step:
                step.rows_in = len(raw[source]) if source else None
                step.rows_out = _copy_frame(conn, table, tables[table])
                if step.rows_out != len(tables[table]):
                    raise ValueError(f"loaded {step.rows_out:,} rows, expected {len(tables[table]):,}")

        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO ops.cleaning_log VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                [(run_id, i, r.table, r.step, r.rows_before, r.rows_after, r.rows_removed, r.note or None)
                 for i, r in enumerate(cleaning_log.itertuples(), start=1)])
            cur.executemany(
                "INSERT INTO ops.validation_results VALUES (%s, 'silver', %s, %s, %s)",
                [(run_id, r.check, r.passed, r.detail) for r in checks.itertuples()])

        with log_step(run_id, "silver", "commit") as step:
            conn.commit()
            step.message = "silver layer swapped atomically"

    # 4. File copies for notebooks
    with log_step(run_id, "silver", "data/processed/*.csv") as step:
        PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
        for name, df in tables.items():
            df.to_csv(PROCESSED_DIR / f"{name}.csv", index=False)
        cleaning_log.to_csv(PROCESSED_DIR / "cleaning_log.csv", index=False)
        step.rows_out = len(tables)
