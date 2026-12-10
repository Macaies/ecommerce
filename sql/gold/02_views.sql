-- =====================================================================
-- gold/02_views.sql : reporting views for Power BI and quick queries
-- Every view is restricted to is_kpi_order (one KPI definition everywhere).
-- =====================================================================

-- ── Headline KPIs (one row): used by README, Power BI cards and reconciliation ──
CREATE VIEW gold.vw_kpi_summary AS
WITH o AS (
    SELECT f.*, r.review_score
    FROM gold.fact_orders f
    LEFT JOIN gold.fact_reviews r USING (order_id)
    WHERE f.is_kpi_order
)
SELECT ROUND(SUM(order_revenue), 2)                                       AS revenue,
       COUNT(*)                                                           AS orders,
       ROUND(SUM(order_revenue) / COUNT(*), 2)                            AS aov,
       COUNT(DISTINCT customer_unique_id)                                 AS customers,
       ROUND(100.0 * COUNT(DISTINCT customer_unique_id) FILTER (WHERE customer_total_orders > 1)
                   / COUNT(DISTINCT customer_unique_id), 2)               AS repeat_rate_pct,
       ROUND(AVG(delivery_days), 1)                                       AS avg_delivery_days,
       ROUND(100.0 * AVG(is_late::int), 2)                                AS late_rate_pct,
       ROUND(AVG(review_score), 2)                                        AS avg_review_score
FROM o;

-- ── Q1: monthly trend with MoM growth and running total (LAG, window SUM) ──
CREATE VIEW gold.vw_monthly_kpis AS
WITH m AS (
    SELECT to_char(f.purchase_ts, 'YYYY-MM')                              AS year_month,
           date_trunc('month', f.purchase_ts)::date                       AS month_start,
           SUM(f.order_revenue)                                           AS revenue,
           COUNT(*)                                                       AS orders,
           COUNT(DISTINCT f.customer_unique_id)                           AS customers,
           COUNT(DISTINCT f.customer_unique_id) FILTER (WHERE f.customer_order_number = 1) AS new_customers,
           AVG(f.is_late::int)                                            AS late_rate,
           AVG(f.delivery_days)                                           AS avg_delivery_days,
           AVG(r.review_score)                                            AS avg_review_score
    FROM gold.fact_orders f
    LEFT JOIN gold.fact_reviews r USING (order_id)
    WHERE f.is_kpi_order
    GROUP BY 1, 2
)
SELECT year_month,
       month_start,
       ROUND(revenue, 2)                                                  AS revenue,
       orders,
       ROUND(revenue / orders, 2)                                         AS aov,
       customers,
       new_customers,
       customers - new_customers                                          AS returning_customers,
       ROUND(100 * (revenue / LAG(revenue) OVER (ORDER BY month_start) - 1), 2) AS revenue_mom_pct,
       ROUND(SUM(revenue) OVER (ORDER BY month_start), 2)                 AS revenue_running_total,
       ROUND(100 * late_rate, 2)                                          AS late_rate_pct,
       ROUND(avg_delivery_days, 1)                                        AS avg_delivery_days,
       ROUND(avg_review_score, 2)                                         AS avg_review_score
FROM m;

-- ── Q2: category performance (revenue vs satisfaction scatter) ──
CREATE VIEW gold.vw_category_performance AS
WITH order_category AS (   -- order x category grain, so a review isn't counted once per item
    SELECT i.order_id, p.category, SUM(i.price) AS revenue, COUNT(*) AS items
    FROM gold.fact_order_items i
    JOIN gold.dim_product p USING (product_id)
    WHERE i.is_kpi_order
    GROUP BY 1, 2
)
SELECT oc.category,
       ROUND(SUM(oc.revenue), 2)                                          AS revenue,
       ROUND(100 * SUM(oc.revenue) / SUM(SUM(oc.revenue)) OVER (), 2)     AS revenue_share_pct,
       COUNT(*)                                                           AS orders,
       SUM(oc.items)                                                      AS items,
       ROUND(SUM(oc.revenue) / SUM(oc.items), 2)                          AS avg_item_price,
       ROUND(AVG(r.review_score), 2)                                      AS avg_review_score,
       ROUND(100.0 * AVG(o.is_late::int), 2)                              AS late_rate_pct,
       RANK() OVER (ORDER BY SUM(oc.revenue) DESC)                        AS revenue_rank
FROM order_category oc
JOIN gold.fact_orders o USING (order_id)
LEFT JOIN gold.fact_reviews r USING (order_id)
GROUP BY oc.category;

-- ── Q2: seller concentration / Pareto (cumulative window SUM) ──
CREATE VIEW gold.vw_seller_pareto AS
WITH s AS (
    SELECT i.seller_id, SUM(i.price) AS revenue, COUNT(DISTINCT i.order_id) AS orders
    FROM gold.fact_order_items i
    WHERE i.is_kpi_order
    GROUP BY 1
)
SELECT s.seller_id,
       d.state                                                            AS seller_state,
       ROUND(s.revenue, 2)                                                AS revenue,
       s.orders,
       ROW_NUMBER() OVER w                                                AS revenue_rank,
       ROUND(100 * SUM(s.revenue) OVER (w ROWS UNBOUNDED PRECEDING) / SUM(s.revenue) OVER (), 2) AS cumulative_revenue_pct,
       ROUND(100.0 * ROW_NUMBER() OVER w / COUNT(*) OVER (), 2)           AS cumulative_seller_pct
FROM s
JOIN gold.dim_seller d USING (seller_id)
WINDOW w AS (ORDER BY s.revenue DESC, s.seller_id);

-- ── Q3: delivery delay vs review score (the key insight) ──
CREATE VIEW gold.vw_delivery_reviews AS
SELECT f.delivery_status,
       f.delivery_status_sort,
       COUNT(*)                                                           AS orders,
       COUNT(r.review_score)                                              AS reviewed_orders,  -- base of the averages
       ROUND(AVG(r.review_score), 2)                                      AS avg_review_score,
       ROUND(100.0 * AVG((r.review_score <= 2)::int), 2)                  AS negative_review_pct,
       ROUND(AVG(f.delay_days), 1)                                        AS avg_delay_days
FROM gold.fact_orders f
LEFT JOIN gold.fact_reviews r USING (order_id)
WHERE f.is_kpi_order AND f.delivery_status IS NOT NULL
GROUP BY 1, 2;

-- ── Q4: cohort retention (first-purchase month x months since) ──
CREATE VIEW gold.vw_cohort_retention AS
WITH activity AS (
    SELECT DISTINCT customer_unique_id,
           to_date(cohort_month, 'YYYY-MM')         AS cohort_start,
           date_trunc('month', purchase_ts)::date   AS active_month
    FROM gold.fact_orders
    WHERE is_kpi_order
),
cohort_size AS (
    SELECT cohort_start, COUNT(*) AS cohort_customers
    FROM activity
    WHERE active_month = cohort_start
    GROUP BY 1
)
SELECT to_char(a.cohort_start, 'YYYY-MM')                                 AS cohort_month,
       ((EXTRACT(YEAR FROM a.active_month) - EXTRACT(YEAR FROM a.cohort_start)) * 12
        + EXTRACT(MONTH FROM a.active_month) - EXTRACT(MONTH FROM a.cohort_start))::int AS months_since_first,
       COUNT(*)                                                           AS active_customers,
       c.cohort_customers,
       ROUND(100.0 * COUNT(*) / c.cohort_customers, 2)                    AS retention_pct
FROM activity a
JOIN cohort_size c USING (cohort_start)
GROUP BY a.cohort_start, a.active_month, c.cohort_customers;

-- ── Q4: RFM segmentation (NTILE) ──
-- Frequency uses fixed buckets, not NTILE: 97% of customers have exactly 1 order,
-- so quintiles would split identical customers arbitrarily.
CREATE VIEW gold.vw_customer_rfm AS
WITH c AS (
    SELECT customer_unique_id,
           MAX(purchase_ts)     AS last_purchase_ts,
           COUNT(*)             AS frequency,
           SUM(order_revenue)   AS monetary
    FROM gold.fact_orders
    WHERE is_kpi_order
    GROUP BY 1
),
ref AS (SELECT MAX(purchase_ts)::date + 1 AS ref_date FROM gold.fact_orders WHERE is_kpi_order),
scored AS (
    SELECT c.*,
           ref.ref_date - c.last_purchase_ts::date                        AS recency_days,
           NTILE(5) OVER (ORDER BY c.last_purchase_ts)                    AS r_score,   -- 5 = most recent
           CASE WHEN c.frequency = 1 THEN 1 WHEN c.frequency = 2 THEN 4 ELSE 5 END AS f_score,
           NTILE(5) OVER (ORDER BY c.monetary)                            AS m_score    -- 5 = highest spend
    FROM c CROSS JOIN ref
)
SELECT customer_unique_id,
       last_purchase_ts,
       recency_days,
       frequency,
       ROUND(monetary, 2)                                                 AS monetary,
       r_score, f_score, m_score,
       CASE
           WHEN f_score >= 4 AND r_score >= 3 THEN 'Champions'
           WHEN f_score >= 4                  THEN 'Repeat - at risk'
           WHEN r_score >= 4 AND m_score >= 4 THEN 'New - high value'
           WHEN r_score >= 4                  THEN 'New - low value'
           WHEN r_score >= 2 AND m_score >= 4 THEN 'At risk - high value'
           WHEN r_score >= 2                  THEN 'Hibernating'
           ELSE 'Lost'
       END                                                                AS segment
FROM scored;

-- ── Q5: payment behaviour ──
CREATE VIEW gold.vw_payment_behaviour AS
SELECT f.primary_payment_type                                             AS payment_type,
       CASE WHEN f.max_installments <= 1 THEN '1'
            WHEN f.max_installments <= 3 THEN '2-3'
            WHEN f.max_installments <= 6 THEN '4-6'
            ELSE '7+' END                                                 AS installments_bucket,
       COUNT(*)                                                           AS orders,
       ROUND(AVG(f.order_revenue), 2)                                     AS aov,
       ROUND(SUM(f.order_revenue), 2)                                     AS revenue
FROM gold.fact_orders f
WHERE f.is_kpi_order AND f.primary_payment_type IS NOT NULL
GROUP BY 1, 2;
