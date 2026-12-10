-- =====================================================================
-- gold/03_powerbi_role.sql : read-only login for Power BI (least privilege)
-- The password is NOT stored here: etl/build_gold.py sets it from
-- PG_READER_PASSWORD in .env (git-ignored).
-- Grants are re-applied every run because gold is rebuilt from scratch.
-- =====================================================================

DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'powerbi_reader') THEN
        CREATE ROLE powerbi_reader LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE;
    END IF;
    EXECUTE format('GRANT CONNECT ON DATABASE %I TO powerbi_reader', current_database());
END
$$;

GRANT USAGE  ON SCHEMA gold TO powerbi_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA gold TO powerbi_reader;   -- tables AND views
ALTER ROLE powerbi_reader SET search_path = gold;
ALTER ROLE powerbi_reader SET default_transaction_read_only = on;

COMMENT ON ROLE powerbi_reader IS 'Read-only Power BI login: SELECT on schema gold only';
