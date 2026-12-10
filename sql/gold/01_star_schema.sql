-- =====================================================================
-- gold/01_star_schema.sql : business-ready star schema built from silver
-- Rebuilt on every run by etl/build_gold.py inside ONE transaction.
--
-- Grains:   fact_orders       1 row per order
--           fact_order_items  1 row per item   (revenue = SUM(price) lives here)
--           fact_payments     1 row per payment
--           fact_reviews      1 row per order  (latest review)
--
-- is_kpi_order = analysis window (Jan 2017 - Aug 2018) AND NOT canceled AND has items.
-- It is THE filter for every headline KPI, in SQL views and in Power BI.
-- =====================================================================

DROP SCHEMA IF EXISTS gold CASCADE;
CREATE SCHEMA gold;
COMMENT ON SCHEMA gold IS 'Medallion gold: business-ready star schema and views for Power BI';

-- ── Dimensions ──────────────────────────────────────────────────────────
CREATE TABLE gold.dim_date AS
SELECT * FROM silver.dim_date;

-- Coordinates are denormalised into the customer/seller dimensions for Power BI maps
-- (replaces a separate dim_geolocation; NULL where the zip prefix has no coordinates).
CREATE TABLE gold.dim_customer AS
SELECT c.customer_id,
       c.customer_unique_id,
       c.customer_zip_code_prefix AS zip_code_prefix,
       c.customer_city            AS city,
       c.customer_state           AS state,
       g.lat,
       g.lng
FROM silver.customers c
LEFT JOIN silver.geolocation g ON g.zip_code_prefix = c.customer_zip_code_prefix;

CREATE TABLE gold.dim_seller AS
SELECT s.seller_id,
       s.seller_zip_code_prefix AS zip_code_prefix,
       s.seller_city            AS city,
       s.seller_state           AS state,
       g.lat,
       g.lng
FROM silver.sellers s
LEFT JOIN silver.geolocation g ON g.zip_code_prefix = s.seller_zip_code_prefix;

CREATE TABLE gold.dim_product AS
SELECT product_id,
       category,                                        -- display label, e.g. 'Health Beauty'
       product_category_name_english AS category_en,
       product_category_name         AS category_pt,
       product_photos_qty            AS photos_qty,
       product_weight_g              AS weight_g,
       product_volume_cm3            AS volume_cm3
FROM silver.products;

-- ── Facts ───────────────────────────────────────────────────────────────
CREATE TABLE gold.fact_orders AS
WITH base AS (
    SELECT o.*,
           c.customer_unique_id,
           (o.is_analysis_window AND NOT o.is_canceled AND o.has_items) AS is_kpi_order
    FROM silver.orders o
    JOIN silver.customers c USING (customer_id)
),
customer_seq AS (           -- per real person, over KPI orders only
    SELECT order_id,
           ROW_NUMBER() OVER w_person_ordered      AS customer_order_number,
           COUNT(*)     OVER w_person              AS customer_total_orders,
           MIN(purchase_month) OVER w_person       AS cohort_month
    FROM base
    WHERE is_kpi_order
    WINDOW w_person         AS (PARTITION BY customer_unique_id),
           w_person_ordered AS (PARTITION BY customer_unique_id ORDER BY order_purchase_timestamp, order_id)
)
SELECT b.order_id,
       b.customer_id,
       b.customer_unique_id,
       b.purchase_date_key,
       b.order_status,
       b.order_purchase_timestamp       AS purchase_ts,
       b.order_approved_at              AS approved_ts,
       b.order_delivered_carrier_date   AS carrier_ts,
       b.order_delivered_customer_date  AS delivered_ts,
       b.order_estimated_delivery_date  AS estimated_delivery_ts,
       b.is_kpi_order,
       b.is_analysis_window,
       b.is_canceled,
       b.is_delivered,
       b.has_items,
       b.has_date_anomaly,
       b.approval_hours,
       b.delivery_days,
       b.estimated_days,
       b.delay_days,
       b.is_late,
       b.delivery_status,
       CASE b.delivery_status                           -- "Sort by column" in Power BI
            WHEN 'On time / early' THEN 1 WHEN '1-3 days late' THEN 2
            WHEN '4-7 days late'   THEN 3 WHEN '8+ days late'  THEN 4 END AS delivery_status_sort,
       b.items_count,
       b.sellers_count,
       b.order_revenue,
       b.order_freight,
       b.order_value,
       b.payment_total,
       b.payment_count,
       b.max_installments,
       b.primary_payment_type,
       s.customer_order_number,                         -- 1 = first purchase
       s.customer_total_orders,
       s.cohort_month,                                  -- YYYY-MM of first KPI order
       (s.customer_order_number > 1)   AS is_repeat_order
FROM base b
LEFT JOIN customer_seq s USING (order_id);

CREATE TABLE gold.fact_order_items AS
SELECT i.order_id,
       i.order_item_id,
       i.product_id,
       i.seller_id,
       o.customer_id,
       o.purchase_date_key,                             -- lets item-level visuals use dim_date directly
       o.is_kpi_order,
       i.shipping_limit_date AS shipping_limit_ts,
       i.price,
       i.freight_value,
       i.item_total
FROM silver.order_items i
JOIN gold.fact_orders o USING (order_id);

CREATE TABLE gold.fact_payments AS
SELECT p.order_id,
       p.payment_sequential,
       o.purchase_date_key,
       o.is_kpi_order,
       p.payment_type,
       p.payment_installments,
       p.payment_value,
       p.is_zero_value
FROM silver.payments p
JOIN gold.fact_orders o USING (order_id);

-- Review text stays in silver (Portuguese, large); gold keeps what dashboards use.
CREATE TABLE gold.fact_reviews AS
SELECT r.order_id,
       o.purchase_date_key,
       o.is_kpi_order,
       r.review_score,
       r.review_sentiment,
       r.has_title,
       r.has_comment,
       r.review_creation_date::date AS review_date,
       r.response_hours
FROM silver.reviews r
JOIN gold.fact_orders o USING (order_id);

-- ── Keys & indexes ──────────────────────────────────────────────────────
ALTER TABLE gold.dim_date         ADD PRIMARY KEY (date_key);
ALTER TABLE gold.dim_customer     ADD PRIMARY KEY (customer_id);
ALTER TABLE gold.dim_seller       ADD PRIMARY KEY (seller_id);
ALTER TABLE gold.dim_product      ADD PRIMARY KEY (product_id);
ALTER TABLE gold.fact_orders      ADD PRIMARY KEY (order_id);
ALTER TABLE gold.fact_order_items ADD PRIMARY KEY (order_id, order_item_id);
ALTER TABLE gold.fact_payments    ADD PRIMARY KEY (order_id, payment_sequential);
ALTER TABLE gold.fact_reviews     ADD PRIMARY KEY (order_id);

ALTER TABLE gold.fact_orders      ADD FOREIGN KEY (customer_id)       REFERENCES gold.dim_customer,
                                  ADD FOREIGN KEY (purchase_date_key) REFERENCES gold.dim_date;
ALTER TABLE gold.fact_order_items ADD FOREIGN KEY (order_id)          REFERENCES gold.fact_orders,
                                  ADD FOREIGN KEY (product_id)        REFERENCES gold.dim_product,
                                  ADD FOREIGN KEY (seller_id)         REFERENCES gold.dim_seller,
                                  ADD FOREIGN KEY (purchase_date_key) REFERENCES gold.dim_date;
ALTER TABLE gold.fact_payments    ADD FOREIGN KEY (order_id)          REFERENCES gold.fact_orders;
ALTER TABLE gold.fact_reviews     ADD FOREIGN KEY (order_id)          REFERENCES gold.fact_orders;

CREATE INDEX ON gold.fact_orders (customer_unique_id);
CREATE INDEX ON gold.fact_orders (purchase_date_key);
CREATE INDEX ON gold.fact_order_items (product_id);
CREATE INDEX ON gold.fact_order_items (seller_id);

COMMENT ON TABLE gold.fact_orders      IS 'One row per order. Filter is_kpi_order = true for headline KPIs.';
COMMENT ON TABLE gold.fact_order_items IS 'One row per order item. Revenue = SUM(price) WHERE is_kpi_order.';
COMMENT ON TABLE gold.fact_payments    IS 'One row per payment; payment_value includes installment interest.';
COMMENT ON TABLE gold.fact_reviews     IS 'One row per order (latest review). Text is in silver.reviews.';
COMMENT ON TABLE gold.dim_customer     IS 'One row per customer_id (per order!). Real person = customer_unique_id.';
COMMENT ON COLUMN gold.fact_orders.is_kpi_order IS 'Analysis window AND NOT canceled AND has items';
