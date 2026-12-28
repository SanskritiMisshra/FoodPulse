-- ============================================================================
-- FoodPulse Phase 3: Staging & Audit Schema DDL (raw -> staging -> validation)
-- ============================================================================
-- Rules enforced:
--   1. `raw` schema is NEVER modified (read-only source for Phase 3).
--   2. Exact PostgreSQL NUMERIC(p,s) for every monetary column (zero FLOAT).
--   3. Original source IDs preserved verbatim as `id` (INTEGER PRIMARY KEY).
--   4. Personal/credential PII stripped at staging boundary; anonymized codes
--      generated for customers, users, and delivery personnel.
--   5. Every documented anomaly preserved visibly via explicit `dq_*` flags
--      plus centralized quarantine in `staging.stg_rejected_records`.
--   6. Timestamps standardized as TIMESTAMP WITHOUT TIME ZONE (explicitly
--      documented local Dhaka operational time; never falsely asserted as UTC).
--   7. `foodpulse_bi_ro` retains ZERO privileges on `staging` and `audit`.

CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS audit;

-- ============================================================================
-- 1. PHASE 3 AUDIT & BATCH-RECOVERY METADATA TABLES (`audit` schema)
-- ============================================================================

CREATE TABLE IF NOT EXISTS audit.staging_batches (
    batch_id             BIGSERIAL PRIMARY KEY,
    phase                VARCHAR(40) NOT NULL DEFAULT 'phase_3_staging',
    started_at           TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    finished_at          TIMESTAMPTZ,
    status               VARCHAR(30) NOT NULL DEFAULT 'RUNNING',
    tables_planned       INTEGER NOT NULL DEFAULT 0,
    tables_completed     INTEGER NOT NULL DEFAULT 0,
    tables_failed        INTEGER NOT NULL DEFAULT 0,
    total_raw_rows       BIGINT NOT NULL DEFAULT 0,
    total_staged_rows    BIGINT NOT NULL DEFAULT 0,
    total_hard_rejected  BIGINT NOT NULL DEFAULT 0,
    total_soft_flagged   BIGINT NOT NULL DEFAULT 0,
    c_free_gib_start     NUMERIC(10,3),
    c_free_gib_end       NUMERIC(10,3),
    d_free_gib_start     NUMERIC(10,3),
    d_free_gib_end       NUMERIC(10,3),
    duration_sec         NUMERIC(10,3),
    notes                TEXT
);

CREATE TABLE IF NOT EXISTS audit.staging_table_logs (
    log_id               BIGSERIAL PRIMARY KEY,
    batch_id             BIGINT NOT NULL REFERENCES audit.staging_batches(batch_id) ON DELETE CASCADE,
    source_table         VARCHAR(100) NOT NULL,
    target_table         VARCHAR(100) NOT NULL,
    raw_row_count        BIGINT NOT NULL DEFAULT 0,
    staged_row_count     BIGINT NOT NULL DEFAULT 0,
    hard_rejected_count  BIGINT NOT NULL DEFAULT 0,
    soft_flagged_count   BIGINT NOT NULL DEFAULT 0,
    reconciled           BOOLEAN NOT NULL DEFAULT FALSE,
    duration_sec         NUMERIC(10,3) NOT NULL DEFAULT 0,
    status               VARCHAR(30) NOT NULL,
    error_message        TEXT,
    executed_at          TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_staging_table_logs_batch
    ON audit.staging_table_logs (batch_id, target_table);

CREATE TABLE IF NOT EXISTS audit.staging_dq_results (
    dq_id                BIGSERIAL PRIMARY KEY,
    batch_id             BIGINT NOT NULL REFERENCES audit.staging_batches(batch_id) ON DELETE CASCADE,
    rule_code            VARCHAR(100) NOT NULL,
    target_table         VARCHAR(100) NOT NULL,
    dimension            VARCHAR(40) NOT NULL,
    severity             VARCHAR(20) NOT NULL,
    rule_type            VARCHAR(30) NOT NULL, -- HARD_GATE or DOCUMENTED_ANOMALY
    total_evaluated      BIGINT NOT NULL DEFAULT 0,
    failed_count         BIGINT NOT NULL DEFAULT 0,
    failure_pct          NUMERIC(8,4) NOT NULL DEFAULT 0,
    status               VARCHAR(30) NOT NULL, -- PASS, FAIL, FLAGGED_ANOMALY
    details              TEXT,
    checked_at           TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_staging_dq_results_batch
    ON audit.staging_dq_results (batch_id, rule_code);

-- ============================================================================
-- 2. REJECTED / QUARANTINED RECORDS TABLE (`staging.stg_rejected_records`)
-- ============================================================================

CREATE TABLE IF NOT EXISTS staging.stg_rejected_records (
    rejection_id         BIGSERIAL PRIMARY KEY,
    batch_id             BIGINT NOT NULL,
    source_table         VARCHAR(100) NOT NULL,
    target_table         VARCHAR(100) NOT NULL,
    source_pk            TEXT NOT NULL,
    rejection_type       VARCHAR(20) NOT NULL CHECK (rejection_type IN ('HARD_REJECT', 'SOFT_QUARANTINE')),
    rule_code            VARCHAR(80) NOT NULL,
    severity             VARCHAR(20) NOT NULL CHECK (severity IN ('CRITICAL', 'HIGH', 'MEDIUM', 'LOW', 'INFO')),
    reason               TEXT NOT NULL,
    raw_snapshot         JSONB NOT NULL,
    quarantined_at       TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_stg_rejected_target_type
    ON staging.stg_rejected_records (target_table, rejection_type, rule_code);

CREATE INDEX IF NOT EXISTS idx_stg_rejected_batch
    ON staging.stg_rejected_records (batch_id);

-- ============================================================================
-- 3. 17 TYPED, QUALITY-FLAGGED STAGING TABLES (PARENT -> CHILD ORDER)
-- ============================================================================

-- 3.1 Branches (PII/street address excluded from downstream BI; kept minimal)
CREATE TABLE IF NOT EXISTS staging.stg_branches (
    id                       INTEGER PRIMARY KEY,
    branch_name              VARCHAR(255) NOT NULL,
    latitude                 NUMERIC(10,7),
    longitude                NUMERIC(10,7),
    is_active                BOOLEAN NOT NULL,
    created_at               TIMESTAMP,
    updated_at               TIMESTAMP,
    dq_valid_coordinates     BOOLEAN NOT NULL DEFAULT TRUE,
    dq_has_any_flag          BOOLEAN NOT NULL DEFAULT FALSE,
    _batch_id                BIGINT NOT NULL,
    _source_table            VARCHAR(100) NOT NULL DEFAULT 'raw.branches',
    _staged_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 3.2 Holidays
CREATE TABLE IF NOT EXISTS staging.stg_holidays (
    id                       INTEGER PRIMARY KEY,
    branch_id                INTEGER NOT NULL,
    holiday_date             DATE NOT NULL,
    reason                   VARCHAR(255),
    is_closed                BOOLEAN NOT NULL,
    dq_has_any_flag          BOOLEAN NOT NULL DEFAULT FALSE,
    _batch_id                BIGINT NOT NULL,
    _source_table            VARCHAR(100) NOT NULL DEFAULT 'raw.holidays',
    _staged_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 3.3 Categories
CREATE TABLE IF NOT EXISTS staging.stg_categories (
    id                       INTEGER PRIMARY KEY,
    category_name            VARCHAR(255) NOT NULL,
    description              TEXT,
    display_order            INTEGER NOT NULL DEFAULT 0,
    is_active                BOOLEAN NOT NULL,
    created_at               TIMESTAMP,
    updated_at               TIMESTAMP,
    dq_has_any_flag          BOOLEAN NOT NULL DEFAULT FALSE,
    _batch_id                BIGINT NOT NULL,
    _source_table            VARCHAR(100) NOT NULL DEFAULT 'raw.categories',
    _staged_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 3.4 Products
CREATE TABLE IF NOT EXISTS staging.stg_products (
    id                       INTEGER PRIMARY KEY,
    category_id              INTEGER NOT NULL,
    product_name             VARCHAR(255) NOT NULL,
    description              TEXT,
    catalog_price            NUMERIC(12,2) NOT NULL CHECK (catalog_price >= 0),
    discounted_price         NUMERIC(12,2) CHECK (discounted_price IS NULL OR discounted_price >= 0),
    has_catalog_discount     BOOLEAN NOT NULL,
    is_seasonal              BOOLEAN NOT NULL,
    is_available             BOOLEAN NOT NULL,
    created_at               TIMESTAMP,
    updated_at               TIMESTAMP,
    dq_discount_exceeds_price BOOLEAN NOT NULL DEFAULT FALSE,
    dq_has_any_flag          BOOLEAN NOT NULL DEFAULT FALSE,
    _batch_id                BIGINT NOT NULL,
    _source_table            VARCHAR(100) NOT NULL DEFAULT 'raw.products',
    _staged_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 3.5 Delivery Zones
CREATE TABLE IF NOT EXISTS staging.stg_delivery_zones (
    id                       INTEGER PRIMARY KEY,
    zone_name                VARCHAR(255) NOT NULL,
    standard_delivery_fee    NUMERIC(12,2) NOT NULL CHECK (standard_delivery_fee >= 0),
    min_order_amount         NUMERIC(12,2) NOT NULL CHECK (min_order_amount >= 0),
    zone_estimated_minutes   INTEGER CHECK (zone_estimated_minutes IS NULL OR zone_estimated_minutes > 0),
    is_active                BOOLEAN NOT NULL,
    dq_has_any_flag          BOOLEAN NOT NULL DEFAULT FALSE,
    _batch_id                BIGINT NOT NULL,
    _source_table            VARCHAR(100) NOT NULL DEFAULT 'raw.delivery_zones',
    _staged_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 3.6 Coupons (preserves stale used_count_raw + actual count + explicit flag)
CREATE TABLE IF NOT EXISTS staging.stg_coupons (
    id                       INTEGER PRIMARY KEY,
    coupon_code              VARCHAR(100) NOT NULL,
    title                    VARCHAR(255),
    description              TEXT,
    discount_type            VARCHAR(20) NOT NULL CHECK (discount_type IN ('percent', 'fixed')),
    discount_value           NUMERIC(12,2) NOT NULL CHECK (discount_value >= 0),
    min_order_amount         NUMERIC(12,2) NOT NULL DEFAULT 0.00 CHECK (min_order_amount >= 0),
    max_discount             NUMERIC(12,2) CHECK (max_discount IS NULL OR max_discount >= 0),
    usage_limit              INTEGER,
    per_customer_limit       INTEGER,
    used_count_raw           INTEGER,
    actual_redemption_count  BIGINT NOT NULL DEFAULT 0,
    start_date               DATE,
    end_date                 DATE,
    is_active                BOOLEAN NOT NULL,
    created_at               TIMESTAMP,
    dq_stale_used_count      BOOLEAN NOT NULL DEFAULT FALSE,
    dq_has_any_flag          BOOLEAN NOT NULL DEFAULT FALSE,
    _batch_id                BIGINT NOT NULL,
    _source_table            VARCHAR(100) NOT NULL DEFAULT 'raw.coupons',
    _staged_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 3.7 Customers (PII STRIPPED: name, phone, email, password_hash, referral_code excluded)
CREATE TABLE IF NOT EXISTS staging.stg_customers (
    id                         INTEGER PRIMARY KEY,
    customer_code              VARCHAR(32) NOT NULL UNIQUE,
    has_phone                  BOOLEAN NOT NULL,
    has_email                  BOOLEAN NOT NULL,
    phone_verified             BOOLEAN NOT NULL,
    email_verified             BOOLEAN NOT NULL,
    loyalty_balance_raw        INTEGER,
    computed_loyalty_earned    BIGINT NOT NULL DEFAULT 0,
    referred_by                INTEGER,
    has_referrer               BOOLEAN NOT NULL,
    first_order_placed_at      TIMESTAMP,
    orders_before_signup_count INTEGER NOT NULL DEFAULT 0,
    created_at                 TIMESTAMP,
    updated_at                 TIMESTAMP,
    dq_stale_loyalty_balance   BOOLEAN NOT NULL DEFAULT FALSE,
    dq_orders_before_signup    BOOLEAN NOT NULL DEFAULT FALSE,
    dq_has_any_flag            BOOLEAN NOT NULL DEFAULT FALSE,
    _batch_id                  BIGINT NOT NULL,
    _source_table              VARCHAR(100) NOT NULL DEFAULT 'raw.customers',
    _staged_at                 TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 3.8 Customer Addresses (PII STRIPPED: recipient_name, recipient_phone, address_line, landmark, instructions excluded)
CREATE TABLE IF NOT EXISTS staging.stg_customer_addresses (
    id                       INTEGER PRIMARY KEY,
    customer_id              INTEGER NOT NULL,
    zone_id                  INTEGER,
    label                    VARCHAR(100),
    area                     VARCHAR(255),
    city                     VARCHAR(255),
    postal_code              VARCHAR(20),
    latitude                 NUMERIC(10,7),
    longitude                NUMERIC(10,7),
    is_default               BOOLEAN NOT NULL,
    created_at               TIMESTAMP,
    dq_valid_coordinates     BOOLEAN NOT NULL DEFAULT TRUE,
    dq_missing_zone          BOOLEAN NOT NULL DEFAULT FALSE,
    dq_has_any_flag          BOOLEAN NOT NULL DEFAULT FALSE,
    _batch_id                BIGINT NOT NULL,
    _source_table            VARCHAR(100) NOT NULL DEFAULT 'raw.customer_addresses',
    _staged_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_stg_customer_addresses_customer
    ON staging.stg_customer_addresses (customer_id);

-- 3.9 Users (PII STRIPPED: name, email, phone, password_hash excluded)
CREATE TABLE IF NOT EXISTS staging.stg_users (
    id                       INTEGER PRIMARY KEY,
    user_code                VARCHAR(32) NOT NULL UNIQUE,
    branch_id                INTEGER,
    role                     VARCHAR(30) NOT NULL CHECK (role IN ('admin', 'manager', 'staff', 'delivery')),
    is_active                BOOLEAN NOT NULL,
    last_login_at            TIMESTAMP,
    created_at               TIMESTAMP,
    updated_at               TIMESTAMP,
    dq_has_any_flag          BOOLEAN NOT NULL DEFAULT FALSE,
    _batch_id                BIGINT NOT NULL,
    _source_table            VARCHAR(100) NOT NULL DEFAULT 'raw.users',
    _staged_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 3.10 Delivery Personnel (PII STRIPPED: vehicle_number, license_number excluded)
CREATE TABLE IF NOT EXISTS staging.stg_delivery_personnel (
    id                       INTEGER PRIMARY KEY,
    agent_code               VARCHAR(32) NOT NULL UNIQUE,
    user_id                  INTEGER NOT NULL,
    vehicle_type             VARCHAR(100),
    availability             VARCHAR(30) CHECK (availability IN ('available', 'busy', 'offline')),
    current_latitude         NUMERIC(10,7),
    current_longitude        NUMERIC(10,7),
    dq_valid_coordinates     BOOLEAN NOT NULL DEFAULT TRUE,
    dq_has_any_flag          BOOLEAN NOT NULL DEFAULT FALSE,
    _batch_id                BIGINT NOT NULL,
    _source_table            VARCHAR(100) NOT NULL DEFAULT 'raw.delivery_personnel',
    _staged_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 3.11 Orders (PII snapshots stripped; exact NUMERIC(12,2) financial pipeline + explicit DQ flags)
CREATE TABLE IF NOT EXISTS staging.stg_orders (
    id                              INTEGER PRIMARY KEY,
    order_number                    VARCHAR(100) NOT NULL,
    customer_id                     INTEGER,
    branch_id                       INTEGER NOT NULL,
    order_type                      VARCHAR(20) NOT NULL CHECK (order_type IN ('dine_in', 'delivery')),
    table_id                        INTEGER,
    address_id                      INTEGER,
    zone_id                         INTEGER,
    coupon_id                       INTEGER,
    status                          VARCHAR(30) NOT NULL CHECK (status IN (
                                        'pending', 'confirmed', 'in_prep', 'ready', 'served',
                                        'out_for_delivery', 'delivered', 'completed', 'cancelled'
                                    )),
    is_completed                    BOOLEAN NOT NULL,
    is_cancelled                    BOOLEAN NOT NULL,
    subtotal_bdt                    NUMERIC(12,2) NOT NULL CHECK (subtotal_bdt >= 0),
    item_discount_bdt               NUMERIC(12,2) NOT NULL DEFAULT 0.00 CHECK (item_discount_bdt >= 0),
    coupon_discount_bdt             NUMERIC(12,2) NOT NULL DEFAULT 0.00 CHECK (coupon_discount_bdt >= 0),
    net_merchandise_revenue_bdt     NUMERIC(12,2) NOT NULL,
    delivery_fee_bdt                NUMERIC(12,2) NOT NULL DEFAULT 0.00 CHECK (delivery_fee_bdt >= 0),
    net_operating_revenue_bdt       NUMERIC(12,2) NOT NULL,
    tax_bdt                         NUMERIC(12,2) NOT NULL DEFAULT 0.00 CHECK (tax_bdt >= 0),
    total_amount_bdt                NUMERIC(12,2) NOT NULL CHECK (total_amount_bdt >= 0),
    loyalty_earned                  INTEGER NOT NULL DEFAULT 0,
    loyalty_used                    INTEGER NOT NULL DEFAULT 0,
    cancellation_reason             TEXT,
    placed_at                       TIMESTAMP NOT NULL,
    completed_at                    TIMESTAMP,
    created_at                      TIMESTAMP,
    updated_at                      TIMESTAMP,
    dq_invalid_channel_status       BOOLEAN NOT NULL DEFAULT FALSE,
    dq_status_history_mismatch      BOOLEAN NOT NULL DEFAULT FALSE,
    dq_delivery_fee_zone_mismatch   BOOLEAN NOT NULL DEFAULT FALSE,
    dq_precedes_customer_created_at BOOLEAN NOT NULL DEFAULT FALSE,
    dq_dine_in_freedel_coupon       BOOLEAN NOT NULL DEFAULT FALSE,
    dq_financial_formula_mismatch   BOOLEAN NOT NULL DEFAULT FALSE,
    dq_has_any_flag                 BOOLEAN NOT NULL DEFAULT FALSE,
    _batch_id                       BIGINT NOT NULL,
    _source_table                   VARCHAR(100) NOT NULL DEFAULT 'raw.orders',
    _staged_at                      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_stg_orders_status_placed
    ON staging.stg_orders (status, placed_at);

CREATE INDEX IF NOT EXISTS idx_stg_orders_branch_placed
    ON staging.stg_orders (branch_id, placed_at);

CREATE INDEX IF NOT EXISTS idx_stg_orders_customer
    ON staging.stg_orders (customer_id);

CREATE INDEX IF NOT EXISTS idx_stg_orders_dq_flagged
    ON staging.stg_orders (dq_has_any_flag) WHERE dq_has_any_flag = TRUE;

-- 3.12 Order Items (exact NUMERIC(12,2) line-item math)
CREATE TABLE IF NOT EXISTS staging.stg_order_items (
    id                       INTEGER PRIMARY KEY,
    order_id                 INTEGER NOT NULL,
    product_id               INTEGER NOT NULL,
    quantity                 INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_bdt           NUMERIC(12,2) NOT NULL CHECK (unit_price_bdt >= 0),
    gross_item_value_bdt     NUMERIC(12,2) NOT NULL CHECK (gross_item_value_bdt >= 0),
    item_discount_bdt        NUMERIC(12,2) NOT NULL DEFAULT 0.00 CHECK (item_discount_bdt >= 0),
    line_subtotal_bdt        NUMERIC(12,2) NOT NULL CHECK (line_subtotal_bdt >= 0),
    has_special_instructions BOOLEAN NOT NULL DEFAULT FALSE,
    dq_line_math_mismatch    BOOLEAN NOT NULL DEFAULT FALSE,
    dq_has_any_flag          BOOLEAN NOT NULL DEFAULT FALSE,
    _batch_id                BIGINT NOT NULL,
    _source_table            VARCHAR(100) NOT NULL DEFAULT 'raw.order_items',
    _staged_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_stg_order_items_order_id
    ON staging.stg_order_items (order_id);

CREATE INDEX IF NOT EXISTS idx_stg_order_items_product_id
    ON staging.stg_order_items (product_id);

-- 3.13 Payments (standardized method_group + exact NUMERIC(12,2))
CREATE TABLE IF NOT EXISTS staging.stg_payments (
    id                        INTEGER PRIMARY KEY,
    order_id                  INTEGER NOT NULL,
    method                    VARCHAR(20) NOT NULL CHECK (method IN ('cash', 'card', 'bkash', 'nagad', 'rocket', 'gateway')),
    method_group              VARCHAR(30) NOT NULL CHECK (method_group IN ('Cash', 'Card', 'Mobile Wallet', 'Gateway')),
    amount_bdt                NUMERIC(12,2) NOT NULL CHECK (amount_bdt >= 0),
    transaction_id            VARCHAR(100),
    status                    VARCHAR(20) NOT NULL CHECK (status IN ('pending', 'paid', 'failed', 'refunded')),
    paid_at                   TIMESTAMP,
    created_at                TIMESTAMP,
    dq_order_amount_mismatch  BOOLEAN NOT NULL DEFAULT FALSE,
    dq_status_order_mismatch  BOOLEAN NOT NULL DEFAULT FALSE,
    dq_has_any_flag           BOOLEAN NOT NULL DEFAULT FALSE,
    _batch_id                 BIGINT NOT NULL,
    _source_table             VARCHAR(100) NOT NULL DEFAULT 'raw.payments',
    _staged_at                TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_stg_payments_order_id
    ON staging.stg_payments (order_id);

CREATE INDEX IF NOT EXISTS idx_stg_payments_status_method
    ON staging.stg_payments (status, method);

-- 3.14 Refunds
CREATE TABLE IF NOT EXISTS staging.stg_refunds (
    id                          INTEGER PRIMARY KEY,
    order_id                    INTEGER NOT NULL,
    payment_id                  INTEGER NOT NULL,
    amount_bdt                  NUMERIC(12,2) NOT NULL CHECK (amount_bdt >= 0),
    reason                      TEXT,
    status                      VARCHAR(20) NOT NULL CHECK (status IN ('requested', 'approved', 'processed', 'rejected')),
    processed_by                INTEGER,
    processed_at                TIMESTAMP,
    created_at                  TIMESTAMP,
    dq_exceeds_payment_amount   BOOLEAN NOT NULL DEFAULT FALSE,
    dq_has_any_flag             BOOLEAN NOT NULL DEFAULT FALSE,
    _batch_id                   BIGINT NOT NULL,
    _source_table               VARCHAR(100) NOT NULL DEFAULT 'raw.refunds',
    _staged_at                  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_stg_refunds_payment_id
    ON staging.stg_refunds (payment_id);

-- 3.15 Coupon Redemptions
CREATE TABLE IF NOT EXISTS staging.stg_coupon_redemptions (
    id                                INTEGER PRIMARY KEY,
    coupon_id                         INTEGER NOT NULL,
    customer_id                       INTEGER NOT NULL,
    order_id                          INTEGER NOT NULL,
    discount_amount_bdt               NUMERIC(12,2) NOT NULL CHECK (discount_amount_bdt >= 0),
    redeemed_at                       TIMESTAMP,
    dq_order_coupon_discount_mismatch BOOLEAN NOT NULL DEFAULT FALSE,
    dq_dine_in_freedel                BOOLEAN NOT NULL DEFAULT FALSE,
    dq_has_any_flag                   BOOLEAN NOT NULL DEFAULT FALSE,
    _batch_id                         BIGINT NOT NULL,
    _source_table                     VARCHAR(100) NOT NULL DEFAULT 'raw.coupon_redemptions',
    _staged_at                        TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_stg_coupon_redemptions_order_id
    ON staging.stg_coupon_redemptions (order_id);

-- 3.16 Deliveries (explicitly flags synthetic zero-variance 45-minute durations)
CREATE TABLE IF NOT EXISTS staging.stg_deliveries (
    id                              INTEGER PRIMARY KEY,
    order_id                        INTEGER NOT NULL,
    delivery_person_id              INTEGER,
    status                          VARCHAR(20) NOT NULL CHECK (status IN ('assigned', 'picked_up', 'on_way', 'delivered', 'failed')),
    assigned_at                     TIMESTAMP,
    picked_up_at                    TIMESTAMP,
    delivered_at                    TIMESTAMP,
    assign_to_pickup_min            NUMERIC(10,2),
    pickup_to_delivered_min         NUMERIC(10,2),
    placed_to_delivered_min         NUMERIC(10,2),
    failure_reason                  TEXT,
    dq_synthetic_constant_duration  BOOLEAN NOT NULL DEFAULT FALSE,
    dq_timestamp_sequence_invalid   BOOLEAN NOT NULL DEFAULT FALSE,
    dq_has_any_flag                 BOOLEAN NOT NULL DEFAULT FALSE,
    _batch_id                       BIGINT NOT NULL,
    _source_table                   VARCHAR(100) NOT NULL DEFAULT 'raw.deliveries',
    _staged_at                      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_stg_deliveries_order_id
    ON staging.stg_deliveries (order_id);

-- 3.17 Reviews (explicitly flags reviews linked to non-completed/cancelled orders)
CREATE TABLE IF NOT EXISTS staging.stg_reviews (
    id                              INTEGER PRIMARY KEY,
    customer_id                     INTEGER NOT NULL,
    product_id                      INTEGER NOT NULL,
    order_id                        INTEGER,
    rating                          INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    has_comment                     BOOLEAN NOT NULL DEFAULT FALSE,
    comment_length                  INTEGER NOT NULL DEFAULT 0,
    is_approved                     BOOLEAN NOT NULL,
    created_at                      TIMESTAMP,
    is_completed_order_review       BOOLEAN NOT NULL DEFAULT FALSE,
    dq_non_completed_order_review   BOOLEAN NOT NULL DEFAULT FALSE,
    dq_has_any_flag                 BOOLEAN NOT NULL DEFAULT FALSE,
    _batch_id                       BIGINT NOT NULL,
    _source_table                   VARCHAR(100) NOT NULL DEFAULT 'raw.reviews',
    _staged_at                      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_stg_reviews_order_id
    ON staging.stg_reviews (order_id);

CREATE INDEX IF NOT EXISTS idx_stg_reviews_product_id
    ON staging.stg_reviews (product_id);

-- ============================================================================
-- 4. LEAST-PRIVILEGE GRANTS (ETL FULL ACCESS; BI READ-ONLY STRICTLY BLOCKED)
-- ============================================================================

GRANT USAGE, CREATE ON SCHEMA staging, audit TO foodpulse_etl;
GRANT SELECT, INSERT, UPDATE, DELETE, TRUNCATE ON ALL TABLES IN SCHEMA staging, audit TO foodpulse_etl;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA staging, audit TO foodpulse_etl;

REVOKE ALL ON SCHEMA staging, audit FROM foodpulse_bi_ro;
REVOKE ALL ON ALL TABLES IN SCHEMA staging, audit FROM foodpulse_bi_ro;
