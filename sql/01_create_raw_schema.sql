-- ============================================================================
-- FoodPulse Phase 2: Raw Schema DDL (23 ENUMs + 44 Source Tables)
-- Generated deterministically from audited Phase 0 schema_inventory.json
-- ============================================================================
-- Deliberate Raw-Layer Improvements Over Source DDL:
--   1. Scoped under schema `raw` (not `juice_corner`).
--   2. `SERIAL` mapped to `INTEGER` to preserve immutable source IDs verbatim.
--   3. `DECIMAL(p,s)` standardized to PostgreSQL `NUMERIC(p,s)` (zero FLOAT).
--   4. Reserved identifier `settings."group"` explicitly double-quoted.
--   5. Lineage columns (_batch_id, _source_file, _loaded_at) appended with defaults.
--   6. PKs, FKs, UNIQUEs, CHECKs & indexes deferred to 02_add_raw_constraints_and_indexes.sql
--      so bulk COPY ingests 14.49M rows at peak throughput.

CREATE SCHEMA IF NOT EXISTS raw;

-- ---------- 23 CUSTOM ENUM TYPES ----------
DO $$ BEGIN CREATE TYPE raw.ingredient_unit AS ENUM ('kg', 'gram', 'liter', 'ml', 'piece'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE raw.stock_movement_type AS ENUM ('in', 'out', 'adjust', 'waste'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE raw.po_status AS ENUM ('draft', 'sent', 'received', 'cancelled'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE raw.day_of_week AS ENUM ('mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE raw.table_status AS ENUM ('available', 'occupied', 'reserved'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE raw.user_role AS ENUM ('admin', 'manager', 'staff', 'delivery'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE raw.delivery_availability AS ENUM ('available', 'busy', 'offline'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE raw.order_type AS ENUM ('dine_in', 'delivery'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE raw.order_status AS ENUM ('pending', 'confirmed', 'in_prep', 'ready', 'served', 'out_for_delivery', 'delivered', 'completed', 'cancelled'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE raw.delivery_status AS ENUM ('assigned', 'picked_up', 'on_way', 'delivered', 'failed'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE raw.payment_method AS ENUM ('cash', 'card', 'bkash', 'nagad', 'rocket', 'gateway'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE raw.payment_status AS ENUM ('pending', 'paid', 'failed', 'refunded'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE raw.refund_status AS ENUM ('requested', 'approved', 'processed', 'rejected'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE raw.discount_type AS ENUM ('percent', 'fixed'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE raw.otp_purpose AS ENUM ('register', 'login', 'reset'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE raw.loyalty_txn_type AS ENUM ('earn', 'redeem', 'expire', 'adjust'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE raw.referral_status AS ENUM ('pending', 'completed'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE raw.ticket_status AS ENUM ('open', 'pending', 'resolved', 'closed'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE raw.ticket_priority AS ENUM ('low', 'medium', 'high'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE raw.ticket_sender_type AS ENUM ('customer', 'staff'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE raw.notification_recipient_type AS ENUM ('customer', 'staff', 'delivery'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE raw.tokenable_type AS ENUM ('customer', 'user'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE TYPE raw.setting_type AS ENUM ('string', 'number', 'boolean', 'json'); EXCEPTION WHEN duplicate_object THEN NULL; END $$;

-- ---------- 44 RAW SOURCE TABLES ----------
DROP TABLE IF EXISTS raw.branches CASCADE;
CREATE TABLE raw.branches (
    id                       INTEGER NOT NULL,
    name                     VARCHAR(255) NOT NULL,
    address                  TEXT,
    phone                    VARCHAR(50),
    latitude                 NUMERIC(10,7),
    longitude                NUMERIC(10,7),
    is_active                BOOLEAN,
    created_at               TIMESTAMP,
    updated_at               TIMESTAMP,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'branches.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.operating_hours CASCADE;
CREATE TABLE raw.operating_hours (
    id                       INTEGER NOT NULL,
    branch_id                INTEGER NOT NULL,
    day                      raw.day_of_week NOT NULL,
    open_time                TIME,
    close_time               TIME,
    is_closed                BOOLEAN,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'operating_hours.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.holidays CASCADE;
CREATE TABLE raw.holidays (
    id                       INTEGER NOT NULL,
    branch_id                INTEGER NOT NULL,
    holiday_date             DATE NOT NULL,
    reason                   VARCHAR(255),
    is_closed                BOOLEAN,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'holidays.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.categories CASCADE;
CREATE TABLE raw.categories (
    id                       INTEGER NOT NULL,
    name                     VARCHAR(255) NOT NULL,
    description              TEXT,
    display_order            INTEGER,
    is_active                BOOLEAN,
    created_at               TIMESTAMP,
    updated_at               TIMESTAMP,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'categories.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.products CASCADE;
CREATE TABLE raw.products (
    id                       INTEGER NOT NULL,
    category_id              INTEGER NOT NULL,
    name                     VARCHAR(255) NOT NULL,
    description              TEXT,
    price                    NUMERIC(10,2) NOT NULL,
    discounted_price         NUMERIC(10,2),
    is_seasonal              BOOLEAN,
    is_available             BOOLEAN,
    created_at               TIMESTAMP,
    updated_at               TIMESTAMP,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'products.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.product_images CASCADE;
CREATE TABLE raw.product_images (
    id                       INTEGER NOT NULL,
    product_id               INTEGER NOT NULL,
    image_url                VARCHAR(255) NOT NULL,
    is_primary               BOOLEAN,
    display_order            INTEGER,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'product_images.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.ingredients CASCADE;
CREATE TABLE raw.ingredients (
    id                       INTEGER NOT NULL,
    name                     VARCHAR(255) NOT NULL,
    unit                     raw.ingredient_unit NOT NULL,
    current_stock            NUMERIC(10,3),
    reorder_level            NUMERIC(10,3),
    cost_per_unit            NUMERIC(10,2),
    is_active                BOOLEAN,
    created_at               TIMESTAMP,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'ingredients.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.product_ingredients CASCADE;
CREATE TABLE raw.product_ingredients (
    id                       INTEGER NOT NULL,
    product_id               INTEGER NOT NULL,
    ingredient_id            INTEGER NOT NULL,
    quantity                 NUMERIC(10,3) NOT NULL,
    unit                     raw.ingredient_unit,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'product_ingredients.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.suppliers CASCADE;
CREATE TABLE raw.suppliers (
    id                       INTEGER NOT NULL,
    name                     VARCHAR(255) NOT NULL,
    contact_person           VARCHAR(255),
    phone                    VARCHAR(50),
    email                    VARCHAR(255),
    address                  TEXT,
    is_active                BOOLEAN,
    created_at               TIMESTAMP,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'suppliers.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.purchase_orders CASCADE;
CREATE TABLE raw.purchase_orders (
    id                       INTEGER NOT NULL,
    po_number                VARCHAR(100) NOT NULL,
    supplier_id              INTEGER NOT NULL,
    branch_id                INTEGER NOT NULL,
    status                   raw.po_status,
    total_amount             NUMERIC(12,2),
    order_date               DATE,
    expected_date            DATE,
    received_date            DATE,
    notes                    TEXT,
    created_at               TIMESTAMP,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'purchase_orders.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.purchase_order_items CASCADE;
CREATE TABLE raw.purchase_order_items (
    id                       INTEGER NOT NULL,
    purchase_order_id        INTEGER NOT NULL,
    ingredient_id            INTEGER NOT NULL,
    quantity                 NUMERIC(10,3) NOT NULL,
    unit_price               NUMERIC(10,2) NOT NULL,
    subtotal                 NUMERIC(12,2),
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'purchase_order_items.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.users CASCADE;
CREATE TABLE raw.users (
    id                       INTEGER NOT NULL,
    branch_id                INTEGER,
    name                     VARCHAR(255) NOT NULL,
    email                    VARCHAR(255),
    phone                    VARCHAR(50),
    password_hash            VARCHAR(255) NOT NULL,
    role                     raw.user_role NOT NULL,
    is_active                BOOLEAN,
    last_login_at            TIMESTAMP,
    created_at               TIMESTAMP,
    updated_at               TIMESTAMP,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'users.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.stock_movements CASCADE;
CREATE TABLE raw.stock_movements (
    id                       INTEGER NOT NULL,
    ingredient_id            INTEGER NOT NULL,
    branch_id                INTEGER NOT NULL,
    type                     raw.stock_movement_type NOT NULL,
    quantity                 NUMERIC(10,3) NOT NULL,
    reference_type           VARCHAR(100),
    reference_id             INTEGER,
    notes                    TEXT,
    created_by               INTEGER,
    created_at               TIMESTAMP,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'stock_movements.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.dining_tables CASCADE;
CREATE TABLE raw.dining_tables (
    id                       INTEGER NOT NULL,
    branch_id                INTEGER NOT NULL,
    table_number             VARCHAR(50) NOT NULL,
    capacity                 INTEGER,
    status                   raw.table_status,
    qr_code                  VARCHAR(255),
    is_active                BOOLEAN,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'dining_tables.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.delivery_personnel CASCADE;
CREATE TABLE raw.delivery_personnel (
    id                       INTEGER NOT NULL,
    user_id                  INTEGER NOT NULL,
    vehicle_type             VARCHAR(100),
    vehicle_number           VARCHAR(100),
    license_number           VARCHAR(100),
    availability             raw.delivery_availability,
    current_latitude         NUMERIC(10,7),
    current_longitude        NUMERIC(10,7),
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'delivery_personnel.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.customers CASCADE;
CREATE TABLE raw.customers (
    id                       INTEGER NOT NULL,
    name                     VARCHAR(255) NOT NULL,
    phone                    VARCHAR(50),
    email                    VARCHAR(255),
    password_hash            VARCHAR(255),
    phone_verified           BOOLEAN,
    email_verified           BOOLEAN,
    loyalty_balance          INTEGER,
    referral_code            VARCHAR(100),
    referred_by              INTEGER,
    created_at               TIMESTAMP,
    updated_at               TIMESTAMP,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'customers.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.delivery_zones CASCADE;
CREATE TABLE raw.delivery_zones (
    id                       INTEGER NOT NULL,
    name                     VARCHAR(255) NOT NULL,
    delivery_fee             NUMERIC(10,2),
    min_order_amount         NUMERIC(10,2),
    estimated_minutes        INTEGER,
    is_active                BOOLEAN,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'delivery_zones.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.customer_addresses CASCADE;
CREATE TABLE raw.customer_addresses (
    id                       INTEGER NOT NULL,
    customer_id              INTEGER NOT NULL,
    zone_id                  INTEGER,
    label                    VARCHAR(100),
    recipient_name           VARCHAR(255),
    recipient_phone          VARCHAR(50),
    address_line             VARCHAR(255) NOT NULL,
    area                     VARCHAR(255),
    city                     VARCHAR(255),
    postal_code              VARCHAR(20),
    landmark                 VARCHAR(255),
    delivery_instructions    TEXT,
    latitude                 NUMERIC(10,7),
    longitude                NUMERIC(10,7),
    is_default               BOOLEAN,
    created_at               TIMESTAMP,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'customer_addresses.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.otp_verifications CASCADE;
CREATE TABLE raw.otp_verifications (
    id                       INTEGER NOT NULL,
    customer_id              INTEGER,
    phone                    VARCHAR(50) NOT NULL,
    otp_code                 VARCHAR(20) NOT NULL,
    purpose                  raw.otp_purpose NOT NULL,
    expires_at               TIMESTAMP NOT NULL,
    is_used                  BOOLEAN,
    attempts                 INTEGER,
    created_at               TIMESTAMP,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'otp_verifications.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.password_resets CASCADE;
CREATE TABLE raw.password_resets (
    id                       INTEGER NOT NULL,
    email                    VARCHAR(255) NOT NULL,
    token_hash               VARCHAR(255) NOT NULL,
    expires_at               TIMESTAMP NOT NULL,
    is_used                  BOOLEAN,
    created_at               TIMESTAMP,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'password_resets.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.auth_tokens CASCADE;
CREATE TABLE raw.auth_tokens (
    id                       INTEGER NOT NULL,
    tokenable_type           raw.tokenable_type NOT NULL,
    tokenable_id             INTEGER NOT NULL,
    token_hash               VARCHAR(255) NOT NULL,
    device_info              VARCHAR(255),
    ip_address               VARCHAR(50),
    last_used_at             TIMESTAMP,
    expires_at               TIMESTAMP,
    created_at               TIMESTAMP,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'auth_tokens.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.favorites CASCADE;
CREATE TABLE raw.favorites (
    id                       INTEGER NOT NULL,
    customer_id              INTEGER NOT NULL,
    product_id               INTEGER NOT NULL,
    created_at               TIMESTAMP,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'favorites.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.reviews CASCADE;
CREATE TABLE raw.reviews (
    id                       INTEGER NOT NULL,
    customer_id              INTEGER NOT NULL,
    product_id               INTEGER NOT NULL,
    order_id                 INTEGER,
    rating                   INTEGER NOT NULL,
    comment                  TEXT,
    is_approved              BOOLEAN,
    created_at               TIMESTAMP,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'reviews.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.loyalty_transactions CASCADE;
CREATE TABLE raw.loyalty_transactions (
    id                       INTEGER NOT NULL,
    customer_id              INTEGER NOT NULL,
    order_id                 INTEGER,
    type                     raw.loyalty_txn_type NOT NULL,
    points                   INTEGER NOT NULL,
    balance_after            INTEGER,
    description              VARCHAR(255),
    created_at               TIMESTAMP,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'loyalty_transactions.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.referrals CASCADE;
CREATE TABLE raw.referrals (
    id                       INTEGER NOT NULL,
    referrer_id              INTEGER NOT NULL,
    referred_id              INTEGER NOT NULL,
    status                   raw.referral_status,
    reward_points            INTEGER,
    completed_at             TIMESTAMP,
    created_at               TIMESTAMP,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'referrals.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.support_tickets CASCADE;
CREATE TABLE raw.support_tickets (
    id                       INTEGER NOT NULL,
    ticket_number            VARCHAR(100) NOT NULL,
    customer_id              INTEGER NOT NULL,
    order_id                 INTEGER,
    subject                  VARCHAR(255) NOT NULL,
    status                   raw.ticket_status,
    priority                 raw.ticket_priority,
    assigned_to              INTEGER,
    created_at               TIMESTAMP,
    updated_at               TIMESTAMP,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'support_tickets.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.ticket_messages CASCADE;
CREATE TABLE raw.ticket_messages (
    id                       INTEGER NOT NULL,
    ticket_id                INTEGER NOT NULL,
    sender_type              raw.ticket_sender_type NOT NULL,
    sender_id                INTEGER NOT NULL,
    message                  TEXT NOT NULL,
    created_at               TIMESTAMP,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'ticket_messages.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.carts CASCADE;
CREATE TABLE raw.carts (
    id                       INTEGER NOT NULL,
    customer_id              INTEGER NOT NULL,
    updated_at               TIMESTAMP,
    created_at               TIMESTAMP,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'carts.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.cart_items CASCADE;
CREATE TABLE raw.cart_items (
    id                       INTEGER NOT NULL,
    cart_id                  INTEGER NOT NULL,
    product_id               INTEGER NOT NULL,
    quantity                 INTEGER NOT NULL,
    special_instructions     TEXT,
    added_at                 TIMESTAMP,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'cart_items.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.promotions CASCADE;
CREATE TABLE raw.promotions (
    id                       INTEGER NOT NULL,
    title                    VARCHAR(255) NOT NULL,
    description              TEXT,
    discount_type            raw.discount_type NOT NULL,
    discount_value           NUMERIC(10,2) NOT NULL,
    start_date               DATE,
    end_date                 DATE,
    is_active                BOOLEAN,
    created_at               TIMESTAMP,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'promotions.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.product_promotions CASCADE;
CREATE TABLE raw.product_promotions (
    id                       INTEGER NOT NULL,
    product_id               INTEGER NOT NULL,
    promotion_id             INTEGER NOT NULL,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'product_promotions.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.coupons CASCADE;
CREATE TABLE raw.coupons (
    id                       INTEGER NOT NULL,
    code                     VARCHAR(100) NOT NULL,
    title                    VARCHAR(255),
    description              TEXT,
    discount_type            raw.discount_type NOT NULL,
    discount_value           NUMERIC(10,2) NOT NULL,
    min_order_amount         NUMERIC(10,2),
    max_discount             NUMERIC(10,2),
    usage_limit              INTEGER,
    per_customer_limit       INTEGER,
    used_count               INTEGER,
    start_date               DATE,
    end_date                 DATE,
    is_active                BOOLEAN,
    created_at               TIMESTAMP,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'coupons.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.orders CASCADE;
CREATE TABLE raw.orders (
    id                       INTEGER NOT NULL,
    order_number             VARCHAR(100) NOT NULL,
    customer_id              INTEGER,
    branch_id                INTEGER NOT NULL,
    order_type               raw.order_type NOT NULL,
    table_id                 INTEGER,
    address_id               INTEGER,
    coupon_id                INTEGER,
    recipient_name           VARCHAR(255),
    recipient_phone          VARCHAR(50),
    address_snapshot         TEXT,
    delivery_latitude        NUMERIC(10,7),
    delivery_longitude       NUMERIC(10,7),
    status                   raw.order_status,
    subtotal                 NUMERIC(12,2) NOT NULL,
    discount_amount          NUMERIC(10,2),
    coupon_discount          NUMERIC(10,2),
    delivery_fee             NUMERIC(10,2),
    tax                      NUMERIC(10,2),
    total_amount             NUMERIC(12,2) NOT NULL,
    loyalty_earned           INTEGER,
    loyalty_used             INTEGER,
    notes                    TEXT,
    cancellation_reason      TEXT,
    placed_at                TIMESTAMP,
    completed_at             TIMESTAMP,
    created_at               TIMESTAMP,
    updated_at               TIMESTAMP,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'orders.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.order_items CASCADE;
CREATE TABLE raw.order_items (
    id                       INTEGER NOT NULL,
    order_id                 INTEGER NOT NULL,
    product_id               INTEGER NOT NULL,
    quantity                 INTEGER NOT NULL,
    unit_price               NUMERIC(10,2) NOT NULL,
    discount                 NUMERIC(10,2),
    subtotal                 NUMERIC(12,2) NOT NULL,
    special_instructions     TEXT,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'order_items.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.order_status_history CASCADE;
CREATE TABLE raw.order_status_history (
    id                       INTEGER NOT NULL,
    order_id                 INTEGER NOT NULL,
    status                   raw.order_status NOT NULL,
    changed_by               INTEGER,
    notes                    TEXT,
    created_at               TIMESTAMP,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'order_status_history.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.coupon_redemptions CASCADE;
CREATE TABLE raw.coupon_redemptions (
    id                       INTEGER NOT NULL,
    coupon_id                INTEGER NOT NULL,
    customer_id              INTEGER NOT NULL,
    order_id                 INTEGER NOT NULL,
    discount_amount          NUMERIC(10,2) NOT NULL,
    redeemed_at              TIMESTAMP,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'coupon_redemptions.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.payments CASCADE;
CREATE TABLE raw.payments (
    id                       INTEGER NOT NULL,
    order_id                 INTEGER NOT NULL,
    method                   raw.payment_method NOT NULL,
    amount                   NUMERIC(12,2) NOT NULL,
    transaction_id           VARCHAR(100),
    status                   raw.payment_status,
    paid_at                  TIMESTAMP,
    gateway_response         TEXT,
    created_at               TIMESTAMP,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'payments.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.refunds CASCADE;
CREATE TABLE raw.refunds (
    id                       INTEGER NOT NULL,
    order_id                 INTEGER NOT NULL,
    payment_id               INTEGER NOT NULL,
    amount                   NUMERIC(12,2) NOT NULL,
    reason                   TEXT,
    status                   raw.refund_status,
    processed_by             INTEGER,
    processed_at             TIMESTAMP,
    created_at               TIMESTAMP,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'refunds.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.deliveries CASCADE;
CREATE TABLE raw.deliveries (
    id                       INTEGER NOT NULL,
    order_id                 INTEGER NOT NULL,
    delivery_person_id       INTEGER,
    status                   raw.delivery_status,
    assigned_at              TIMESTAMP,
    picked_up_at             TIMESTAMP,
    delivered_at             TIMESTAMP,
    delivery_notes           TEXT,
    failure_reason           TEXT,
    proof_image_url          VARCHAR(255),
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'deliveries.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.delivery_tracking CASCADE;
CREATE TABLE raw.delivery_tracking (
    id                       INTEGER NOT NULL,
    delivery_id              INTEGER NOT NULL,
    latitude                 NUMERIC(10,7) NOT NULL,
    longitude                NUMERIC(10,7) NOT NULL,
    recorded_at              TIMESTAMP NOT NULL,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'delivery_tracking.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.notifications CASCADE;
CREATE TABLE raw.notifications (
    id                       INTEGER NOT NULL,
    recipient_type           raw.notification_recipient_type NOT NULL,
    recipient_id             INTEGER NOT NULL,
    order_id                 INTEGER,
    type                     VARCHAR(100) NOT NULL,
    title                    VARCHAR(255) NOT NULL,
    message                  TEXT,
    is_read                  BOOLEAN,
    sent_at                  TIMESTAMP,
    read_at                  TIMESTAMP,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'notifications.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.banners CASCADE;
CREATE TABLE raw.banners (
    id                       INTEGER NOT NULL,
    branch_id                INTEGER,
    title                    VARCHAR(255),
    image_url                VARCHAR(255) NOT NULL,
    link_url                 VARCHAR(255),
    display_order            INTEGER,
    start_date               DATE,
    end_date                 DATE,
    is_active                BOOLEAN,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'banners.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.activity_logs CASCADE;
CREATE TABLE raw.activity_logs (
    id                       INTEGER NOT NULL,
    user_id                  INTEGER,
    action                   VARCHAR(100) NOT NULL,
    entity_type              VARCHAR(100),
    entity_id                INTEGER,
    old_values               JSONB,
    new_values               JSONB,
    ip_address               VARCHAR(50),
    user_agent               VARCHAR(255),
    created_at               TIMESTAMP,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'activity_logs.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

DROP TABLE IF EXISTS raw.settings CASCADE;
CREATE TABLE raw.settings (
    id                       INTEGER NOT NULL,
    key                      VARCHAR(100) NOT NULL,
    value                    TEXT,
    type                     raw.setting_type,
    "group"                  VARCHAR(100),
    description              VARCHAR(255),
    updated_at               TIMESTAMP,
    _batch_id                BIGINT,
    _source_file             TEXT NOT NULL DEFAULT 'settings.csv',
    _loaded_at               TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

GRANT SELECT, INSERT, UPDATE, DELETE, TRUNCATE ON ALL TABLES IN SCHEMA raw TO foodpulse_etl;
