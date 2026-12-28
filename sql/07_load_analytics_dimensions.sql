-- ============================================================================
-- FoodPulse Phase 4: Idempotent Dimension Load (`staging -> analytics.dim_*`)
-- ============================================================================
-- Uses deterministic surrogate keys + ON CONFLICT DO UPDATE so dimensions can
-- be safely refreshed idempotently even while all fact Foreign Keys are active.

-- 1. analytics.dim_date (2025-11-01 to 2026-12-31 + -1 Unknown/Pending sentinel)
INSERT INTO analytics.dim_date (
    date_key, full_date, calendar_year, calendar_quarter, month_number,
    month_name, year_month, week_of_year, day_of_month, day_of_week_iso,
    day_name, is_weekend, is_holiday, holiday_name, is_complete_order_month,
    is_unknown_sentinel, _loaded_at
)
VALUES (
    -1, NULL, 0, 0, 0,
    'Unknown', '0000-00', 0, 0, 0,
    'Unknown', FALSE, FALSE, NULL, FALSE,
    TRUE, CURRENT_TIMESTAMP
)
ON CONFLICT (date_key) DO UPDATE SET
    month_name              = EXCLUDED.month_name,
    is_unknown_sentinel     = EXCLUDED.is_unknown_sentinel,
    _loaded_at              = CURRENT_TIMESTAMP;

WITH holiday_dates AS (
    SELECT DISTINCT
        holiday_date,
        MIN(reason) AS holiday_name
    FROM staging.stg_holidays
    GROUP BY holiday_date
),
spine AS (
    SELECT d::DATE AS dt
    FROM generate_series('2025-11-01'::DATE, '2026-12-31'::DATE, '1 day'::INTERVAL) AS gs(d)
)
INSERT INTO analytics.dim_date (
    date_key, full_date, calendar_year, calendar_quarter, month_number,
    month_name, year_month, week_of_year, day_of_month, day_of_week_iso,
    day_name, is_weekend, is_holiday, holiday_name, is_complete_order_month,
    is_unknown_sentinel, _loaded_at
)
SELECT
    TO_CHAR(s.dt, 'YYYYMMDD')::INTEGER                      AS date_key,
    s.dt                                                    AS full_date,
    EXTRACT(YEAR FROM s.dt)::SMALLINT                       AS calendar_year,
    EXTRACT(QUARTER FROM s.dt)::SMALLINT                    AS calendar_quarter,
    EXTRACT(MONTH FROM s.dt)::SMALLINT                      AS month_number,
    TRIM(TO_CHAR(s.dt, 'Month'))                            AS month_name,
    TO_CHAR(s.dt, 'YYYY-MM')                                AS year_month,
    EXTRACT(WEEK FROM s.dt)::SMALLINT                       AS week_of_year,
    EXTRACT(DAY FROM s.dt)::SMALLINT                        AS day_of_month,
    EXTRACT(ISODOW FROM s.dt)::SMALLINT                     AS day_of_week_iso,
    TRIM(TO_CHAR(s.dt, 'Day'))                              AS day_name,
    (EXTRACT(ISODOW FROM s.dt) IN (6, 7))                   AS is_weekend,
    (h.holiday_date IS NOT NULL)                            AS is_holiday,
    h.holiday_name                                          AS holiday_name,
    (TO_CHAR(s.dt, 'YYYY-MM') IN ('2026-02', '2026-03', '2026-04', '2026-05')) AS is_complete_order_month,
    FALSE                                                   AS is_unknown_sentinel,
    CURRENT_TIMESTAMP
FROM spine s
LEFT JOIN holiday_dates h ON h.holiday_date = s.dt
ON CONFLICT (date_key) DO UPDATE SET
    is_holiday              = EXCLUDED.is_holiday,
    holiday_name            = EXCLUDED.holiday_name,
    is_complete_order_month = EXCLUDED.is_complete_order_month,
    is_weekend              = EXCLUDED.is_weekend,
    _loaded_at              = CURRENT_TIMESTAMP;

-- 2. analytics.dim_restaurant (Single-brand verified from read-only raw.settings + staging.stg_branches)
WITH brand_meta AS (
    SELECT
        COALESCE(MAX(value) FILTER (WHERE key = 'store_name'), 'Juice Corner BD')            AS store_name,
        COALESCE(MAX(value) FILTER (WHERE key = 'currency_symbol'), '৳')                    AS currency_symbol,
        COALESCE((MAX(value) FILTER (WHERE key = 'tax_percentage'))::NUMERIC(5,2), 5.00)    AS vat_pct,
        COALESCE((MAX(value) FILTER (WHERE key = 'default_delivery_fee'))::NUMERIC(12,2), 50.00) AS def_fee
    FROM raw.settings
),
branch_cnt AS (
    SELECT COUNT(*) FILTER (WHERE is_active = TRUE)::INTEGER AS active_branches
    FROM staging.stg_branches
)
INSERT INTO analytics.dim_restaurant (
    restaurant_sk, restaurant_code, restaurant_name, currency_code,
    currency_symbol, standard_vat_rate_pct, default_delivery_fee_bdt,
    active_branch_count, is_single_brand_source, _loaded_at
)
SELECT
    1,
    'REST-001',
    bm.store_name,
    'BDT',
    bm.currency_symbol,
    bm.vat_pct,
    bm.def_fee,
    bc.active_branches,
    TRUE,
    CURRENT_TIMESTAMP
FROM brand_meta bm
CROSS JOIN branch_cnt bc
ON CONFLICT (restaurant_sk) DO UPDATE SET
    restaurant_name          = EXCLUDED.restaurant_name,
    currency_symbol          = EXCLUDED.currency_symbol,
    standard_vat_rate_pct    = EXCLUDED.standard_vat_rate_pct,
    default_delivery_fee_bdt = EXCLUDED.default_delivery_fee_bdt,
    active_branch_count      = EXCLUDED.active_branch_count,
    _loaded_at               = CURRENT_TIMESTAMP;

-- 3. analytics.dim_branch (SCD Type 1 + -1 Unknown/Unlinked Branch Sentinel for W-02)
INSERT INTO analytics.dim_branch (
    branch_sk, branch_bk, restaurant_sk, branch_name,
    latitude, longitude, is_active, is_unknown_sentinel, created_at, _loaded_at
)
VALUES (
    -1, NULL, 1, 'Unknown / Unlinked Branch',
    NULL, NULL, FALSE, TRUE, NULL, CURRENT_TIMESTAMP
)
ON CONFLICT (branch_sk) DO UPDATE SET
    branch_name         = EXCLUDED.branch_name,
    is_unknown_sentinel = TRUE,
    _loaded_at          = CURRENT_TIMESTAMP;

INSERT INTO analytics.dim_branch (
    branch_sk, branch_bk, restaurant_sk, branch_name,
    latitude, longitude, is_active, is_unknown_sentinel, created_at, _loaded_at
)
SELECT
    id, id, 1, branch_name,
    latitude, longitude, is_active, FALSE, created_at, CURRENT_TIMESTAMP
FROM staging.stg_branches
ON CONFLICT (branch_sk) DO UPDATE SET
    branch_name         = EXCLUDED.branch_name,
    latitude            = EXCLUDED.latitude,
    longitude           = EXCLUDED.longitude,
    is_active           = EXCLUDED.is_active,
    is_unknown_sentinel = FALSE,
    _loaded_at          = CURRENT_TIMESTAMP;

-- 4. analytics.dim_customer (Privacy-safe surrogate only; ZERO PII; stale loyalty_balance dropped)
INSERT INTO analytics.dim_customer (
    customer_sk, customer_bk, customer_code, has_phone, has_email,
    phone_verified, email_verified, has_referrer, signup_date_raw,
    first_order_date, orders_before_signup_count, dq_orders_before_signup,
    dq_stale_loyalty_balance, is_unknown_sentinel, _loaded_at
)
VALUES (
    -1, NULL, 'CUST-UNKNOWN', FALSE, FALSE,
    FALSE, FALSE, FALSE, NULL,
    NULL, 0, FALSE,
    FALSE, TRUE, CURRENT_TIMESTAMP
)
ON CONFLICT (customer_sk) DO UPDATE SET
    is_unknown_sentinel = TRUE,
    _loaded_at          = CURRENT_TIMESTAMP;

INSERT INTO analytics.dim_customer (
    customer_sk, customer_bk, customer_code, has_phone, has_email,
    phone_verified, email_verified, has_referrer, signup_date_raw,
    first_order_date, orders_before_signup_count, dq_orders_before_signup,
    dq_stale_loyalty_balance, is_unknown_sentinel, _loaded_at
)
SELECT
    id, id, customer_code, has_phone, has_email,
    phone_verified, email_verified, has_referrer,
    created_at::DATE,
    first_order_placed_at::DATE,
    orders_before_signup_count,
    dq_orders_before_signup,
    dq_stale_loyalty_balance,
    FALSE,
    CURRENT_TIMESTAMP
FROM staging.stg_customers
ON CONFLICT (customer_sk) DO UPDATE SET
    customer_code              = EXCLUDED.customer_code,
    has_phone                  = EXCLUDED.has_phone,
    has_email                  = EXCLUDED.has_email,
    phone_verified             = EXCLUDED.phone_verified,
    email_verified             = EXCLUDED.email_verified,
    has_referrer               = EXCLUDED.has_referrer,
    signup_date_raw            = EXCLUDED.signup_date_raw,
    first_order_date           = EXCLUDED.first_order_date,
    orders_before_signup_count = EXCLUDED.orders_before_signup_count,
    dq_orders_before_signup    = EXCLUDED.dq_orders_before_signup,
    dq_stale_loyalty_balance   = EXCLUDED.dq_stale_loyalty_balance,
    _loaded_at                 = CURRENT_TIMESTAMP;

-- 5. analytics.dim_category (SCD Type 1)
INSERT INTO analytics.dim_category (
    category_sk, category_bk, category_name, description,
    display_order, is_active, _loaded_at
)
SELECT
    id, id, category_name, description,
    display_order, is_active, CURRENT_TIMESTAMP
FROM staging.stg_categories
ON CONFLICT (category_sk) DO UPDATE SET
    category_name = EXCLUDED.category_name,
    description   = EXCLUDED.description,
    display_order = EXCLUDED.display_order,
    is_active     = EXCLUDED.is_active,
    _loaded_at    = CURRENT_TIMESTAMP;

-- 6. analytics.dim_product (SCD Type 1, linked to dim_category)
INSERT INTO analytics.dim_product (
    product_sk, product_bk, category_sk, category_name, category_display_order,
    product_name, catalog_price_bdt, discounted_price_bdt, has_catalog_discount,
    is_seasonal, is_available, _loaded_at
)
SELECT
    p.id, p.id, p.category_id, c.category_name, c.display_order,
    p.product_name, p.catalog_price, p.discounted_price, p.has_catalog_discount,
    p.is_seasonal, p.is_available, CURRENT_TIMESTAMP
FROM staging.stg_products p
JOIN staging.stg_categories c ON c.id = p.category_id
ON CONFLICT (product_sk) DO UPDATE SET
    category_sk            = EXCLUDED.category_sk,
    category_name          = EXCLUDED.category_name,
    category_display_order = EXCLUDED.category_display_order,
    product_name           = EXCLUDED.product_name,
    catalog_price_bdt      = EXCLUDED.catalog_price_bdt,
    discounted_price_bdt   = EXCLUDED.discounted_price_bdt,
    has_catalog_discount   = EXCLUDED.has_catalog_discount,
    is_seasonal            = EXCLUDED.is_seasonal,
    is_available           = EXCLUDED.is_available,
    _loaded_at             = CURRENT_TIMESTAMP;

-- 7. analytics.dim_payment_method (Deterministic Static Enum Dimension)
INSERT INTO analytics.dim_payment_method (
    payment_method_sk, method_code, method_group, is_digital_payment, _loaded_at
)
SELECT
    CASE method
        WHEN 'cash'    THEN 1
        WHEN 'card'    THEN 2
        WHEN 'bkash'   THEN 3
        WHEN 'nagad'   THEN 4
        WHEN 'rocket'  THEN 5
        WHEN 'gateway' THEN 6
    END AS payment_method_sk,
    method,
    method_group,
    (method <> 'cash'),
    CURRENT_TIMESTAMP
FROM (
    SELECT DISTINCT method, method_group
    FROM staging.stg_payments
) pm
ON CONFLICT (payment_method_sk) DO UPDATE SET
    method_code        = EXCLUDED.method_code,
    method_group       = EXCLUDED.method_group,
    is_digital_payment = EXCLUDED.is_digital_payment,
    _loaded_at         = CURRENT_TIMESTAMP;

-- 8. analytics.dim_coupon (6 Coupons + -1 NO_COUPON Sentinel; stale used_count DROPPED)
INSERT INTO analytics.dim_coupon (
    coupon_sk, coupon_bk, coupon_code, title, discount_type,
    discount_value_bdt, min_order_amount_bdt, max_discount_bdt,
    start_date, end_date, is_active, is_freedel_coupon, is_unknown_sentinel, _loaded_at
)
VALUES (
    -1, NULL, 'NO_COUPON', 'No Coupon Applied', 'none',
    0.00, 0.00, NULL,
    NULL, NULL, TRUE, FALSE, TRUE, CURRENT_TIMESTAMP
)
ON CONFLICT (coupon_sk) DO UPDATE SET
    is_unknown_sentinel = TRUE,
    _loaded_at          = CURRENT_TIMESTAMP;

INSERT INTO analytics.dim_coupon (
    coupon_sk, coupon_bk, coupon_code, title, discount_type,
    discount_value_bdt, min_order_amount_bdt, max_discount_bdt,
    start_date, end_date, is_active, is_freedel_coupon, is_unknown_sentinel, _loaded_at
)
SELECT
    id, id, coupon_code, title, discount_type,
    discount_value, min_order_amount, max_discount,
    start_date, end_date, is_active, (coupon_code = 'FREEDEL'), FALSE, CURRENT_TIMESTAMP
FROM staging.stg_coupons
ON CONFLICT (coupon_sk) DO UPDATE SET
    coupon_code          = EXCLUDED.coupon_code,
    title                = EXCLUDED.title,
    discount_type        = EXCLUDED.discount_type,
    discount_value_bdt   = EXCLUDED.discount_value_bdt,
    min_order_amount_bdt = EXCLUDED.min_order_amount_bdt,
    max_discount_bdt     = EXCLUDED.max_discount_bdt,
    start_date           = EXCLUDED.start_date,
    end_date             = EXCLUDED.end_date,
    is_active            = EXCLUDED.is_active,
    is_freedel_coupon    = EXCLUDED.is_freedel_coupon,
    _loaded_at           = CURRENT_TIMESTAMP;

-- 9. analytics.dim_delivery_zone (Justified Optional: 5 Dhaka Zones + -1 Dine-in/N/A Sentinel)
INSERT INTO analytics.dim_delivery_zone (
    zone_sk, zone_bk, zone_name, standard_delivery_fee_bdt,
    min_order_amount_bdt, zone_estimated_minutes_ref, is_active, is_unknown_sentinel, _loaded_at
)
VALUES (
    -1, NULL, 'Dine-in / N/A', 0.00,
    0.00, NULL, TRUE, TRUE, CURRENT_TIMESTAMP
)
ON CONFLICT (zone_sk) DO UPDATE SET
    is_unknown_sentinel = TRUE,
    _loaded_at          = CURRENT_TIMESTAMP;

INSERT INTO analytics.dim_delivery_zone (
    zone_sk, zone_bk, zone_name, standard_delivery_fee_bdt,
    min_order_amount_bdt, zone_estimated_minutes_ref, is_active, is_unknown_sentinel, _loaded_at
)
SELECT
    id, id, zone_name, standard_delivery_fee,
    min_order_amount, zone_estimated_minutes, is_active, FALSE, CURRENT_TIMESTAMP
FROM staging.stg_delivery_zones
ON CONFLICT (zone_sk) DO UPDATE SET
    zone_name                  = EXCLUDED.zone_name,
    standard_delivery_fee_bdt  = EXCLUDED.standard_delivery_fee_bdt,
    min_order_amount_bdt       = EXCLUDED.min_order_amount_bdt,
    zone_estimated_minutes_ref = EXCLUDED.zone_estimated_minutes_ref,
    is_active                  = EXCLUDED.is_active,
    _loaded_at                 = CURRENT_TIMESTAMP;
