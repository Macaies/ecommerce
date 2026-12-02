# SQL (PostgreSQL 18)

Run in order against the `olist` database:

| File | Purpose | Status |
|---|---|---|
| `01_create_schema.sql` | Star schema: tables, primary/foreign keys, indexes | ⏳ |
| `02_data_quality_checks.sql` | Row counts, orphan and null checks after loading | ⏳ |
| `03_business_analysis.sql` | One query per business question (CTEs, window functions, cohorts, RFM) | ⏳ |
| `04_views_for_powerbi.sql` | Clean views consumed by the Power BI dashboard | ⏳ |
