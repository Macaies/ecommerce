"""TRANSFORM -> SILVER: cleaning rules for every Olist table.

This module is the single source of truth for cleaning logic. It is used by:
  - the pipeline (etl/load_silver.py), reading from the bronze schema
  - notebooks/01_data_cleaning.ipynb, which explains and visualises each decision

Every function is pure: DataFrames in, DataFrame out. Decisions that change rows
or flag records are recorded in a CleaningLog (written to ops.cleaning_log).

Only intentional difference from the original notebook: zip-code prefixes stay
5-character text ("01037") instead of being parsed as integers (1037).
"""
from __future__ import annotations

import io
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from etl.config import ANALYSIS_END, ANALYSIS_START

WINDOW_START = pd.Timestamp(ANALYSIS_START)
WINDOW_END_EXCL = pd.Timestamp(ANALYSIS_END) + pd.Timedelta(days=1)  # Jan 2017 .. Aug 2018 inclusive

ZIP_COLUMNS = ["customer_zip_code_prefix", "seller_zip_code_prefix", "geolocation_zip_code_prefix"]

ORDER_DATE_COLS = ["order_purchase_timestamp", "order_approved_at", "order_delivered_carrier_date",
                   "order_delivered_customer_date", "order_estimated_delivery_date"]

# Not in Kaggle's translation file; added manually (documented in README)
MISSING_TRANSLATIONS = {
    "pc_gamer": "pc_gamer",
    "portateis_cozinha_e_preparadores_de_alimentos": "portable_kitchen_and_food_preparers",
}

BLACK_FRIDAYS = ["2016-11-25", "2017-11-24"]

# Brazil bounding box, used to drop bad GPS points
BRAZIL_LAT = (-33.75, 5.27)
BRAZIL_LNG = (-73.99, -34.79)


# ── Helpers ──────────────────────────────────────────────────────────────────
@dataclass
class CleaningLog:
    entries: list[dict] = field(default_factory=list)

    def add(self, table: str, step: str, rows_before: int, rows_after: int, note: str = "") -> None:
        self.entries.append({"table": table, "step": step, "rows_before": rows_before,
                             "rows_after": rows_after, "rows_removed": rows_before - rows_after,
                             "note": note})

    def to_frame(self) -> pd.DataFrame:
        return pd.DataFrame(self.entries)


def normalize_text(s: pd.Series) -> pd.Series:
    """'São Paulo ', 'SAO  PAULO' and 'sao paulo' all become 'sao paulo'."""
    return (s.astype("string")
             .str.normalize("NFKD")            # split letters from accents: "ã" -> "a" + "~"
             .str.encode("ascii", "ignore")    # drop the accent marks
             .str.decode("ascii")
             .str.lower()
             .str.replace(r"\s+", " ", regex=True)
             .str.strip())


def read_csv_text(buffer) -> pd.DataFrame:
    """Parse raw CSV the same way for files and bronze extracts (zip codes kept as text)."""
    return pd.read_csv(buffer, dtype={c: "string" for c in ZIP_COLUMNS})


def read_bronze(conn, table: str) -> pd.DataFrame:
    """Stream a bronze table (minus lineage columns) into pandas via COPY."""
    cols = [r[0] for r in conn.execute(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_schema = 'bronze' AND table_name = %s AND column_name NOT LIKE '\\_%%' "
        "ORDER BY ordinal_position", (table,))]
    col_list = ", ".join(f'"{c}"' for c in cols)
    buf = io.BytesIO()
    with conn.cursor().copy(f'COPY (SELECT {col_list} FROM bronze."{table}") TO STDOUT WITH (FORMAT csv, HEADER true)') as copy:
        for chunk in copy:
            buf.write(chunk)
    buf.seek(0)
    return read_csv_text(buf)


def _days_between(end: pd.Series, start: pd.Series) -> pd.Series:
    return (end - start).dt.total_seconds() / 86_400


# ── Orders ───────────────────────────────────────────────────────────────────
def clean_orders(orders: pd.DataFrame, items: pd.DataFrame, payments: pd.DataFrame,
                 log: CleaningLog) -> pd.DataFrame:
    """One row per order: typed timestamps, quality flags, delivery metrics, order totals.

    `items` and `payments` are the RAW tables (totals include every payment row).
    """
    df = orders.copy()
    for col in ORDER_DATE_COLS:
        df[col] = pd.to_datetime(df[col], errors="coerce")

    purchase = df["order_purchase_timestamp"]
    approved = df["order_approved_at"]
    carrier = df["order_delivered_carrier_date"]
    delivered = df["order_delivered_customer_date"]
    estimated = df["order_estimated_delivery_date"]

    # Impossible sequences = system timestamp errors: keep the order, exclude from delivery metrics
    anomaly_checks = {
        "approved_before_purchase": approved < purchase,
        "carrier_before_purchase": carrier < purchase,
        "delivered_before_purchase": delivered < purchase,
        "delivered_before_carrier": delivered < carrier,
    }
    df["has_date_anomaly"] = pd.concat(anomaly_checks, axis=1).any(axis=1)
    df["is_delivered"] = df["order_status"].eq("delivered") & delivered.notna()
    df["has_missing_delivery_date"] = df["order_status"].eq("delivered") & delivered.isna()
    df["is_canceled"] = df["order_status"].isin(["canceled", "unavailable"])
    df["is_analysis_window"] = purchase.ge(WINDOW_START) & purchase.lt(WINDOW_END_EXCL)

    for col in ["has_date_anomaly", "has_missing_delivery_date", "is_delivered", "is_canceled", "is_analysis_window"]:
        log.add("orders", f"flag {col}", len(df), len(df), f"{int(df[col].sum()):,} orders flagged")

    # Delivery metrics only for delivered orders with trustworthy dates
    valid_delivery = df["is_delivered"] & ~df["has_date_anomaly"]
    df["approval_hours"] = ((approved - purchase).dt.total_seconds() / 3_600).where(approved >= purchase).round(1)
    df["delivery_days"] = _days_between(delivered, purchase).where(valid_delivery).round(1)
    df["estimated_days"] = _days_between(estimated, purchase).round(1)
    # Estimated date has no time (midnight), so compare calendar days
    df["delay_days"] = (delivered.dt.normalize() - estimated.dt.normalize()).dt.days.where(valid_delivery)
    df["is_late"] = (df["delay_days"] > 0).astype("boolean").where(valid_delivery)
    df["delivery_status"] = pd.cut(
        df["delay_days"], bins=[-np.inf, 0, 3, 7, np.inf],
        labels=["On time / early", "1-3 days late", "4-7 days late", "8+ days late"])

    # Calendar fields
    df["purchase_date"] = purchase.dt.normalize()
    df["purchase_date_key"] = purchase.dt.strftime("%Y%m%d").astype(int)
    df["purchase_year"] = purchase.dt.year
    df["purchase_month"] = purchase.dt.to_period("M").astype(str)
    df["purchase_weekday"] = purchase.dt.day_name()
    df["purchase_hour"] = purchase.dt.hour

    # Order-level totals (revenue lives at item level, payments at payment level)
    item_totals = items.groupby("order_id").agg(
        items_count=("order_item_id", "count"),
        sellers_count=("seller_id", "nunique"),
        order_revenue=("price", "sum"),
        order_freight=("freight_value", "sum"),
    )
    payment_totals = payments.sort_values(["order_id", "payment_sequential"]).groupby("order_id").agg(
        payment_total=("payment_value", "sum"),
        payment_count=("payment_sequential", "count"),
        max_installments=("payment_installments", "max"),
        primary_payment_type=("payment_type", "first"),
    )
    before = len(df)
    df = df.merge(item_totals, on="order_id", how="left").merge(payment_totals, on="order_id", how="left")
    assert len(df) == before, "merge created duplicate rows!"

    df["has_items"] = df["items_count"].notna()
    totals = ["items_count", "sellers_count", "order_revenue", "order_freight"]
    df[totals] = df[totals].fillna(0)
    df["order_value"] = df["order_revenue"] + df["order_freight"]
    log.add("orders", "flag has_items", before, len(df),
            f"{int((~df['has_items']).sum()):,} orders have no items (zero revenue)")
    return df


# ── Order items ──────────────────────────────────────────────────────────────
def clean_order_items(items: pd.DataFrame) -> pd.DataFrame:
    """One row per item. Price outliers are real products and are kept."""
    df = items.copy()
    df["shipping_limit_date"] = pd.to_datetime(df["shipping_limit_date"], errors="coerce")
    df["item_total"] = df["price"] + df["freight_value"]
    return df


# ── Payments ─────────────────────────────────────────────────────────────────
def clean_payments(payments: pd.DataFrame, log: CleaningLog) -> pd.DataFrame:
    df = payments.copy()
    before = len(df)
    df = df[~df["payment_type"].eq("not_defined")].copy()
    log.add("payments", "drop payment_type = not_defined", before, len(df),
            "zero-value rows on canceled orders; carry no money")
    df["is_zero_value"] = df["payment_value"].eq(0)
    return df


# ── Reviews ──────────────────────────────────────────────────────────────────
def clean_reviews(reviews: pd.DataFrame, log: CleaningLog) -> pd.DataFrame:
    """One row per order: the latest answered review wins."""
    df = reviews.copy()
    for col in ["review_creation_date", "review_answer_timestamp"]:
        df[col] = pd.to_datetime(df[col], errors="coerce")

    before = len(df)
    df = (df.sort_values("review_answer_timestamp", ascending=False)
            .drop_duplicates("order_id", keep="first")
            .sort_values("review_creation_date")
            .reset_index(drop=True))
    log.add("reviews", "keep latest review per order", before, len(df))

    df["has_title"] = df["review_comment_title"].notna()
    df["has_comment"] = df["review_comment_message"].notna()
    text_cols = ["review_comment_title", "review_comment_message"]
    df[text_cols] = df[text_cols].fillna("")
    df["review_sentiment"] = pd.cut(df["review_score"], bins=[0, 2, 3, 5],
                                    labels=["Negative", "Neutral", "Positive"])
    df["response_hours"] = ((df["review_answer_timestamp"] - df["review_creation_date"])
                            .dt.total_seconds() / 3_600).round(1)
    return df


# ── Products ─────────────────────────────────────────────────────────────────
def clean_products(products: pd.DataFrame, translation: pd.DataFrame, log: CleaningLog) -> pd.DataFrame:
    df = products.rename(columns={
        "product_name_lenght": "product_name_length",
        "product_description_lenght": "product_description_length",
    })
    extra = pd.DataFrame({"product_category_name": list(MISSING_TRANSLATIONS),
                          "product_category_name_english": list(MISSING_TRANSLATIONS.values())})
    translation_full = pd.concat([translation, extra], ignore_index=True)

    df = df.merge(translation_full, on="product_category_name", how="left")
    untranslated = df["product_category_name"].notna() & df["product_category_name_english"].isna()
    assert untranslated.sum() == 0, df.loc[untranslated, "product_category_name"].unique()

    null_cats = int(df["product_category_name"].isna().sum())
    cat_cols = ["product_category_name", "product_category_name_english"]
    df[cat_cols] = df[cat_cols].fillna("unknown")
    log.add("products", "fill null category with 'unknown'", len(df), len(df), f"{null_cats} products")

    df["category"] = df["product_category_name_english"].str.replace("_", " ").str.title()
    df["product_volume_cm3"] = df["product_length_cm"] * df["product_height_cm"] * df["product_width_cm"]
    return df


# ── Customers & sellers ──────────────────────────────────────────────────────
def clean_customers(customers: pd.DataFrame) -> pd.DataFrame:
    """customer_id is per ORDER; customer_unique_id is the real person."""
    df = customers.copy()
    df["customer_city"] = normalize_text(df["customer_city"])
    df["customer_state"] = df["customer_state"].str.strip().str.upper()
    return df


def clean_sellers(sellers: pd.DataFrame) -> pd.DataFrame:
    df = sellers.copy()
    df["seller_city"] = normalize_text(df["seller_city"])
    df["seller_state"] = df["seller_state"].str.strip().str.upper()
    return df


# ── Geolocation ──────────────────────────────────────────────────────────────
def clean_geolocation(geo: pd.DataFrame, log: CleaningLog) -> pd.DataFrame:
    """1M raw rows -> one row per zip prefix (median coordinates, most common city/state)."""
    before = len(geo)
    df = geo.drop_duplicates()
    log.add("geolocation", "drop exact duplicates", before, len(df))

    before = len(df)
    in_brazil = df["geolocation_lat"].between(*BRAZIL_LAT) & df["geolocation_lng"].between(*BRAZIL_LNG)
    df = df[in_brazil].copy()
    log.add("geolocation", "drop points outside Brazil", before, len(df))

    df["geolocation_city"] = normalize_text(df["geolocation_city"])
    df["geolocation_state"] = df["geolocation_state"].str.strip().str.upper()

    zip_col = "geolocation_zip_code_prefix"
    coords = df.groupby(zip_col)[["geolocation_lat", "geolocation_lng"]].median()
    city_state = (df.groupby([zip_col, "geolocation_city", "geolocation_state"]).size()
                    .reset_index(name="n")
                    .sort_values("n", ascending=False)
                    .drop_duplicates(zip_col)
                    .drop(columns="n"))
    before = len(df)
    out = (coords.reset_index()
                 .merge(city_state, on=zip_col)
                 .rename(columns={zip_col: "zip_code_prefix", "geolocation_lat": "lat", "geolocation_lng": "lng",
                                  "geolocation_city": "city", "geolocation_state": "state"}))
    log.add("geolocation", "aggregate to one row per zip prefix", before, len(out))
    return out


# ── Date dimension ───────────────────────────────────────────────────────────
def build_dim_date(start: str = "2016-09-01", end: str = "2018-10-31") -> pd.DataFrame:
    """Continuous calendar (no gaps) for Power BI time intelligence."""
    df = pd.DataFrame({"date": pd.date_range(start, end, freq="D")})
    d = df["date"]
    df["date_key"] = d.dt.strftime("%Y%m%d").astype(int)
    df["year"] = d.dt.year
    df["quarter"] = d.dt.quarter
    df["month"] = d.dt.month
    df["month_name"] = d.dt.month_name()
    df["year_month"] = d.dt.to_period("M").astype(str)
    df["iso_week"] = d.dt.isocalendar().week.astype(int)
    df["week_start"] = d - pd.to_timedelta(d.dt.day_of_week, unit="D")
    df["weekday_num"] = d.dt.day_of_week + 1  # 1 = Monday
    df["weekday_name"] = d.dt.day_name()
    df["is_weekend"] = d.dt.day_of_week >= 5
    df["is_black_friday"] = d.isin(pd.to_datetime(BLACK_FRIDAYS))
    df["is_analysis_window"] = d.ge(WINDOW_START) & d.lt(WINDOW_END_EXCL)
    return df


# ── Validation ───────────────────────────────────────────────────────────────
def validate(t: dict[str, pd.DataFrame], raw: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Same constraints the silver DDL enforces (PK unique, FK no orphans) plus totals preserved."""
    checks = []

    def check(name, passed, detail=""):
        checks.append({"check": name, "passed": bool(passed), "detail": detail})

    def pk(table, cols):
        dupes = int(t[table].duplicated(cols).sum())
        check(f"PK {table}({', '.join(cols)}) unique", dupes == 0, f"{dupes} duplicates")

    def fk(child, col, parent, parent_col):
        orphans = int((~t[child][col].isin(t[parent][parent_col])).sum())
        check(f"FK {child} -> {parent}", orphans == 0, f"{orphans} orphans")

    pk("orders", ["order_id"])
    pk("order_items", ["order_id", "order_item_id"])
    pk("payments", ["order_id", "payment_sequential"])
    pk("reviews", ["order_id"])
    pk("customers", ["customer_id"])
    pk("products", ["product_id"])
    pk("sellers", ["seller_id"])
    pk("geolocation", ["zip_code_prefix"])
    pk("dim_date", ["date_key"])

    fk("orders", "customer_id", "customers", "customer_id")
    fk("order_items", "order_id", "orders", "order_id")
    fk("order_items", "product_id", "products", "product_id")
    fk("order_items", "seller_id", "sellers", "seller_id")
    fk("payments", "order_id", "orders", "order_id")
    fk("reviews", "order_id", "orders", "order_id")
    fk("orders", "purchase_date_key", "dim_date", "date_key")

    check("Item revenue preserved", np.isclose(t["order_items"]["price"].sum(), raw["order_items"]["price"].sum()),
          f"{t['order_items']['price'].sum():,.2f} BRL")
    check("Order count preserved", len(t["orders"]) == len(raw["orders"]), f"{len(t['orders']):,} orders")
    return pd.DataFrame(checks)


# ── Orchestration ────────────────────────────────────────────────────────────
def transform_all(raw: dict[str, pd.DataFrame]) -> tuple[dict[str, pd.DataFrame], pd.DataFrame, pd.DataFrame]:
    """raw: bronze table name -> DataFrame. Returns (silver tables, cleaning log, validation)."""
    log = CleaningLog()
    customers = clean_customers(raw["customers"])
    sellers = clean_sellers(raw["sellers"])
    tables = {
        "orders": clean_orders(raw["orders"], raw["order_items"], raw["order_payments"], log),
        "order_items": clean_order_items(raw["order_items"]),
        "payments": clean_payments(raw["order_payments"], log),
        "reviews": clean_reviews(raw["order_reviews"], log),
        "customers": customers,
        "products": clean_products(raw["products"], raw["product_category_name_translation"], log),
        "sellers": sellers,
        "geolocation": clean_geolocation(raw["geolocation"], log),
        "dim_date": build_dim_date(),
    }
    return tables, log.to_frame(), validate(tables, raw)
