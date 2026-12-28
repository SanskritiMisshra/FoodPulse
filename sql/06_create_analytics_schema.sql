-- ============================================================================
-- FoodPulse Phase 4: Analytics Star Schema & Audit DDL (`staging -> analytics`)
-- ============================================================================
-- Authoritative Input: `staging` schema (raw & staging remain strictly immutable)
-- Model: 9 Conformed Dimensions (8 essential + 1 justified optional dim_delivery_zone)
--        4 Essential Fact Tables (strictly separated grains; ZERO fact-to-fact FKs)
-- Financial Standard: Exact PostgreSQL NUMERIC(12,2) throughout (ZERO FLOAT)
-- Privacy Standard: ZERO PII columns anywhere in `analytics`

CREATE SCHEMA IF NOT EXISTS analytics;
CREATE SCHEMA IF NOT EXISTS audit;

-- ============================================================================
-- 1. PHASE 4 AUDIT METADATA TABLES (`audit` schema)
-- ============================================================================

CREATE TABLE IF NOT EXISTS audit.analytics_batches (
    batch_id             BIGSERIAL PRIMARY KEY,
    phase                VARCHAR(40) NOT NULL DEFAULT 'phase_4_analytics',
    started_at           TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    finished_at          TIMESTAMPTZ,
    status               VARCHAR(30) NOT NULL DEFAULT 'RUNNING',
    dimensions_loaded    INTEGER NOT NULL DEFAULT 0,
    facts_loaded         INTEGER NOT NULL DEFAULT 0,
    views_created        INTEGER NOT NULL DEFAULT 0,
    total_dimension_rows BIGINT NOT NULL DEFAULT 0,
    total_fact_rows      BIGINT NOT NULL DEFAULT 0,
    c_free_gib_start     NUMERIC(10,3),
    c_free_gib_end       NUMERIC(10,3),
    d_free_gib_start     NUMERIC(10,3),
    d_free_gib_end       NUMERIC(10,3),
    duration_sec         NUMERIC(10,3),
    notes                TEXT
);

CREATE TABLE IF NOT EXISTS audit.analytics_table_logs (
    log_id               BIGSERIAL PRIMARY KEY,
    batch_id             BIGINT NOT NULL REFERENCES audit.analytics_batches(batch_id) ON DELETE CASCADE,
    object_type          VARCHAR(20) NOT NULL CHECK (object_type IN ('DIMENSION', 'FACT', 'VIEW')),
    target_table         VARCHAR(100) NOT NULL,
    source_row_count     BIGINT NOT NULL DEFAULT 0,
    loaded_row_count     BIGINT NOT NULL DEFAULT 0,
    reconciled           BOOLEAN NOT NULL DEFAULT FALSE,
    duration_sec         NUMERIC(10,3) NOT NULL DEFAULT 0,
    status               VARCHAR(30) NOT NULL,
    error_message        TEXT,
    executed_at          TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_analytics_table_logs_batch
    ON audit.analytics_table_logs (batch_id, target_table);

CREATE TABLE IF NOT EXISTS audit.analytics_validation_results (
    val_id               BIGSERIAL PRIMARY KEY,
    batch_id             BIGINT NOT NULL REFERENCES audit.analytics_batches(batch_id) ON DELETE CASCADE,
    check_code           VARCHAR(100) NOT NULL,
    category             VARCHAR(40) NOT NULL,
    target_object        VARCHAR(100) NOT NULL,
    expected_value       TEXT,
    actual_value         TEXT,
    status               VARCHAR(20) NOT NULL CHECK (status IN ('PASS', 'FAIL')),
    details              TEXT,
    checked_at           TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_analytics_val_results_batch
    ON audit.analytics_validation_results (batch_id, check_code);

-- ============================================================================
-- 2. CONFORMED DIMENSION TABLES (9 TABLES)
-- ============================================================================

-- 2.1 dim_date (Static Calendar Spine + -1 Unknown/Pending Sentinel)
CREATE TABLE IF NOT EXISTS analytics.dim_date (
    date_key                INTEGER PRIMARY KEY,
    full_date               DATE UNIQUE,
    calendar_year           SMALLINT NOT NULL,
    calendar_quarter        SMALLINT NOT NULL,
    month_number            SMALLINT NOT NULL,
    month_name              VARCHAR(20) NOT NULL,
    year_month              VARCHAR(10) NOT NULL,
    week_of_year            SMALLINT NOT NULL,
    day_of_month            SMALLINT NOT NULL,
    day_of_week_iso         SMALLINT NOT NULL,
    day_name                VARCHAR(20) NOT NULL,
    is_weekend              BOOLEAN NOT NULL,
    is_holiday              BOOLEAN NOT NULL DEFAULT FALSE,
    holiday_name            VARCHAR(255),
    is_complete_order_month BOOLEAN NOT NULL DEFAULT FALSE,
    is_unknown_sentinel     BOOLEAN NOT NULL DEFAULT FALSE,
    _loaded_at              TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 2.2 dim_restaurant (1-row Single-Brand Conformed Dimension: Juice Corner BD)
CREATE TABLE IF NOT EXISTS analytics.dim_restaurant (
    restaurant_sk            INTEGER PRIMARY KEY,
    restaurant_code          VARCHAR(32) NOT NULL UNIQUE,
    restaurant_name          VARCHAR(255) NOT NULL,
    currency_code            VARCHAR(10) NOT NULL,
    currency_symbol          VARCHAR(10) NOT NULL,
    standard_vat_rate_pct    NUMERIC(5,2) NOT NULL,
    default_delivery_fee_bdt NUMERIC(12,2) NOT NULL,
    active_branch_count      INTEGER NOT NULL,
    is_single_brand_source   BOOLEAN NOT NULL DEFAULT TRUE,
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 2.3 dim_branch (3 Juice Corner BD Branches + -1 Unknown/Unlinked Sentinel, SCD Type 1)
CREATE TABLE IF NOT EXISTS analytics.dim_branch (
    branch_sk                INTEGER PRIMARY KEY,
    branch_bk                INTEGER UNIQUE,
    restaurant_sk            INTEGER NOT NULL,
    branch_name              VARCHAR(255) NOT NULL,
    latitude                 NUMERIC(10,7),
    longitude                NUMERIC(10,7),
    is_active                BOOLEAN NOT NULL,
    is_unknown_sentinel      BOOLEAN NOT NULL DEFAULT FALSE,
    created_at               TIMESTAMP,
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Idempotent schema evolution for W-02 sentinel support on existing installations
ALTER TABLE analytics.dim_branch ALTER COLUMN branch_bk DROP NOT NULL;
ALTER TABLE analytics.dim_branch ADD COLUMN IF NOT EXISTS is_unknown_sentinel BOOLEAN NOT NULL DEFAULT FALSE;

-- 2.4 dim_customer (Privacy-Safe Surrogate Only; ZERO PII; Stale loyalty_balance DROPPED)
CREATE TABLE IF NOT EXISTS analytics.dim_customer (
    customer_sk                 INTEGER PRIMARY KEY,
    customer_bk                 INTEGER UNIQUE,
    customer_code               VARCHAR(32) NOT NULL UNIQUE,
    has_phone                   BOOLEAN NOT NULL,
    has_email                   BOOLEAN NOT NULL,
    phone_verified              BOOLEAN NOT NULL,
    email_verified              BOOLEAN NOT NULL,
    has_referrer                BOOLEAN NOT NULL,
    signup_date_raw             DATE,
    first_order_date            DATE,
    orders_before_signup_count  INTEGER NOT NULL DEFAULT 0,
    dq_orders_before_signup     BOOLEAN NOT NULL DEFAULT FALSE,
    dq_stale_loyalty_balance    BOOLEAN NOT NULL DEFAULT FALSE,
    is_unknown_sentinel         BOOLEAN NOT NULL DEFAULT FALSE,
    _loaded_at                  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 2.5 dim_category (5 Menu Categories, SCD Type 1)
CREATE TABLE IF NOT EXISTS analytics.dim_category (
    category_sk              INTEGER PRIMARY KEY,
    category_bk              INTEGER NOT NULL UNIQUE,
    category_name            VARCHAR(255) NOT NULL,
    description              TEXT,
    display_order            INTEGER NOT NULL DEFAULT 0,
    is_active                BOOLEAN NOT NULL,
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 2.6 dim_product (20 Menu Products, SCD Type 1, Conformed category_sk FK)
CREATE TABLE IF NOT EXISTS analytics.dim_product (
    product_sk               INTEGER PRIMARY KEY,
    product_bk               INTEGER NOT NULL UNIQUE,
    category_sk              INTEGER NOT NULL,
    category_name            VARCHAR(255) NOT NULL,
    category_display_order   INTEGER NOT NULL DEFAULT 0,
    product_name             VARCHAR(255) NOT NULL,
    catalog_price_bdt        NUMERIC(12,2) NOT NULL CHECK (catalog_price_bdt >= 0),
    discounted_price_bdt     NUMERIC(12,2) CHECK (discounted_price_bdt IS NULL OR discounted_price_bdt >= 0),
    has_catalog_discount     BOOLEAN NOT NULL,
    is_seasonal              BOOLEAN NOT NULL,
    is_available             BOOLEAN NOT NULL,
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 2.7 dim_payment_method (6 Payment Channels, Static Dimension)
CREATE TABLE IF NOT EXISTS analytics.dim_payment_method (
    payment_method_sk        INTEGER PRIMARY KEY,
    method_code              VARCHAR(20) NOT NULL UNIQUE,
    method_group             VARCHAR(30) NOT NULL,
    is_digital_payment       BOOLEAN NOT NULL,
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 2.8 dim_coupon (6 Coupons + -1 NO_COUPON Sentinel; Stale used_count DROPPED)
CREATE TABLE IF NOT EXISTS analytics.dim_coupon (
    coupon_sk                INTEGER PRIMARY KEY,
    coupon_bk                INTEGER UNIQUE,
    coupon_code              VARCHAR(100) NOT NULL UNIQUE,
    title                    VARCHAR(255),
    discount_type            VARCHAR(20) NOT NULL,
    discount_value_bdt       NUMERIC(12,2) NOT NULL CHECK (discount_value_bdt >= 0),
    min_order_amount_bdt     NUMERIC(12,2) NOT NULL DEFAULT 0.00 CHECK (min_order_amount_bdt >= 0),
    max_discount_bdt         NUMERIC(12,2) CHECK (max_discount_bdt IS NULL OR max_discount_bdt >= 0),
    start_date               DATE,
    end_date                 DATE,
    is_active                BOOLEAN NOT NULL,
    is_freedel_coupon        BOOLEAN NOT NULL DEFAULT FALSE,
    is_unknown_sentinel      BOOLEAN NOT NULL DEFAULT FALSE,
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 2.9 dim_delivery_zone (Justified Optional: 5 Dhaka Zones + -1 Dine-in/N/A Sentinel)
CREATE TABLE IF NOT EXISTS analytics.dim_delivery_zone (
    zone_sk                     INTEGER PRIMARY KEY,
    zone_bk                     INTEGER UNIQUE,
    zone_name                   VARCHAR(255) NOT NULL,
    standard_delivery_fee_bdt   NUMERIC(12,2) NOT NULL CHECK (standard_delivery_fee_bdt >= 0),
    min_order_amount_bdt        NUMERIC(12,2) NOT NULL CHECK (min_order_amount_bdt >= 0),
    zone_estimated_minutes_ref  INTEGER,
    is_active                   BOOLEAN NOT NULL,
    is_unknown_sentinel         BOOLEAN NOT NULL DEFAULT FALSE,
    _loaded_at                  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- 3. ESSENTIAL FACT TABLES (4 TABLES — STRICTLY SEPARATED GRAINS)
-- ============================================================================

-- 3.1 fact_order (Grain: 1 row per order; 1,000,000 rows; all 9 independent financial fields)
CREATE TABLE IF NOT EXISTS analytics.fact_order (
    order_id                        INTEGER PRIMARY KEY,
    order_number                    VARCHAR(100) NOT NULL UNIQUE,
    placed_date_key                 INTEGER NOT NULL,
    completed_date_key              INTEGER NOT NULL,
    restaurant_sk                   INTEGER NOT NULL,
    branch_sk                       INTEGER NOT NULL,
    customer_sk                     INTEGER NOT NULL,
    zone_sk                         INTEGER NOT NULL,
    coupon_sk                       INTEGER NOT NULL,
    order_type                      VARCHAR(20) NOT NULL CHECK (order_type IN ('dine_in', 'delivery')),
    order_status                    VARCHAR(30) NOT NULL,
    is_completed                    BOOLEAN NOT NULL,
    is_cancelled                    BOOLEAN NOT NULL,
    is_in_flight                    BOOLEAN NOT NULL,
    item_line_count                 INTEGER NOT NULL CHECK (item_line_count >= 0),
    total_units                     INTEGER NOT NULL CHECK (total_units >= 0),
    gross_item_value_bdt            NUMERIC(12,2) NOT NULL CHECK (gross_item_value_bdt >= 0),
    item_discount_bdt               NUMERIC(12,2) NOT NULL CHECK (item_discount_bdt >= 0),
    subtotal_bdt                    NUMERIC(12,2) NOT NULL CHECK (subtotal_bdt >= 0),
    coupon_discount_bdt             NUMERIC(12,2) NOT NULL CHECK (coupon_discount_bdt >= 0),
    net_merchandise_revenue_bdt     NUMERIC(12,2) NOT NULL CHECK (net_merchandise_revenue_bdt >= 0),
    delivery_fee_bdt                NUMERIC(12,2) NOT NULL CHECK (delivery_fee_bdt >= 0),
    net_operating_revenue_bdt       NUMERIC(12,2) NOT NULL CHECK (net_operating_revenue_bdt >= 0),
    stored_vat_bdt                  NUMERIC(12,2) NOT NULL CHECK (stored_vat_bdt >= 0),
    gross_customer_billed_bdt       NUMERIC(12,2) NOT NULL CHECK (gross_customer_billed_bdt >= 0),
    loyalty_earned                  INTEGER NOT NULL DEFAULT 0,
    cancellation_reason             TEXT,
    placed_at                       TIMESTAMP NOT NULL,
    completed_at                    TIMESTAMP,
    dq_invalid_channel_status       BOOLEAN NOT NULL DEFAULT FALSE,
    dq_delivery_fee_zone_mismatch   BOOLEAN NOT NULL DEFAULT FALSE,
    dq_precedes_customer_created_at BOOLEAN NOT NULL DEFAULT FALSE,
    dq_dine_in_freedel_coupon       BOOLEAN NOT NULL DEFAULT FALSE,
    dq_has_any_flag                 BOOLEAN NOT NULL DEFAULT FALSE,
    _batch_id                       BIGINT NOT NULL,
    _loaded_at                      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 3.2 fact_order_item (Grain: 1 row per order line; 2,498,660 rows; NO order-level revenue)
CREATE TABLE IF NOT EXISTS analytics.fact_order_item (
    order_item_id                   INTEGER PRIMARY KEY,
    order_id                        INTEGER NOT NULL,
    placed_date_key                 INTEGER NOT NULL,
    restaurant_sk                   INTEGER NOT NULL,
    branch_sk                       INTEGER NOT NULL,
    customer_sk                     INTEGER NOT NULL,
    product_sk                      INTEGER NOT NULL,
    category_sk                     INTEGER NOT NULL,
    order_type                      VARCHAR(20) NOT NULL CHECK (order_type IN ('dine_in', 'delivery')),
    order_status                    VARCHAR(30) NOT NULL,
    is_completed_order              BOOLEAN NOT NULL,
    quantity                        INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_bdt                  NUMERIC(12,2) NOT NULL CHECK (unit_price_bdt >= 0),
    gross_item_value_bdt            NUMERIC(12,2) NOT NULL CHECK (gross_item_value_bdt >= 0),
    item_discount_bdt               NUMERIC(12,2) NOT NULL CHECK (item_discount_bdt >= 0),
    line_subtotal_bdt               NUMERIC(12,2) NOT NULL CHECK (line_subtotal_bdt >= 0),
    _batch_id                       BIGINT NOT NULL,
    _loaded_at                      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 3.3 fact_payment (Grain: 1 row per payment attempt; 1,000,000 rows; pre-aggregated refunds)
CREATE TABLE IF NOT EXISTS analytics.fact_payment (
    payment_id                      INTEGER PRIMARY KEY,
    order_id                        INTEGER NOT NULL,
    created_date_key                INTEGER NOT NULL,
    paid_date_key                   INTEGER NOT NULL,
    restaurant_sk                   INTEGER NOT NULL,
    branch_sk                       INTEGER NOT NULL,
    customer_sk                     INTEGER NOT NULL,
    payment_method_sk               INTEGER NOT NULL,
    order_status                    VARCHAR(30) NOT NULL,
    payment_status                  VARCHAR(20) NOT NULL CHECK (payment_status IN ('pending', 'paid', 'failed', 'refunded')),
    has_transaction_id              BOOLEAN NOT NULL,
    payment_amount_bdt              NUMERIC(12,2) NOT NULL CHECK (payment_amount_bdt >= 0),
    processed_refund_amount_bdt     NUMERIC(12,2) NOT NULL DEFAULT 0.00 CHECK (processed_refund_amount_bdt >= 0),
    refund_count                    INTEGER NOT NULL DEFAULT 0 CHECK (refund_count >= 0),
    is_paid                         BOOLEAN NOT NULL,
    is_pending                      BOOLEAN NOT NULL,
    is_failed                       BOOLEAN NOT NULL,
    is_refunded                     BOOLEAN NOT NULL,
    paid_at                         TIMESTAMP,
    created_at                      TIMESTAMP,
    _batch_id                       BIGINT NOT NULL,
    _loaded_at                      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 3.4 fact_review (Grain: 1 row per product review; 748,743 rows; NO FK to fact_order)
CREATE TABLE IF NOT EXISTS analytics.fact_review (
    review_id                       INTEGER PRIMARY KEY,
    order_id                        INTEGER,
    review_date_key                 INTEGER NOT NULL,
    restaurant_sk                   INTEGER NOT NULL,
    branch_sk                       INTEGER NOT NULL,
    customer_sk                     INTEGER NOT NULL,
    product_sk                      INTEGER NOT NULL,
    category_sk                     INTEGER NOT NULL,
    parent_order_status             VARCHAR(30),
    rating                          SMALLINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
    has_comment                     BOOLEAN NOT NULL,
    comment_length                  INTEGER NOT NULL DEFAULT 0,
    is_approved                     BOOLEAN NOT NULL,
    is_completed_order_review       BOOLEAN NOT NULL,
    dq_non_completed_order_review   BOOLEAN NOT NULL DEFAULT FALSE,
    created_at                      TIMESTAMP,
    _batch_id                       BIGINT NOT NULL,
    _loaded_at                      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Idempotent constraint update for W-03 (allow zero-item orders in fact_order)
ALTER TABLE analytics.fact_order DROP CONSTRAINT IF EXISTS fact_order_item_line_count_check;
ALTER TABLE analytics.fact_order ADD CONSTRAINT fact_order_item_line_count_check CHECK (item_line_count >= 0);
ALTER TABLE analytics.fact_order DROP CONSTRAINT IF EXISTS fact_order_total_units_check;
ALTER TABLE analytics.fact_order ADD CONSTRAINT fact_order_total_units_check CHECK (total_units >= 0);

-- ============================================================================
-- 4. LEAST-PRIVILEGE GRANTS (ETL FULL ACCESS; BI READ-ONLY ON ANALYTICS ONLY)
-- ============================================================================

GRANT USAGE, CREATE ON SCHEMA analytics, audit TO foodpulse_etl;
GRANT SELECT, INSERT, UPDATE, DELETE, TRUNCATE ON ALL TABLES IN SCHEMA analytics, audit TO foodpulse_etl;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA analytics, audit TO foodpulse_etl;

REVOKE ALL ON SCHEMA raw, staging, audit FROM foodpulse_bi_ro;
REVOKE ALL ON ALL TABLES IN SCHEMA raw, staging, audit FROM foodpulse_bi_ro;
GRANT USAGE ON SCHEMA analytics TO foodpulse_bi_ro;
GRANT SELECT ON ALL TABLES IN SCHEMA analytics TO foodpulse_bi_ro;
