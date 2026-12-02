# 🛒 Olist E-Commerce Analytics

**End-to-end analytics project on ~100k real orders from a Brazilian marketplace (2016 to 2018):**
data cleaning in Python → star schema in PostgreSQL → interactive Power BI dashboard → revenue forecasting.

![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-3.1-150458?logo=pandas&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-18-4169E1?logo=postgresql&logoColor=white)
![Power BI](https://img.shields.io/badge/Power%20BI-Dashboard-F2C811?logo=powerbi&logoColor=black)
![Status](https://img.shields.io/badge/status-in%20progress-orange)

> 🚧 **Work in progress.** Data cleaning is complete; SQL, dashboard and forecasting are underway. See [Project status](#-project-status).

<!-- TODO: add dashboard screenshot when Phase 7 is done
![Dashboard preview](images/dashboard_overview.png)
-->

---

## 📌 Business Problem

Olist connects small Brazilian sellers to large online marketplaces. Revenue grew quickly through 2017, and the commercial team wants to know whether that growth is healthy:

1. **What drives revenue:** more customers, or bigger baskets? Which categories, regions and sellers matter most?
2. **Why don't customers come back?** Which segments retain best?
3. **How does delivery performance affect customer satisfaction?**
4. **What revenue should we expect next quarter?**

Full requirements: [`docs/business_requirements.md`](docs/business_requirements.md)

---

## 💡 Key Insights (so far)

Analysis window: Jan 2017 to Aug 2018, excluding canceled orders.

| Metric | Value |
|---|---|
| Revenue (item GMV) | **R$ 13.45M** |
| Orders | **97,905** |
| Average order value | **R$ 137.37** |
| Unique customers | **94,703** |
| Repeat purchase rate | **3.03%** ⚠️ |
| Late delivery rate | **6.8%** |
| Average review score | **4.12 / 5** |

1. **Growth comes almost entirely from new customers.** Only ~3% of customers ever place a second order, so retention is the largest untapped opportunity.
2. **Late deliveries destroy satisfaction.** Average review drops from **4.29★** (on time) to **1.70★** (8+ days late).

| Delivery | Orders | Avg review |
|---|---:|---:|
| On time / early | 89,001 | 4.29 |
| 1-3 days late | 1,850 | 3.29 |
| 4-7 days late | 1,747 | 2.10 |
| 8+ days late | 2,779 | 1.70 |

*More insights will be added as the SQL analysis and dashboard phases are completed.*

---

## 🏗️ Architecture

```
 Kaggle CSVs ──► Python (pandas) ──► PostgreSQL ──► Power BI
  9 raw tables     clean + validate     star schema     5-page dashboard
                         │
                         └──► statsmodels ──► 12-week revenue forecast
```

## 🗂️ Data Model

Star schema with two fact grains (order and order-item) to avoid double-counting revenue:

```
                    dim_date
                       │
 dim_customer ── fact_orders ──< fact_order_items >── dim_product
                    │    │               │
          fact_payments  fact_reviews    └── dim_seller
```

Column-level documentation: [`docs/data_dictionary.md`](docs/data_dictionary.md)

---

## 🧹 Data Cleaning Highlights

Full notebook: [`notebooks/01_data_cleaning.ipynb`](notebooks/01_data_cleaning.ipynb). All 18 primary-key / foreign-key validation checks pass.

| Issue found | Decision |
|---|---|
| `customer_id` is generated **per order**, not per person | Used `customer_unique_id` for all customer metrics |
| 2016 is sparse; Sep-Oct 2018 is a truncated export | Restricted trend and forecast analysis to Jan 2017 – Aug 2018 |
| 189 orders with impossible timestamps (shipped before purchase) | Flagged and excluded from delivery metrics only |
| 547 orders with multiple reviews | Kept the latest review per order |
| 1M geolocation rows, 262k duplicates | Reduced to one row per zip prefix (19,010) |
| Payments ≠ item totals on 249 orders (installment interest) | Revenue defined as `SUM(price)`; payments analysed separately |
| 610 products without category; 2 untranslated categories | Filled `unknown`; translations added manually |

---

## 📈 Project Status

| Phase | Status |
|---|---|
| 1. Business requirements & roadmap | ✅ Done |
| 2. Data profiling | ✅ Done ([profile](docs/data_profile.md)) |
| 3. Data cleaning & validation | ✅ Done |
| 4. PostgreSQL star schema & load | 🔄 Next |
| 5. SQL business analysis | ⏳ |
| 6. Exploratory analysis | ⏳ |
| 7. Revenue forecasting | ⏳ |
| 8. Power BI dashboard | ⏳ |

Detailed plan: [`docs/PROJECT_ROADMAP.md`](docs/PROJECT_ROADMAP.md)

---

## 📁 Repository Structure

```
├── data/
│   ├── raw/               # Kaggle CSVs (git-ignored, see data/README.md)
│   └── processed/         # Cleaned tables (git-ignored, rebuilt by notebook 01)
├── docs/                  # Roadmap, requirements, data dictionary, data profile
├── notebooks/
│   └── 01_data_cleaning.ipynb
├── python/
│   ├── 00_download_data.py
│   ├── 01_profile_data.py
│   └── db.py              # PostgreSQL connection helper (reads .env)
├── sql/                   # Schema, data-quality checks, analysis queries, views
├── powerbi/               # .pbix dashboard file
├── images/                # Screenshots and charts used in this README
├── exports/               # Forecast outputs and summary tables
├── requirements.txt
└── .env.example           # Template for database credentials
```

---

## ▶️ How to Reproduce

**Prerequisites:** Python 3.14, PostgreSQL 18, a [Kaggle API token](https://www.kaggle.com/settings), Power BI Desktop (for the dashboard).

```powershell
# 1. Clone and create the environment
git clone <this-repo-url>
cd ecommerce
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt

# 2. Configure database credentials
copy .env.example .env      # then edit PG_PASSWORD

# 3. Download the data (~43 MB)
.venv\Scripts\python python\00_download_data.py

# 4. Clean the data: open and run notebooks/01_data_cleaning.ipynb
```

---

## 🛠️ Tech Stack

| Area | Tools |
|---|---|
| Language | Python 3.14, SQL |
| Data processing | pandas, NumPy |
| Database | PostgreSQL 18, SQLAlchemy, psycopg |
| Visualisation | Power BI, matplotlib, seaborn |
| Forecasting | statsmodels (Holt-Winters, SARIMA) |
| Tooling | VS Code, Jupyter, Git |

---

## 📄 License & Data

- **Code:** [MIT License](LICENSE)
- **Data:** [Olist Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), licensed [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). The data is not redistributed in this repository.
