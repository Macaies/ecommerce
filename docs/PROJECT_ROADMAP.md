# Olist E-Commerce Analytics: Project Roadmap

**Dataset:** [Olist Brazilian E-Commerce](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) (CC BY-NC-SA 4.0)
**Stack:** Python (pandas, statsmodels) → PostgreSQL → Power BI
**Profile script:** `python/01_profile_data.py`

---

## What the data actually looks like (from profiling)

| Table | Rows | Grain / key | Notes |
|---|---|---|---|
| orders | 99,441 | 1 row per order (`order_id`) | 8 statuses; 97% `delivered` |
| order_items | 112,650 | 1 row per item in an order | `price` + `freight_value` live here |
| order_payments | 103,886 | 1 row per payment (an order can have several) | 5 payment types |
| order_reviews | 99,224 | ~1 per order | **814 duplicate `review_id`s, 547 orders with >1 review** |
| customers | 99,441 | 1 row per **order** (`customer_id`) | Real person = `customer_unique_id` (96,096) |
| products | 32,951 | `product_id` | 610 missing categories; column typos (`lenght`) |
| sellers | 3,095 | `seller_id` | |
| geolocation | 1,000,163 | many rows per zip prefix | **261,831 exact duplicate rows** |
| category_translation | 71 | PT → EN | 2 categories missing |

**Findings that shape the whole project:**

1. **Usable window is Jan 2017 – Aug 2018 (20 months).** 2016 has only 329 orders and Nov 2016 is missing entirely. Sep–Oct 2018 have 20 orders, so the export was cut off. Leave both edges out of trends and forecasting, and say so in the README.
2. **Only 3.1% of customers ever order again.** Retention is the biggest business problem in this data, and it should be the headline of your story.
3. **8.1% of delivered orders arrive late.** Linking lateness to review scores is the strongest causal-looking insight in this dataset.
4. **Black Friday (Nov 2017) is a visible spike** (7,544 orders, against about 4,600 in October). Account for it in the forecast.
5. **Money doesn't always reconcile.** 249 orders have items + freight ≠ payments (installment interest and vouchers), and 775 orders have no items at all (mostly canceled or unavailable). Define revenue once and use that definition everywhere.

---

## Step-by-step execution plan

### Phase 0: Setup ✅ (done)
- `.venv` with pandas, statsmodels, sqlalchemy, kaggle; VS Code kernel configured
- Raw data in `data/raw/`, never edited by hand

### Phase 1: Business objective (½ day)

**Scenario:** You're an analyst at Olist, a marketplace that connects small Brazilian sellers to large online stores. The Head of Commercial asks:

> *"Revenue grew strongly in 2017, but are we growing healthily? Where is revenue coming from, why aren't customers coming back, and what should we expect next quarter?"*

**Primary objective:** Find the drivers of revenue growth and the main barriers to customer retention and satisfaction, then forecast revenue for the next 3 months.

**Business questions** (write these in the README; every chart should answer one of them):
1. How have revenue, orders, and AOV trended month by month, and what drives growth: more customers or bigger baskets?
2. Which categories, states, and sellers generate the most revenue, and how concentrated is that revenue (Pareto)?
3. How well does logistics perform (delivery time, late %), and how does it affect review scores?
4. Why is repeat purchase so low? Which cohorts and segments retain best?
5. How do payment behaviors (installments, boleto vs. card) relate to order value?
6. What revenue should we expect over the next 3 months?

**Deliverable:** `docs/business_requirements.md`, one page covering the stakeholder, questions, KPIs, and scope (including the Jan 2017 – Aug 2018 window).

### Phase 2: Data understanding ✅ (mostly done)
- Run `python/01_profile_data.py` and keep the output as `docs/data_profile.md`
- Draw the ER diagram (see Phase 4), using [dbdiagram.io](https://dbdiagram.io) or draw.io

### Phase 3: Data cleaning in Python (2–3 days)

✅ **Done:** `notebooks/01_data_cleaning.ipynb` → writes `data/processed/*.csv` + `cleaning_log.csv`. Re-runnable top to bottom.

| # | Table | Issue | Action |
|---|---|---|---|
| 1 | all | Dates stored as text | `pd.to_datetime` on every timestamp column |
| 2 | orders | 2016 and Sep–Oct 2018 are incomplete | Add `is_analysis_window` flag (keep rows; filter in analysis) |
| 3 | orders | 166 carrier dates before purchase | Flag `has_date_anomaly`; leave these out of delivery-time metrics |
| 4 | orders | 8 delivered orders with no delivery date | Flag; leave out of delivery metrics |
| 5 | orders | Derived fields needed | `delivery_days`, `estimated_days`, `delay_days`, `is_late`, `approval_hours`, purchase year/month/weekday/hour |
| 6 | orders | 775 orders with no items | Keep in orders (useful for cancellation rate); they produce no revenue |
| 7 | order_reviews | 547 orders with multiple reviews | Keep the **latest** review per order (`review_answer_timestamp`) |
| 8 | order_reviews | 59–88% null comments | Fill with `""` and add `has_comment` flag; don't drop rows |
| 9 | products | Typo columns `product_name_lenght`, `product_description_lenght` | Rename to `length` |
| 10 | products | 610 null categories + 2 untranslated | Add the 2 translations manually; fill nulls with `"unknown"` |
| 11 | products | 2 rows with null dimensions | Leave null; add `product_volume_cm3` |
| 12 | order_payments | 3 `not_defined` types, 9 zero-value payments | Investigate; usually voucher-covered or canceled orders. Document what you decide |
| 13 | geolocation | 262k duplicates; many lat/lng per zip | Reduce to **one row per zip prefix** (median lat/lng, most common city/state) |
| 14 | customers/sellers | City names with mixed accents/case | Lowercase, strip, remove accents (`unicodedata`) |
| 15 | all | Validation | Assert unique PKs, no orphan FKs, row counts logged before and after each step |

**Revenue definition:** use `price` (item revenue, i.e. GMV) as the main revenue metric, and `freight_value` as a separate metric. Use `payment_value` only for payment analysis. Write this in the README because interviewers ask about it.

### Phase 4: SQL schema design (1–2 days)

**Database:** PostgreSQL. It's free, widely used, and has a native Power BI connector. Load with `python/02_load_to_postgres.py` using SQLAlchemy.

**Star schema:** two fact tables at different grains, plus shared dimensions.

```
                 dim_date
                    │
dim_customer ── fact_orders ── fact_order_items ── dim_product
                    │                │
              fact_payments      dim_seller
              fact_reviews
                                 dim_geolocation (by zip prefix)
```

| Table | Grain | Key columns |
|---|---|---|
| `fact_order_items` | 1 row per order item | `order_id`, `order_item_id` (PK); `product_id`, `seller_id`, `date_key`; `price`, `freight_value` |
| `fact_orders` | 1 row per order | `order_id` (PK); `customer_id`, `date_key`; status, all timestamps, `delivery_days`, `is_late` |
| `fact_payments` | 1 row per payment | `order_id`, `payment_sequential` (PK); type, installments, value |
| `fact_reviews` | 1 row per order (deduped) | `order_id` (PK); score, has_comment, dates |
| `dim_customer` | 1 row per `customer_id` | + `customer_unique_id`, zip, city, state |
| `dim_product` | 1 row per product | category (PT + EN), dimensions, weight |
| `dim_seller` | 1 row per seller | zip, city, state |
| `dim_geolocation` | 1 row per zip prefix | lat, lng, city, state |
| `dim_date` | 1 row per day 2016-09-01 → 2018-10-31 | year, quarter, month, week, weekday, is_weekend, is_black_friday |

**SQL files** (`sql/`):
- `01_create_schema.sql`: DDL with PKs, FKs, indexes on FK columns
- `02_data_quality_checks.sql`: row counts, orphan checks, null checks
- `03_business_analysis.sql`: one query per business question
- `04_views_for_powerbi.sql`: clean views Power BI reads from (e.g. `vw_monthly_kpis`, `vw_customer_rfm`, `vw_cohort_retention`)

**SQL skills to show** (interviewers look for these):
- CTEs and window functions: `LAG` for MoM growth, `RANK` for top sellers, running totals
- Cohort retention: first-purchase month vs. activity month, using `customer_unique_id`
- RFM segmentation with `NTILE(5)`
- Pareto: cumulative `SUM() OVER (ORDER BY revenue DESC)` / total
- `CASE` bucketing (delivery delay → review score)

### Phase 5: Exploratory analysis in Python (2 days)

Notebook: `notebooks/02_eda.ipynb`

Analyses, in order:
1. Monthly revenue, orders, and AOV trend, with Black Friday annotated
2. Revenue by category (top 15) and Pareto curve
3. Geographic: revenue and orders by state; SP dominance
4. **Delivery delay vs. review score**: the key insight chart
5. Cohort retention heatmap
6. RFM segments: size and revenue share
7. Payments: installments vs. order value; boleto vs. card
8. Seller concentration: what % of sellers drive 80% of revenue

Close each section with a markdown cell: **"Insight → So what → Recommendation."**

### Phase 6: Forecasting (2–3 days)

Notebook: `notebooks/03_forecasting.ipynb`

**Main forecast: weekly revenue, next 12 weeks**
- Why weekly: 20 months gives only 20 monthly points, too few for seasonal models. Weekly gives about 85 points.
- Train: Jan 2017 → May 2018 · Test (holdout): Jun → Aug 2018
- Models, simplest first:
  1. Naive / seasonal-naive baseline (*every model must beat this*)
  2. Moving average
  3. Holt-Winters exponential smoothing (`statsmodels`)
  4. SARIMA (`statsmodels`)
  5. Optional: Prophet with a Black Friday holiday effect (`pip install prophet`)
- Evaluate with MAE, RMSE, and MAPE on the holdout; show a comparison table
- Refit the best model on all data, forecast 12 weeks, and show prediction intervals
- **Be honest about the limitation:** less than 2 years of data means yearly seasonality can't be learned reliably. Saying this is a strength in interviews.

**Secondary opportunities** (pick one as a stretch goal):
- Category-level demand forecast for the top 5 categories (inventory planning)
- Classification: predict whether an order will be late, or get a 1–2 star review (logistic regression or random forest on distance, weight, freight, seller state)

Export forecasts to `exports/forecast_weekly_revenue.csv` for Power BI.

### Phase 7: Power BI dashboard (3–4 days)

Connect to the PostgreSQL views, or to `data/processed/` CSVs if you prefer. Build a model that mirrors the star schema, and mark `dim_date` as the date table.

**Page 1: Executive Overview**
- KPI cards: Revenue, Orders, AOV, Customers, Avg Review, Late %, each with MoM %
- Revenue and orders trend line (monthly)
- Revenue by category (bar, top 10)
- Revenue by state (filled map)
- Slicers: date range, state, category

**Page 2: Customers & Retention**
- New vs. returning customers trend
- Cohort retention matrix (matrix visual + conditional formatting)
- RFM segment treemap: size vs. revenue
- Repeat purchase rate card (3.1%, the headline problem)

**Page 3: Operations & Satisfaction**
- Avg delivery days vs. estimated (trend)
- Late % by seller state → customer state
- **Review score by delay bucket** (on time / 1–3 days / 4–7 / 8+ late)
- Review score distribution

**Page 4: Sellers & Products**
- Pareto chart of seller revenue
- Top 10 sellers table: revenue, orders, avg review, late %
- Category scatter: revenue vs. avg review score

**Page 5: Forecast**
- Actual + forecast line with confidence band
- Model accuracy card (MAPE)
- Text box: assumptions and limitations

**Design rules:** one question per visual, at most 3 colors plus grey, titles that state the insight ("Late orders score 1.7 stars lower") rather than just labeling the chart ("Review by delay"), and tooltips on everything.

**DAX measures** to write (keep them in a `_Measures` table):
`Total Revenue`, `Total Orders`, `AOV`, `Revenue MoM %` (using `DATEADD`), `Revenue YTD` (`TOTALYTD`), `Late Delivery %`, `Avg Review Score`, `Repeat Customer %`, `Revenue Running Total`

### Phase 8: Documentation & GitHub (1–2 days)

See the repository structure below. The README matters more than anything else, because most recruiters will read it and nothing more.

### Phase 9: Interview prep (½ day)

See talking points below. Practice the 2-minute version out loud.

---

## KPIs

| Category | KPI | Definition |
|---|---|---|
| Sales | **Revenue (GMV)** | `SUM(price)` for non-canceled orders |
| Sales | Freight Revenue | `SUM(freight_value)` |
| Sales | Orders | `COUNT(DISTINCT order_id)` |
| Sales | **AOV** | Revenue / Orders |
| Sales | Items per Order | Items / Orders |
| Sales | MoM / YoY Growth % | (This period − prior) / prior |
| Customer | Unique Customers | `COUNT(DISTINCT customer_unique_id)` |
| Customer | **Repeat Purchase Rate** | Customers with ≥2 orders / all customers |
| Customer | Cohort Retention (M1, M3) | % of a cohort ordering again in month N |
| Customer | Customer Lifetime Value (simple) | Avg revenue per unique customer |
| Operations | **Late Delivery %** | Delivered after estimated date / delivered orders |
| Operations | Avg Delivery Days | Purchase → customer delivery |
| Operations | Delivery Estimate Accuracy | Avg (estimated − actual) days |
| Operations | Cancellation Rate | Canceled + unavailable / all orders |
| Satisfaction | **Avg Review Score** | Mean of deduped scores |
| Satisfaction | % Negative Reviews | Score ≤ 2 / all reviews |
| Marketplace | Seller Revenue Concentration | % of sellers producing 80% of revenue |
| Payments | Avg Installments, % Credit Card | From fact_payments |
| Forecast | Forecast MAPE | Holdout accuracy of chosen model |

**Bold** = headline KPIs for the executive page.

---

## GitHub repository structure

```
olist-ecommerce-analytics/
├── README.md                      ← Business problem, key insights, dashboard screenshots, how to run
├── requirements.txt               ← pip freeze from .venv
├── .gitignore                     ← .venv, data/raw, secrets
├── data/
│   ├── raw/                       ← NOT committed (download script instead)
│   └── processed/                 ← small cleaned samples only, or not committed
├── python/
│   ├── 00_download_data.py
│   ├── 01_profile_data.py
│   ├── 02_load_to_postgres.py
│   └── db.py
├── sql/
│   ├── 01_create_schema.sql
│   ├── 02_data_quality_checks.sql
│   ├── 03_business_analysis.sql
│   └── 04_views_for_powerbi.sql
├── notebooks/
│   ├── 01_data_cleaning.ipynb
│   ├── 02_eda.ipynb
│   └── 03_forecasting.ipynb
├── powerbi/
│   └── olist_dashboard.pbix
├── images/                        ← dashboard screenshots, ER diagram, key charts (used in README)
├── exports/                       ← forecast CSVs, summary tables
└── docs/
    ├── PROJECT_ROADMAP.md
    ├── business_requirements.md
    ├── data_profile.md
    └── data_dictionary.md
```

**README outline:**
1. Title + one-line summary + dashboard GIF or screenshot
2. Business problem (3 sentences)
3. **Key insights** (4–5 bullets with numbers) ← put these near the top
4. Recommendations
5. Tech stack and architecture diagram (CSV → Python → PostgreSQL → Power BI)
6. Data model (ER diagram image)
7. Methodology: cleaning decisions, revenue definition, analysis window
8. Forecast results (chart + MAPE)
9. Limitations and next steps
10. How to reproduce

**Commit habits:** commit after each phase with clear messages (`feat: add cohort retention query`). A visible history from start to finish shows real work.

---

## Interview talking points

**The 30-second pitch**
> "I analyzed about 100k orders from Olist, a Brazilian marketplace, end to end: cleaning in Python, a star schema in PostgreSQL, a 5-page Power BI dashboard, and a weekly revenue forecast. The main finding was that growth was almost entirely new-customer acquisition. Only about 3% of customers ever reordered. Late deliveries, which were 8% of orders, were the biggest driver of bad reviews. So my recommendation was to invest in logistics and retention, not just acquisition."

**Questions you should be ready for**

| Question | What to say |
|---|---|
| *"What was the hardest data problem?"* | `customer_id` is per order, not per person. Using it would show 0% repeat customers. I found `customer_unique_id` and rebuilt retention metrics on it. |
| *"How did you define revenue?"* | Item price, excluding freight and canceled orders. Payments differ by installment interest and vouchers on 249 orders, so I kept payment value separate. |
| *"Why did you exclude some dates?"* | 2016 is sparse with a missing month, and Sep–Oct 2018 is a truncated export. Including them would fake a collapse in the trend and break the forecast. |
| *"Why that star schema?"* | Two grains, order and order-item. Putting revenue at item level avoids double-counting when joining to products and sellers. |
| *"How did you validate the forecast?"* | Time-based holdout (never random), compared against a naive baseline, with MAE/MAPE reported. I'm upfront that 20 months can't capture yearly seasonality. |
| *"Correlation vs. causation on delivery → reviews?"* | It's correlational. Next I'd control for category and distance, or recommend an experiment, such as more conservative delivery estimates in one region. |
| *"What would you do with more time?"* | Late-delivery prediction model; NLP on Portuguese review text; seller-level health scoring. |
| *"What business impact would this have?"* | Translate it into money, e.g. "if retention rose from 3% to 6%, at current AOV that's roughly X extra revenue." Calculate X from your own numbers. |

**Habits that make you sound senior:** start with the business question, not the tool; quote specific numbers; mention data-quality decisions without being asked; name the limitations yourself.

---

## Suggested timeline (part-time, ~3 weeks)

| Week | Phases |
|---|---|
| 1 | Business requirements · Cleaning script · PostgreSQL schema + load |
| 2 | SQL analysis + views · EDA notebook · Forecasting |
| 3 | Power BI dashboard · README + screenshots · Interview prep |
