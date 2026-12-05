"""LOAD -> BRONZE: copy each raw CSV into bronze.<table>, unchanged.

Design choices (see README "Medallion architecture"):
- Every source column is TEXT: bronze never rejects or alters data
  (e.g. zip codes keep their leading zeros, "01037").
- Lineage columns: _source_file, _loaded_at, _run_id.
- Idempotent: each table is dropped and recreated on every run.
- Fast: PostgreSQL COPY streams the file directly (no pandas in this step).
- Check: rows in the table must equal records in the CSV. Records are counted
  with the csv module, because review comments contain line breaks inside
  quoted fields, so a plain line count would be wrong.
"""
import csv

from psycopg import sql

from etl.config import RAW_DIR, RAW_FILES
from etl.db import get_conn
from etl.runlog import log_step


def _read_header_and_count(path) -> tuple[list[str], int]:
    # utf-8-sig strips the BOM present in product_category_name_translation.csv
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        header = next(reader)
        n = sum(1 for _ in reader)
    return header, n


def load_table(conn, run_id: str, file_name: str, table: str) -> tuple[int, int]:
    path = RAW_DIR / file_name
    header, csv_rows = _read_header_and_count(path)
    ident = sql.Identifier("bronze", table)

    cols = sql.SQL(", ").join(sql.SQL("{} TEXT").format(sql.Identifier(c)) for c in header)
    conn.execute(sql.SQL("DROP TABLE IF EXISTS {}").format(ident))
    conn.execute(sql.SQL(
        "CREATE TABLE {t} ({cols}, "
        "_source_file TEXT NOT NULL DEFAULT {f}, "
        "_loaded_at TIMESTAMPTZ NOT NULL DEFAULT now(), "
        "_run_id UUID NOT NULL DEFAULT {r})"
    ).format(t=ident, cols=cols, f=sql.Literal(file_name), r=sql.Literal(run_id)))
    conn.execute(sql.SQL("COMMENT ON TABLE {} IS {}").format(
        ident, sql.Literal(f"Raw copy of {file_name} (Kaggle olistbr/brazilian-ecommerce)")))

    copy_stmt = sql.SQL("COPY {t} ({cols}) FROM STDIN WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')").format(
        t=ident, cols=sql.SQL(", ").join(map(sql.Identifier, header)))
    with conn.cursor() as cur, open(path, "rb") as f:
        with cur.copy(copy_stmt) as copy:
            while chunk := f.read(1 << 20):
                copy.write(chunk)

    loaded = conn.execute(sql.SQL("SELECT count(*) FROM {}").format(ident)).fetchone()[0]
    if loaded != csv_rows:
        raise ValueError(f"row count mismatch: CSV has {csv_rows:,}, bronze.{table} has {loaded:,}")
    return csv_rows, loaded


def run(run_id: str) -> None:
    for file_name, table in RAW_FILES.items():
        with log_step(run_id, "bronze", f"bronze.{table}") as step, get_conn() as conn:
            step.rows_in, step.rows_out = load_table(conn, run_id, file_name, table)
            conn.commit()  # one transaction per table: a failure leaves the previous version intact
