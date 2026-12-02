# Project Instructions

## Goal
End-to-end e-commerce analytics portfolio project on the Olist Brazilian E-Commerce dataset:
Python cleaning → PostgreSQL star schema → Power BI dashboard → revenue forecasting.
Plan: `docs/PROJECT_ROADMAP.md`.

## Folder Structure
- `data/raw/`: Kaggle CSVs (git-ignored; `python/00_download_data.py`)
- `data/processed/`: cleaned tables (git-ignored; `notebooks/01_data_cleaning.ipynb`)
- `notebooks/`: numbered analysis notebooks
- `python/`: numbered scripts + `db.py` (PostgreSQL helper, reads `.env`)
- `sql/`: numbered SQL files (PostgreSQL 18, database `olist`)
- `powerbi/`, `images/`, `exports/`, `docs/`

## Conventions
- Python: `.venv` (3.14), kernel "Python 3.14 (ecommerce .venv)"
- Revenue = `SUM(order_items.price)`; customers = `customer_unique_id`
- Analysis window: 2017-01-01 to 2018-08-31 (`is_analysis_window`)
- Never commit `.env` or data files
