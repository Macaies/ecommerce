# Data Dictionary

Cleaned tables in the PostgreSQL `silver` schema (also written to `data/processed/`), produced by the ETL pipeline (`python -m etl.run_pipeline`) using the cleaning rules in `etl/transform_silver.py`.
Source: [Olist Brazilian E-Commerce](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) (CC BY-NC-SA 4.0). Currency: Brazilian Real (BRL).

## Tables

| Table | Rows | Primary key | Description |
|---|---:|---|---|
| [`orders`](#orders) | 99,441 | `order_id` | One row per order. Central table: status, all lifecycle timestamps, quality flags, delivery metrics and order-level totals. |
| [`order_items`](#order_items) | 112,650 | `order_id + order_item_id` | One row per item within an order. **Revenue is calculated from this table** (`price`). |
| [`payments`](#payments) | 103,883 | `order_id + payment_sequential` | One row per payment. An order can be paid in several parts (e.g. voucher + credit card). |
| [`reviews`](#reviews) | 98,673 | `order_id` | One row per order (latest review kept when an order had several). |
| [`customers`](#customers) | 99,441 | `customer_id` | One row per `customer_id`. **Note:** `customer_id` is created per order; the real person is `customer_unique_id`. |
| [`products`](#products) | 32,951 | `product_id` | One row per product, with Portuguese and English category names. |
| [`sellers`](#sellers) | 3,095 | `seller_id` | One row per marketplace seller. |
| [`geolocation`](#geolocation) | 19,010 | `zip_code_prefix` | One row per zip-code prefix (median coordinates). Join to customers/sellers on zip prefix. |
| [`dim_date`](#dim_date) | 791 | `date_key` | Continuous calendar 2016-09-01 → 2018-10-31 for Power BI time intelligence. |

## Relationships

```
customers (1) ──< orders (1) ──< order_items >── (1) products
                    │                │
                    ├──< payments    └──── >── (1) sellers
                    ├──── reviews (1:1)
                    └──── dim_date (on purchase_date_key)
customers / sellers ── geolocation (on zip_code_prefix)
```

## orders

One row per order. Central table: status, all lifecycle timestamps, quality flags, delivery metrics and order-level totals.

| Column | Type | Null % | Description |
|---|---|---:|---|
| `order_id` | text | 0.0 | Unique order identifier |
| `customer_id` | text | 0.0 | Customer key for this order (one per order; join to customers) |
| `order_status` | text | 0.0 | delivered, shipped, canceled, unavailable, invoiced, processing, created, approved |
| `order_purchase_timestamp` | text | 0.0 | When the customer placed the order |
| `order_approved_at` | text | 0.2 | When payment was approved |
| `order_delivered_carrier_date` | text | 1.8 | When the seller handed the parcel to the carrier |
| `order_delivered_customer_date` | text | 3.0 | When the customer received the order |
| `order_estimated_delivery_date` | text | 0.0 | Delivery date promised to the customer at purchase |
| `has_date_anomaly` | boolean | 0.0 | True if timestamps are impossible (e.g. shipped before purchase); excluded from delivery metrics |
| `is_delivered` | boolean | 0.0 | Status = delivered and a delivery date exists |
| `has_missing_delivery_date` | boolean | 0.0 | Status = delivered but no delivery date recorded |
| `is_canceled` | boolean | 0.0 | Status is canceled or unavailable |
| `is_analysis_window` | boolean | 0.0 | Within Jan 2017 – Aug 2018 |
| `approval_hours` | decimal | 0.2 | Hours from purchase to payment approval |
| `delivery_days` | decimal | 3.2 | Days from purchase to delivery (valid delivered orders only) |
| `estimated_days` | decimal | 0.0 | Days from purchase to promised delivery date |
| `delay_days` | decimal | 3.2 | Calendar days delivered after (+) or before (−) the promised date |
| `is_late` | text | 3.2 | True if delivered after the promised date |
| `delivery_status` | text | 3.2 | On time / early, 1-3, 4-7 or 8+ days late |
| `purchase_date` | text | 0.0 | Purchase date (no time) |
| `purchase_date_key` | integer | 0.0 | YYYYMMDD integer; joins to dim_date.date_key |
| `purchase_year` | integer | 0.0 | Purchase year |
| `purchase_month` | text | 0.0 | Purchase month as YYYY-MM |
| `purchase_weekday` | text | 0.0 | Purchase day name |
| `purchase_hour` | integer | 0.0 | Purchase hour (0-23) |
| `items_count` | decimal | 0.0 | Number of items in the order |
| `sellers_count` | decimal | 0.0 | Number of distinct sellers in the order |
| `order_revenue` | decimal | 0.0 | Sum of item prices (BRL), the revenue definition used in this project |
| `order_freight` | decimal | 0.0 | Sum of freight charges (BRL) |
| `payment_total` | decimal | 0.0 | Sum of all payments (BRL); may differ from revenue + freight due to installment interest/vouchers |
| `payment_count` | decimal | 0.0 | Number of payment records |
| `max_installments` | decimal | 0.0 | Largest number of credit-card installments used |
| `primary_payment_type` | text | 0.0 | Payment type of the first payment |
| `has_items` | boolean | 0.0 | False for orders with no items (mostly canceled/unavailable) |
| `order_value` | decimal | 0.0 | order_revenue + order_freight (BRL) |

## order_items

One row per item within an order. **Revenue is calculated from this table** (`price`).

| Column | Type | Null % | Description |
|---|---|---:|---|
| `order_id` | text | 0.0 | Unique order identifier |
| `order_item_id` | integer | 0.0 | Sequence number of the item within the order (1, 2, 3...) |
| `product_id` | text | 0.0 | Product identifier |
| `seller_id` | text | 0.0 | Seller identifier |
| `shipping_limit_date` | text | 0.0 | Deadline for the seller to hand the item to the carrier |
| `price` | decimal | 0.0 | Item price (BRL) |
| `freight_value` | decimal | 0.0 | Freight charged for the item (BRL) |
| `item_total` | decimal | 0.0 | price + freight_value (BRL) |

## payments

One row per payment. An order can be paid in several parts (e.g. voucher + credit card).

| Column | Type | Null % | Description |
|---|---|---:|---|
| `order_id` | text | 0.0 | Unique order identifier |
| `payment_sequential` | integer | 0.0 | Sequence number of the payment within the order |
| `payment_type` | text | 0.0 | credit_card, boleto, voucher, debit_card |
| `payment_installments` | integer | 0.0 | Number of installments chosen |
| `payment_value` | decimal | 0.0 | Payment amount (BRL) |
| `is_zero_value` | boolean | 0.0 | True if the payment amount is 0 |

## reviews

One row per order (latest review kept when an order had several).

| Column | Type | Null % | Description |
|---|---|---:|---|
| `review_id` | text | 0.0 | Review identifier (not unique across orders in the source) |
| `order_id` | text | 0.0 | Unique order identifier |
| `review_score` | integer | 0.0 | 1-5 stars |
| `review_comment_title` | text | 88.3 | Review title in Portuguese (empty if none) |
| `review_comment_message` | text | 58.7 | Review text in Portuguese (empty if none) |
| `review_creation_date` | text | 0.0 | When the review survey was sent |
| `review_answer_timestamp` | text | 0.0 | When the customer answered |
| `has_title` | boolean | 0.0 | Review has a title |
| `has_comment` | boolean | 0.0 | Review has a written comment |
| `review_sentiment` | text | 0.0 | Negative (1-2), Neutral (3), Positive (4-5) |
| `response_hours` | decimal | 0.0 | Hours between survey sent and answered |

## customers

One row per `customer_id`. **Note:** `customer_id` is created per order; the real person is `customer_unique_id`.

| Column | Type | Null % | Description |
|---|---|---:|---|
| `customer_id` | text | 0.0 | Customer key for this order (one per order; join to customers) |
| `customer_unique_id` | text | 0.0 | The real customer (person); use for repeat-purchase, cohort and RFM analysis |
| `customer_zip_code_prefix` | char(5) | 0.0 | First 5 digits of the customer zip code (text: keeps leading zeros) |
| `customer_city` | text | 0.0 | Customer city (lowercase, no accents) |
| `customer_state` | text | 0.0 | Customer state (2-letter code, e.g. SP) |

## products

One row per product, with Portuguese and English category names.

| Column | Type | Null % | Description |
|---|---|---:|---|
| `product_id` | text | 0.0 | Product identifier |
| `product_category_name` | text | 0.0 | Category in Portuguese ('unknown' if missing) |
| `product_name_length` | decimal | 1.9 | Characters in the product name |
| `product_description_length` | decimal | 1.9 | Characters in the product description |
| `product_photos_qty` | decimal | 1.9 | Number of product photos |
| `product_weight_g` | decimal | 0.0 | Weight in grams |
| `product_length_cm` | decimal | 0.0 | Length in cm |
| `product_height_cm` | decimal | 0.0 | Height in cm |
| `product_width_cm` | decimal | 0.0 | Width in cm |
| `product_category_name_english` | text | 0.0 | Category in English ('unknown' if missing) |
| `category` | text | 0.0 | Readable category label for charts (e.g. 'Health Beauty') |
| `product_volume_cm3` | decimal | 0.0 | length × height × width |

## sellers

One row per marketplace seller.

| Column | Type | Null % | Description |
|---|---|---:|---|
| `seller_id` | text | 0.0 | Seller identifier |
| `seller_zip_code_prefix` | char(5) | 0.0 | First 5 digits of the seller zip code (text: keeps leading zeros) |
| `seller_city` | text | 0.0 | Seller city (lowercase, no accents) |
| `seller_state` | text | 0.0 | Seller state (2-letter code) |

## geolocation

One row per zip-code prefix (median coordinates). Join to customers/sellers on zip prefix.

| Column | Type | Null % | Description |
|---|---|---:|---|
| `zip_code_prefix` | char(5) | 0.0 | First 5 digits of a zip code (text: keeps leading zeros) |
| `lat` | decimal | 0.0 | Median latitude for the zip prefix |
| `lng` | decimal | 0.0 | Median longitude for the zip prefix |
| `city` | text | 0.0 | Most common city name for the zip prefix |
| `state` | text | 0.0 | State (2-letter code) |

## dim_date

Continuous calendar 2016-09-01 → 2018-10-31 for Power BI time intelligence.

| Column | Type | Null % | Description |
|---|---|---:|---|
| `date` | text | 0.0 | Calendar date |
| `date_key` | integer | 0.0 | YYYYMMDD integer (primary key) |
| `year` | integer | 0.0 | Year |
| `quarter` | integer | 0.0 | Quarter (1-4) |
| `month` | integer | 0.0 | Month number |
| `month_name` | text | 0.0 | Month name |
| `year_month` | text | 0.0 | YYYY-MM |
| `iso_week` | integer | 0.0 | ISO week number |
| `week_start` | text | 0.0 | Monday of the week |
| `weekday_num` | integer | 0.0 | 1 = Monday … 7 = Sunday |
| `weekday_name` | text | 0.0 | Day name |
| `is_weekend` | boolean | 0.0 | Saturday or Sunday |
| `is_black_friday` | boolean | 0.0 | Black Friday (2016-11-25, 2017-11-24) |
| `is_analysis_window` | boolean | 0.0 | Within Jan 2017 – Aug 2018 |
