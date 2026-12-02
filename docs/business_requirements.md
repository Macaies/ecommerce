# Business Requirements

## Stakeholder
**Head of Commercial, Olist** (fictional scenario based on real Olist marketplace data)

## Context
Olist is a Brazilian marketplace that lets small sellers list products on large online stores. Orders grew from under 1,000 per month in early 2017 to around 7,000 per month in 2018. Leadership wants to understand whether this growth is sustainable and where to invest next.

## Primary Objective
Identify the drivers of revenue growth and the main barriers to customer retention and satisfaction, and forecast revenue for the next 3 months.

## Business Questions

| # | Question | Analysis | Output |
|---|---|---|---|
| 1 | How have revenue, orders and AOV trended? Is growth driven by more customers or bigger baskets? | Monthly trend, MoM growth, decomposition | Dashboard p.1 |
| 2 | Which categories, states and sellers generate the most revenue, and how concentrated is it? | Ranking, Pareto (80/20) | Dashboard p.1, p.4 |
| 3 | How well does logistics perform, and how does it affect review scores? | Delivery time, late %, review score by delay | Dashboard p.3 |
| 4 | Why is repeat purchase so low? Which cohorts and segments retain best? | Cohort retention, RFM segmentation | Dashboard p.2 |
| 5 | How do payment behaviours relate to order value? | Installments vs. AOV, payment-type mix | SQL analysis |
| 6 | What revenue should we expect in the next 3 months? | Weekly time-series forecast | Dashboard p.5 |

## Headline KPIs
Revenue (GMV) · Orders · AOV · Unique customers · Repeat purchase rate · Late delivery % · Average review score

Full KPI definitions: [`PROJECT_ROADMAP.md`](PROJECT_ROADMAP.md#kpis)

## Definitions
| Term | Definition |
|---|---|
| **Revenue** | `SUM(order_items.price)`, excluding freight and canceled/unavailable orders |
| **Customer** | `customer_unique_id` (not `customer_id`, which is per order) |
| **Late** | Delivered after `order_estimated_delivery_date` (calendar days) |
| **Analysis window** | 2017-01-01 to 2018-08-31 (complete months only) |

## Scope
- **In scope:** orders, items, payments, reviews, customers, sellers, products, geolocation
- **Out of scope:** marketing funnel data (not in dataset), seller onboarding (separate Olist dataset), NLP on Portuguese review text (possible future extension)

## Assumptions & Limitations
- Data is anonymised; company names in reviews are replaced with Game of Thrones house names.
- Only ~20 complete months are available, so yearly seasonality can't be learned reliably by forecasting models.
- Delivery-to-review relationships are correlational, not proven causal.
