-- =====================================================================
-- 00_schemas.sql : medallion layers + ETL operations log
-- Safe to re-run. Executed by every pipeline run (etl/run_pipeline.py).
-- =====================================================================

CREATE SCHEMA IF NOT EXISTS bronze;   -- raw Kaggle CSVs, loaded as-is (all TEXT) + lineage columns
CREATE SCHEMA IF NOT EXISTS silver;   -- cleaned, typed, validated tables (PK/FK)
CREATE SCHEMA IF NOT EXISTS gold;     -- star schema + reporting views (Power BI reads only here)
CREATE SCHEMA IF NOT EXISTS ops;      -- pipeline metadata

COMMENT ON SCHEMA bronze IS 'Medallion bronze: raw source data, unmodified, all TEXT';
COMMENT ON SCHEMA silver IS 'Medallion silver: cleaned and typed tables with PK/FK constraints';
COMMENT ON SCHEMA gold   IS 'Medallion gold: business-ready star schema and views for Power BI';
COMMENT ON SCHEMA ops    IS 'ETL operations metadata (run log)';

-- One row per stage x object per pipeline run: the audit trail of every load.
CREATE TABLE IF NOT EXISTS ops.etl_run_log (
    log_id       BIGSERIAL PRIMARY KEY,
    run_id       UUID        NOT NULL,
    stage        TEXT        NOT NULL,          -- extract | bronze | silver | gold | validate
    object_name  TEXT        NOT NULL,          -- table / file / check name
    rows_in      BIGINT,                        -- rows read from the source of this step
    rows_out     BIGINT,                        -- rows written / present after this step
    status       TEXT        NOT NULL CHECK (status IN ('success', 'failed', 'skipped')),
    message      TEXT,
    started_at   TIMESTAMPTZ NOT NULL,
    finished_at  TIMESTAMPTZ NOT NULL,
    duration_s   NUMERIC(10, 2) GENERATED ALWAYS AS
                 (EXTRACT(EPOCH FROM finished_at - started_at)) STORED
);

CREATE INDEX IF NOT EXISTS ix_etl_run_log_run ON ops.etl_run_log (run_id);
