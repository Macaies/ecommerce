# Project Instructions

## Goal
End-to-end e-commerce analytics portfolio project on the Olist Brazilian E-Commerce dataset:
Python cleaning → PostgreSQL star schema → Power BI dashboard → revenue forecasting.
Plan: `docs/PROJECT_ROADMAP.md`.

## Folder Structure
- `data/raw/`: Kaggle CSVs (git-ignored; `etl/extract.py`)
- `data/processed/`: cleaned tables (git-ignored; `notebooks/01_data_cleaning.ipynb`)
- `notebooks/`: numbered analysis notebooks
- `etl/`: medallion ETL pipeline, run with `python -m etl.run_pipeline` (`db.py` reads `.env`)
- `sql/`: `00_schemas.sql`, `silver/`, `gold/`, `checks/` (PostgreSQL 18, database `olist`)

## Medallion layers (PostgreSQL schemas)
- `bronze`: raw CSVs as-is, all TEXT + `_source_file/_loaded_at/_run_id`
- `silver`: cleaned + typed, PK/FK (Python transforms, `etl/transform_silver.py`)
- `gold`: star schema + `vw_*` views built in SQL; Power BI reads only gold
- `ops.etl_run_log`: one row per pipeline step
- `powerbi/`, `images/`, `exports/`, `docs/`

## Conventions
- Python: `.venv` (3.14), kernel "Python 3.14 (ecommerce .venv)"
- Revenue = `SUM(order_items.price)`; customers = `customer_unique_id`
- Analysis window: 2017-01-01 to 2018-08-31 (`is_analysis_window`)
- Never commit `.env` or data files
