"""Quick data-quality profile of the raw Olist tables.

Not a pipeline stage: an exploration aid whose output is kept in docs/data_profile.md.
Run from the project root:  .venv\\Scripts\\python -m etl.profile_raw
"""
from pathlib import Path

import pandas as pd

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"

tables = {
    p.stem.replace("olist_", "").replace("_dataset", ""): pd.read_csv(p)
    for p in sorted(RAW.glob("*.csv"))
}

for name, df in tables.items():
    print(f"\n=== {name}: {len(df):,} rows x {df.shape[1]} cols | dup rows: {df.duplicated().sum():,}")
    nulls = df.isna().sum()
    info = pd.DataFrame({"dtype": df.dtypes.astype(str), "nulls": nulls,
                         "null%": (nulls / len(df) * 100).round(2), "unique": df.nunique()})
    print(info.to_string())

o, oi, pay, rev = tables["orders"], tables["order_items"], tables["order_payments"], tables["order_reviews"]
prod, tr, cust = tables["products"], tables["product_category_name_translation"], tables["customers"]

print("\n=== KEY CHECKS")
ts = pd.to_datetime(o["order_purchase_timestamp"])
print("Purchase date range:", ts.min(), "->", ts.max())
print("Orders per month:\n", ts.dt.to_period("M").value_counts().sort_index().to_string())
print("\nOrder status:\n", o["order_status"].value_counts().to_string())
print("\nDuplicate review_id:", rev["review_id"].duplicated().sum(),
      "| orders with >1 review:", (rev.groupby("order_id").size() > 1).sum())
print("Payment types:\n", pay["payment_type"].value_counts().to_string())
print("Zero-value payments:", (pay["payment_value"] == 0).sum())
print("Untranslated categories:",
      sorted(set(prod["product_category_name"].dropna()) - set(tr["product_category_name"])))
print("Unique customer_id vs customer_unique_id:", cust["customer_id"].nunique(), cust["customer_unique_id"].nunique())
repeat = (cust.groupby("customer_unique_id").size() > 1).mean() * 100
print(f"Customers with >1 order: {repeat:.2f}%")
d = o.dropna(subset=["order_delivered_customer_date"])
late = (pd.to_datetime(d["order_delivered_customer_date"]) > pd.to_datetime(d["order_estimated_delivery_date"])).mean()
print(f"Late deliveries: {late*100:.1f}%")
bad_seq = (pd.to_datetime(o["order_delivered_carrier_date"]) < pd.to_datetime(o["order_purchase_timestamp"])).sum()
print("Carrier date before purchase (impossible):", bad_seq)
print("Delivered orders missing delivery date:",
      ((o["order_status"] == "delivered") & o["order_delivered_customer_date"].isna()).sum())
print("Orders without items:", (~o["order_id"].isin(oi["order_id"])).sum(),
      "| orders without payment:", (~o["order_id"].isin(pay["order_id"])).sum())
items_total = oi.groupby("order_id")[["price", "freight_value"]].sum().sum(axis=1)
pay_total = pay.groupby("order_id")["payment_value"].sum()
diff = (items_total - pay_total).abs().dropna()
print(f"Orders where items+freight != payments (>1 BRL): {(diff > 1).sum():,}")
print("Total GMV (price):", round(oi["price"].sum(), 2))
