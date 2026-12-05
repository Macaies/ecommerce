"""Write one row per pipeline step to ops.etl_run_log.

Uses its own autocommit connection so a failed step is still recorded,
even when the step's own transaction is rolled back.
"""
from contextlib import contextmanager
from datetime import datetime, timezone

from etl.db import get_conn


class StepResult:
    """Mutable holder the step fills in (rows_in / rows_out / message)."""

    def __init__(self) -> None:
        self.rows_in: int | None = None
        self.rows_out: int | None = None
        self.message: str | None = None
        self.status: str = "success"


@contextmanager
def log_step(run_id: str, stage: str, object_name: str):
    started = datetime.now(timezone.utc)
    result = StepResult()
    try:
        yield result
    except Exception as exc:
        result.status = "failed"
        result.message = f"{type(exc).__name__}: {exc}"[:2000]
        raise
    finally:
        finished = datetime.now(timezone.utc)
        with get_conn(autocommit=True) as conn:
            conn.execute(
                """INSERT INTO ops.etl_run_log
                   (run_id, stage, object_name, rows_in, rows_out, status, message, started_at, finished_at)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                (run_id, stage, object_name, result.rows_in, result.rows_out,
                 result.status, result.message, started, finished),
            )
        secs = (finished - started).total_seconds()
        counts = f"{result.rows_in or 0:>10,} -> {result.rows_out or 0:>10,}"
        print(f"  [{result.status:^7}] {stage:<8} {object_name:<36} {counts}  {secs:6.2f}s"
              + (f"  ({result.message})" if result.message else ""))
