"""Orchestrator for the Olist medallion ETL pipeline.

    python -m etl.run_pipeline                    # all stages
    python -m etl.run_pipeline --from bronze      # resume from a stage
    python -m etl.run_pipeline --only bronze      # one stage
    python -m etl.run_pipeline --force-download   # re-download from Kaggle

Stages run in order and stop at the first failure. Every step is recorded in ops.etl_run_log.
"""
import argparse
import sys
import time
import uuid

from etl import build_gold, extract, load_bronze, load_silver
from etl.config import SQL_DIR
from etl.db import get_conn, run_sql_file

# Stage name -> callable(run_id, args). The validate stage is added in the next build step.
STAGES = {
    "extract": lambda run_id, a: extract.run(run_id, force=a.force_download),
    "bronze": lambda run_id, a: load_bronze.run(run_id),
    "silver": lambda run_id, a: load_silver.run(run_id),
    "gold": lambda run_id, a: build_gold.run(run_id),
}


def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = p.add_mutually_exclusive_group()
    g.add_argument("--from", dest="start", choices=STAGES, help="start at this stage")
    g.add_argument("--only", choices=STAGES, help="run a single stage")
    p.add_argument("--force-download", action="store_true", help="re-download raw data from Kaggle")
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    names = list(STAGES)
    if args.only:
        names = [args.only]
    elif args.start:
        names = names[names.index(args.start):]

    run_id = str(uuid.uuid4())
    with get_conn() as conn:  # make sure schemas + run log exist
        run_sql_file(conn, SQL_DIR / "00_schemas.sql")

    print(f"Olist ETL run {run_id}\nStages: {' -> '.join(names)}\n")
    t0 = time.perf_counter()
    for name in names:
        print(f"== {name.upper()}")
        try:
            STAGES[name](run_id, args)
        except Exception as exc:
            print(f"\nFAILED at stage '{name}': {exc}\nSee: SELECT * FROM ops.etl_run_log WHERE run_id = '{run_id}';")
            return 1
    print(f"\nSUCCESS in {time.perf_counter() - t0:.1f}s  (run_id {run_id})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
