-- =====================================================================
-- silver/01_tables.sql : cleaned, typed tables with PK / FK constraints
-- Rebuilt on every run by etl/load_silver.py inside ONE transaction:
-- if any load or constraint fails, the previous silver layer stays intact.
-- CASCADE also drops dependent gold objects; the gold stage rebuilds them.
-- =====================================================================

DROP TABLE IF EXISTS silver.reviews, silver.payments, silver.order_items, silver.orders,
                     silver.customers, silver.products, silver.sellers, silver.geolocation,
                     silver.dim_date CASCADE;

-- ── Dimensions / reference ──────────────────────────────────────────────
CREATE TABLE silver.dim_date (
    date_key            INTEGER     PRIMARY KEY,          -- YYYYMMDD
    date                DATE        NOT NULL UNIQUE,
    year                SMALLINT    NOT NULL,
    quarter             SMALLINT    NOT NULL CHECK (quarter BETWEEN 1 AND 4),
    month               SMALLINT    NOT NULL CHECK (month BETWEEN 1 AND 12),
    month_name          TEXT        NOT NULL,
    year_month          CHAR(7)     NOT NULL,             -- YYYY-MM
    iso_week            SMALLINT    NOT NULL,
    week_start          DATE        NOT NULL,             -- Monday
    weekday_num         SMALLINT    NOT NULL CHECK (weekday_num BETWEEN 1 AND 7),
    weekday_name        TEXT        NOT NULL,
    is_weekend          BOOLEAN     NOT NULL,
    is_black_friday     BOOLEAN     NOT NULL,
    is_analysis_window  BOOLEAN     NOT NULL
);

CREATE TABLE silver.geolocation (
    zip_code_prefix     CHAR(5)     PRIMARY KEY,
    lat                 DOUBLE PRECISION NOT NULL,        -- median latitude of the prefix
    lng                 DOUBLE PRECISION NOT NULL,
    city                TEXT        NOT NULL,             -- most common city name
    state               CHAR(2)     NOT NULL
);

-- No FK from customers/sellers zip -> geolocation: some prefixes have no coordinates (documented).
CREATE TABLE silver.customers (
    customer_id               TEXT    PRIMARY KEY,        -- one per ORDER
    customer_unique_id        TEXT    NOT NULL,           -- the real person
    customer_zip_code_prefix  CHAR(5) NOT NULL,
    customer_city             TEXT    NOT NULL,
    customer_state            CHAR(2) NOT NULL
);

CREATE TABLE silver.sellers (
    seller_id               TEXT    PRIMARY KEY,
    seller_zip_code_prefix  CHAR(5) NOT NULL,
    seller_city             TEXT    NOT NULL,
    seller_state            CHAR(2) NOT NULL
);

CREATE TABLE silver.products (
    product_id                     TEXT     PRIMARY KEY,
    product_category_name          TEXT     NOT NULL,     -- PT, 'unknown' if missing
    product_name_length            INTEGER,
    product_description_length     INTEGER,
    product_photos_qty             INTEGER,
    product_weight_g               INTEGER,
    product_length_cm              INTEGER,
    product_height_cm              INTEGER,
    product_width_cm               INTEGER,
    product_category_name_english  TEXT     NOT NULL,
    category                       TEXT     NOT NULL,     -- display label, e.g. 'Health Beauty'
    product_volume_cm3             BIGINT
);

-- ── Facts ───────────────────────────────────────────────────────────────
CREATE TABLE silver.orders (
    order_id                       TEXT        PRIMARY KEY,
    customer_id                    TEXT        NOT NULL REFERENCES silver.customers,
    order_status                   TEXT        NOT NULL,
    order_purchase_timestamp       TIMESTAMP   NOT NULL,
    order_approved_at              TIMESTAMP,
    order_delivered_carrier_date   TIMESTAMP,
    order_delivered_customer_date  TIMESTAMP,
    order_estimated_delivery_date  TIMESTAMP   NOT NULL,
    has_date_anomaly               BOOLEAN     NOT NULL,
    is_delivered                   BOOLEAN     NOT NULL,
    has_missing_delivery_date      BOOLEAN     NOT NULL,
    is_canceled                    BOOLEAN     NOT NULL,
    is_analysis_window             BOOLEAN     NOT NULL,
    approval_hours                 NUMERIC(8,1),
    delivery_days                  NUMERIC(6,1),
    estimated_days                 NUMERIC(6,1),
    delay_days                     INTEGER,
    is_late                        BOOLEAN,               -- NULL when delivery can't be measured
    delivery_status                TEXT,
    purchase_date                  DATE        NOT NULL,
    purchase_date_key              INTEGER     NOT NULL REFERENCES silver.dim_date,
    purchase_year                  SMALLINT    NOT NULL,
    purchase_month                 CHAR(7)     NOT NULL,
    purchase_weekday               TEXT        NOT NULL,
    purchase_hour                  SMALLINT    NOT NULL,
    items_count                    INTEGER     NOT NULL,
    sellers_count                  INTEGER     NOT NULL,
    order_revenue                  NUMERIC(12,2) NOT NULL,  -- SUM(item price): the revenue definition
    order_freight                  NUMERIC(12,2) NOT NULL,
    payment_total                  NUMERIC(12,2),
    payment_count                  INTEGER,
    max_installments               INTEGER,
    primary_payment_type           TEXT,
    has_items                      BOOLEAN     NOT NULL,
    order_value                    NUMERIC(12,2) NOT NULL
);

CREATE TABLE silver.order_items (
    order_id             TEXT          NOT NULL REFERENCES silver.orders,
    order_item_id        SMALLINT      NOT NULL,
    product_id           TEXT          NOT NULL REFERENCES silver.products,
    seller_id            TEXT          NOT NULL REFERENCES silver.sellers,
    shipping_limit_date  TIMESTAMP     NOT NULL,
    price                NUMERIC(10,2) NOT NULL CHECK (price > 0),
    freight_value        NUMERIC(10,2) NOT NULL CHECK (freight_value >= 0),
    item_total           NUMERIC(10,2) NOT NULL,
    PRIMARY KEY (order_id, order_item_id)
);

CREATE TABLE silver.payments (
    order_id              TEXT          NOT NULL REFERENCES silver.orders,
    payment_sequential    SMALLINT      NOT NULL,
    payment_type          TEXT          NOT NULL
                          CHECK (payment_type IN ('credit_card', 'boleto', 'voucher', 'debit_card')),
    payment_installments  SMALLINT      NOT NULL,
    payment_value         NUMERIC(10,2) NOT NULL CHECK (payment_value >= 0),
    is_zero_value         BOOLEAN       NOT NULL,
    PRIMARY KEY (order_id, payment_sequential)
);

CREATE TABLE silver.reviews (
    order_id                 TEXT      PRIMARY KEY REFERENCES silver.orders,
    review_id                TEXT      NOT NULL,          -- not unique in the source
    review_score             SMALLINT  NOT NULL CHECK (review_score BETWEEN 1 AND 5),
    review_comment_title     TEXT      NOT NULL,          -- '' when none
    review_comment_message   TEXT      NOT NULL,
    review_creation_date     TIMESTAMP NOT NULL,
    review_answer_timestamp  TIMESTAMP NOT NULL,
    has_title                BOOLEAN   NOT NULL,
    has_comment              BOOLEAN   NOT NULL,
    review_sentiment         TEXT      NOT NULL CHECK (review_sentiment IN ('Negative', 'Neutral', 'Positive')),
    response_hours           NUMERIC(8,1)
);

-- FK indexes (PostgreSQL doesn't create them automatically)
CREATE INDEX ix_orders_customer       ON silver.orders (customer_id);
CREATE INDEX ix_orders_date           ON silver.orders (purchase_date_key);
CREATE INDEX ix_order_items_product   ON silver.order_items (product_id);
CREATE INDEX ix_order_items_seller    ON silver.order_items (seller_id);
CREATE INDEX ix_customers_unique      ON silver.customers (customer_unique_id);

-- Cleaning decisions per run (replaces data/processed/cleaning_log.csv as the system of record)
CREATE TABLE IF NOT EXISTS ops.cleaning_log (
    run_id        UUID    NOT NULL,
    step_no       SMALLINT NOT NULL,
    table_name    TEXT    NOT NULL,
    step          TEXT    NOT NULL,
    rows_before   BIGINT  NOT NULL,
    rows_after    BIGINT  NOT NULL,
    rows_removed  BIGINT  NOT NULL,
    note          TEXT,
    PRIMARY KEY (run_id, step_no)
);

CREATE TABLE IF NOT EXISTS ops.validation_results (
    run_id   UUID    NOT NULL,
    layer    TEXT    NOT NULL,
    check_name TEXT  NOT NULL,
    passed   BOOLEAN NOT NULL,
    detail   TEXT,
    PRIMARY KEY (run_id, layer, check_name)
);
