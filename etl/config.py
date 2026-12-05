"""Central configuration for the ETL pipeline (paths, source, business constants)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
SQL_DIR = ROOT / "sql"

# Source
KAGGLE_DATASET = "olistbr/brazilian-ecommerce"

# Raw file -> bronze table name (explicit, so a new/renamed Kaggle file can't slip in silently)
RAW_FILES = {
    "olist_customers_dataset.csv": "customers",
    "olist_geolocation_dataset.csv": "geolocation",
    "olist_order_items_dataset.csv": "order_items",
    "olist_order_payments_dataset.csv": "order_payments",
    "olist_order_reviews_dataset.csv": "order_reviews",
    "olist_orders_dataset.csv": "orders",
    "olist_products_dataset.csv": "products",
    "olist_sellers_dataset.csv": "sellers",
    "product_category_name_translation.csv": "product_category_name_translation",
}

# Business rules (see docs/business_requirements.md)
ANALYSIS_START = "2017-01-01"
ANALYSIS_END = "2018-08-31"
