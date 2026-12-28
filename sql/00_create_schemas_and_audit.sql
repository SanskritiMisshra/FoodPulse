-- ============================================================================
-- FoodPulse Phase 2: Database Schemas, Least-Privilege Grants & Audit Tables
-- ============================================================================
-- Executed by foodpulse_admin inside database `foodpulse`.

CREATE SCHEMA IF NOT EXISTS raw AUTHORIZATION foodpulse_admin;
CREATE SCHEMA IF NOT EXISTS staging AUTHORIZATION foodpulse_admin;
CREATE SCHEMA IF NOT EXISTS analytics AUTHORIZATION foodpulse_admin;
CREATE SCHEMA IF NOT EXISTS audit AUTHORIZATION foodpulse_admin;

-- Note: PostgreSQL 15+ already revokes CREATE on `public` from PUBLIC by default.

-- Least-privilege role grants (executed cleanly as non-superuser `foodpulse_admin`)
-- 1. ETL role: read/write across raw, staging, analytics, audit
GRANT USAGE, CREATE ON SCHEMA raw, staging, analytics, audit TO foodpulse_etl;
ALTER DEFAULT PRIVILEGES FOR ROLE foodpulse_admin IN SCHEMA raw, staging, analytics, audit
    GRANT SELECT, INSERT, UPDATE, DELETE, TRUNCATE ON TABLES TO foodpulse_etl;
ALTER DEFAULT PRIVILEGES FOR ROLE foodpulse_admin IN SCHEMA raw, staging, analytics, audit
    GRANT USAGE, SELECT ON SEQUENCES TO foodpulse_etl;

-- 2. BI Read-Only role: analytics schema SELECT ONLY (zero access to PII in raw/staging)
REVOKE ALL ON SCHEMA raw, staging, audit FROM foodpulse_bi_ro;
GRANT USAGE ON SCHEMA analytics TO foodpulse_bi_ro;
ALTER DEFAULT PRIVILEGES FOR ROLE foodpulse_admin IN SCHEMA analytics
    GRANT SELECT ON TABLES TO foodpulse_bi_ro;

-- Audit metadata tables
CREATE TABLE IF NOT EXISTS audit.etl_load_batches (
    batch_id        BIGSERIAL PRIMARY KEY,
    phase           VARCHAR(30) NOT NULL DEFAULT 'phase_2_raw_load',
    started_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    finished_at     TIMESTAMPTZ,
    table_count     INTEGER DEFAULT 0,
    total_rows      BIGINT DEFAULT 0,
    duration_sec    NUMERIC(10,3),
    status          VARCHAR(30) NOT NULL DEFAULT 'RUNNING',
    notes           TEXT
);

CREATE TABLE IF NOT EXISTS audit.etl_load_table_logs (
    log_id          BIGSERIAL PRIMARY KEY,
    batch_id        BIGINT NOT NULL REFERENCES audit.etl_load_batches(batch_id) ON DELETE CASCADE,
    table_name      VARCHAR(100) NOT NULL,
    source_file     VARCHAR(255) NOT NULL,
    source_bytes    BIGINT NOT NULL,
    expected_rows   BIGINT,
    loaded_rows     BIGINT NOT NULL,
    duration_sec    NUMERIC(10,3) NOT NULL,
    rows_per_sec    NUMERIC(12,2),
    status          VARCHAR(30) NOT NULL,
    error_message   TEXT,
    loaded_at       TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_etl_load_table_logs_batch
    ON audit.etl_load_table_logs (batch_id, table_name);

GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA audit TO foodpulse_etl;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA audit TO foodpulse_etl;
