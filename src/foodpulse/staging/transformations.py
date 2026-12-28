"""Parameterized, deterministic PostgreSQL SQL transformations for Phase 3 (raw -> staging).

Design guarantees:
  - Read-only against `{raw}` schema (never mutates source tables).
  - Exact NUMERIC(12,2) arithmetic throughout (zero FLOAT).
  - PII stripped at projection boundary (`customers`, `customer_addresses`,
    `users`, `delivery_personnel`, `orders`).
  - Two-tier quarantine:
      1. `HARD_REJECT` -> routed exclusively to `{stg}.stg_rejected_records`
         and excluded from `{stg}.stg_*`, preserving exact reconciliation:
         `raw_row_count == staged_row_count + hard_rejected_count`.
      2. `SOFT_QUARANTINE` -> structurally/financially valid rows retained in
         `{stg}.stg_*` with explicit `dq_* = TRUE` flags, plus actionable
         operational exceptions logged in `{stg}.stg_rejected_records`.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TableTransformSpec:
    source_table: str
    target_table: str
    hard_reject_sql: str
    stage_insert_sql: str
    soft_quarantine_sql: str | None = None
    dq_flag_column: str = "dq_has_any_flag"


def _build_specs(raw: str, stg: str) -> dict[str, TableTransformSpec]:
    """Build parameterized SQL transformation specs for all 17 staging tables."""

    return {
        # 1. branches
        "branches": TableTransformSpec(
            source_table="branches",
            target_table="stg_branches",
            hard_reject_sql=f"""
                WITH ranked AS (
                    SELECT *, ROW_NUMBER() OVER (PARTITION BY id ORDER BY ctid) AS rn
                    FROM {raw}.branches
                )
                INSERT INTO {stg}.stg_rejected_records (
                    batch_id, source_table, target_table, source_pk,
                    rejection_type, rule_code, severity, reason, raw_snapshot
                )
                SELECT
                    %(batch_id)s, 'raw.branches', 'stg_branches', COALESCE(id::text, 'NULL'),
                    'HARD_REJECT',
                    CASE
                        WHEN id IS NULL THEN 'NULL_PRIMARY_KEY'
                        WHEN rn > 1 THEN 'DUPLICATE_PRIMARY_KEY'
                        ELSE 'MISSING_REQUIRED_NAME'
                    END,
                    'CRITICAL',
                    'Branch record failed structural key or required name validation',
                    jsonb_build_object('id', id, 'name', name, 'is_active', is_active)
                FROM ranked
                WHERE id IS NULL OR rn > 1 OR NULLIF(BTRIM(name), '') IS NULL;
            """,
            stage_insert_sql=f"""
                WITH ranked AS (
                    SELECT *, ROW_NUMBER() OVER (PARTITION BY id ORDER BY ctid) AS rn
                    FROM {raw}.branches
                )
                INSERT INTO {stg}.stg_branches (
                    id, branch_name, latitude, longitude, is_active,
                    created_at, updated_at, dq_valid_coordinates, dq_has_any_flag,
                    _batch_id, _source_table
                )
                SELECT
                    id,
                    BTRIM(name) AS branch_name,
                    latitude::NUMERIC(10,7),
                    longitude::NUMERIC(10,7),
                    COALESCE(is_active, TRUE),
                    created_at,
                    updated_at,
                    (latitude IS NOT NULL AND longitude IS NOT NULL
                     AND latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180) AS dq_valid_coordinates,
                    NOT (latitude IS NOT NULL AND longitude IS NOT NULL
                         AND latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180) AS dq_has_any_flag,
                    %(batch_id)s,
                    'raw.branches'
                FROM ranked
                WHERE id IS NOT NULL AND rn = 1 AND NULLIF(BTRIM(name), '') IS NOT NULL;
            """,
        ),

        # 2. holidays
        "holidays": TableTransformSpec(
            source_table="holidays",
            target_table="stg_holidays",
            hard_reject_sql=f"""
                WITH ranked AS (
                    SELECT h.*, ROW_NUMBER() OVER (PARTITION BY h.id ORDER BY h.ctid) AS rn,
                           (b.id IS NOT NULL) AS branch_exists
                    FROM {raw}.holidays h
                    LEFT JOIN {stg}.stg_branches b ON b.id = h.branch_id
                )
                INSERT INTO {stg}.stg_rejected_records (
                    batch_id, source_table, target_table, source_pk,
                    rejection_type, rule_code, severity, reason, raw_snapshot
                )
                SELECT
                    %(batch_id)s, 'raw.holidays', 'stg_holidays', COALESCE(id::text, 'NULL'),
                    'HARD_REJECT',
                    CASE
                        WHEN id IS NULL THEN 'NULL_PRIMARY_KEY'
                        WHEN rn > 1 THEN 'DUPLICATE_PRIMARY_KEY'
                        WHEN holiday_date IS NULL THEN 'NULL_HOLIDAY_DATE'
                        ELSE 'ORPHAN_BRANCH_FK'
                    END,
                    'CRITICAL',
                    'Holiday record failed primary key, date, or branch foreign key validation',
                    jsonb_build_object('id', id, 'branch_id', branch_id, 'holiday_date', holiday_date)
                FROM ranked
                WHERE id IS NULL OR rn > 1 OR holiday_date IS NULL OR NOT branch_exists;
            """,
            stage_insert_sql=f"""
                WITH ranked AS (
                    SELECT h.*, ROW_NUMBER() OVER (PARTITION BY h.id ORDER BY h.ctid) AS rn,
                           (b.id IS NOT NULL) AS branch_exists
                    FROM {raw}.holidays h
                    LEFT JOIN {stg}.stg_branches b ON b.id = h.branch_id
                )
                INSERT INTO {stg}.stg_holidays (
                    id, branch_id, holiday_date, reason, is_closed,
                    dq_has_any_flag, _batch_id, _source_table
                )
                SELECT
                    id, branch_id, holiday_date,
                    NULLIF(BTRIM(reason), ''),
                    COALESCE(is_closed, TRUE),
                    FALSE,
                    %(batch_id)s,
                    'raw.holidays'
                FROM ranked
                WHERE id IS NOT NULL AND rn = 1 AND holiday_date IS NOT NULL AND branch_exists;
            """,
        ),

        # 3. categories
        "categories": TableTransformSpec(
            source_table="categories",
            target_table="stg_categories",
            hard_reject_sql=f"""
                WITH ranked AS (
                    SELECT *, ROW_NUMBER() OVER (PARTITION BY id ORDER BY ctid) AS rn
                    FROM {raw}.categories
                )
                INSERT INTO {stg}.stg_rejected_records (
                    batch_id, source_table, target_table, source_pk,
                    rejection_type, rule_code, severity, reason, raw_snapshot
                )
                SELECT
                    %(batch_id)s, 'raw.categories', 'stg_categories', COALESCE(id::text, 'NULL'),
                    'HARD_REJECT',
                    CASE
                        WHEN id IS NULL THEN 'NULL_PRIMARY_KEY'
                        WHEN rn > 1 THEN 'DUPLICATE_PRIMARY_KEY'
                        ELSE 'MISSING_REQUIRED_NAME'
                    END,
                    'CRITICAL',
                    'Category record failed primary key or required name validation',
                    jsonb_build_object('id', id, 'name', name)
                FROM ranked
                WHERE id IS NULL OR rn > 1 OR NULLIF(BTRIM(name), '') IS NULL;
            """,
            stage_insert_sql=f"""
                WITH ranked AS (
                    SELECT *, ROW_NUMBER() OVER (PARTITION BY id ORDER BY ctid) AS rn
                    FROM {raw}.categories
                )
                INSERT INTO {stg}.stg_categories (
                    id, category_name, description, display_order, is_active,
                    created_at, updated_at, dq_has_any_flag, _batch_id, _source_table
                )
                SELECT
                    id,
                    BTRIM(name),
                    NULLIF(BTRIM(description), ''),
                    COALESCE(display_order, 0),
                    COALESCE(is_active, TRUE),
                    created_at,
                    updated_at,
                    FALSE,
                    %(batch_id)s,
                    'raw.categories'
                FROM ranked
                WHERE id IS NOT NULL AND rn = 1 AND NULLIF(BTRIM(name), '') IS NOT NULL;
            """,
        ),

        # 4. products
        "products": TableTransformSpec(
            source_table="products",
            target_table="stg_products",
            hard_reject_sql=f"""
                WITH ranked AS (
                    SELECT p.*, ROW_NUMBER() OVER (PARTITION BY p.id ORDER BY p.ctid) AS rn,
                           (c.id IS NOT NULL) AS cat_exists
                    FROM {raw}.products p
                    LEFT JOIN {stg}.stg_categories c ON c.id = p.category_id
                )
                INSERT INTO {stg}.stg_rejected_records (
                    batch_id, source_table, target_table, source_pk,
                    rejection_type, rule_code, severity, reason, raw_snapshot
                )
                SELECT
                    %(batch_id)s, 'raw.products', 'stg_products', COALESCE(id::text, 'NULL'),
                    'HARD_REJECT',
                    CASE
                        WHEN id IS NULL THEN 'NULL_PRIMARY_KEY'
                        WHEN rn > 1 THEN 'DUPLICATE_PRIMARY_KEY'
                        WHEN NOT cat_exists THEN 'ORPHAN_CATEGORY_FK'
                        WHEN NULLIF(BTRIM(name), '') IS NULL THEN 'MISSING_REQUIRED_NAME'
                        ELSE 'INVALID_MONETARY_PRICE'
                    END,
                    'CRITICAL',
                    'Product failed key, category FK, name, or non-negative price validation',
                    jsonb_build_object('id', id, 'category_id', category_id, 'name', name, 'price', price, 'discounted_price', discounted_price)
                FROM ranked
                WHERE id IS NULL OR rn > 1 OR NOT cat_exists
                   OR NULLIF(BTRIM(name), '') IS NULL
                   OR price IS NULL OR price < 0
                   OR (discounted_price IS NOT NULL AND discounted_price < 0);
            """,
            stage_insert_sql=f"""
                WITH ranked AS (
                    SELECT p.*, ROW_NUMBER() OVER (PARTITION BY p.id ORDER BY p.ctid) AS rn,
                           (c.id IS NOT NULL) AS cat_exists
                    FROM {raw}.products p
                    LEFT JOIN {stg}.stg_categories c ON c.id = p.category_id
                )
                INSERT INTO {stg}.stg_products (
                    id, category_id, product_name, description,
                    catalog_price, discounted_price, has_catalog_discount,
                    is_seasonal, is_available, created_at, updated_at,
                    dq_discount_exceeds_price, dq_has_any_flag, _batch_id, _source_table
                )
                SELECT
                    id, category_id, BTRIM(name), NULLIF(BTRIM(description), ''),
                    price::NUMERIC(12,2),
                    discounted_price::NUMERIC(12,2),
                    (discounted_price IS NOT NULL AND discounted_price < price) AS has_catalog_discount,
                    COALESCE(is_seasonal, FALSE),
                    COALESCE(is_available, TRUE),
                    created_at,
                    updated_at,
                    (discounted_price IS NOT NULL AND discounted_price > price) AS dq_discount_exceeds_price,
                    (discounted_price IS NOT NULL AND discounted_price > price) AS dq_has_any_flag,
                    %(batch_id)s,
                    'raw.products'
                FROM ranked
                WHERE id IS NOT NULL AND rn = 1 AND cat_exists
                  AND NULLIF(BTRIM(name), '') IS NOT NULL
                  AND price IS NOT NULL AND price >= 0
                  AND (discounted_price IS NULL OR discounted_price >= 0);
            """,
        ),

        # 5. delivery_zones
        "delivery_zones": TableTransformSpec(
            source_table="delivery_zones",
            target_table="stg_delivery_zones",
            hard_reject_sql=f"""
                WITH ranked AS (
                    SELECT *, ROW_NUMBER() OVER (PARTITION BY id ORDER BY ctid) AS rn
                    FROM {raw}.delivery_zones
                )
                INSERT INTO {stg}.stg_rejected_records (
                    batch_id, source_table, target_table, source_pk,
                    rejection_type, rule_code, severity, reason, raw_snapshot
                )
                SELECT
                    %(batch_id)s, 'raw.delivery_zones', 'stg_delivery_zones', COALESCE(id::text, 'NULL'),
                    'HARD_REJECT',
                    CASE
                        WHEN id IS NULL THEN 'NULL_PRIMARY_KEY'
                        WHEN rn > 1 THEN 'DUPLICATE_PRIMARY_KEY'
                        WHEN NULLIF(BTRIM(name), '') IS NULL THEN 'MISSING_REQUIRED_NAME'
                        ELSE 'INVALID_ZONE_VALUES'
                    END,
                    'CRITICAL',
                    'Delivery zone failed PK, name, or non-negative fee/min_order validation',
                    jsonb_build_object('id', id, 'name', name, 'delivery_fee', delivery_fee, 'min_order_amount', min_order_amount)
                FROM ranked
                WHERE id IS NULL OR rn > 1 OR NULLIF(BTRIM(name), '') IS NULL
                   OR COALESCE(delivery_fee, 0) < 0 OR COALESCE(min_order_amount, 0) < 0
                   OR (estimated_minutes IS NOT NULL AND estimated_minutes <= 0);
            """,
            stage_insert_sql=f"""
                WITH ranked AS (
                    SELECT *, ROW_NUMBER() OVER (PARTITION BY id ORDER BY ctid) AS rn
                    FROM {raw}.delivery_zones
                )
                INSERT INTO {stg}.stg_delivery_zones (
                    id, zone_name, standard_delivery_fee, min_order_amount,
                    zone_estimated_minutes, is_active, dq_has_any_flag, _batch_id, _source_table
                )
                SELECT
                    id, BTRIM(name),
                    COALESCE(delivery_fee, 0.00)::NUMERIC(12,2),
                    COALESCE(min_order_amount, 0.00)::NUMERIC(12,2),
                    estimated_minutes,
                    COALESCE(is_active, TRUE),
                    FALSE,
                    %(batch_id)s,
                    'raw.delivery_zones'
                FROM ranked
                WHERE id IS NOT NULL AND rn = 1 AND NULLIF(BTRIM(name), '') IS NOT NULL
                  AND COALESCE(delivery_fee, 0) >= 0 AND COALESCE(min_order_amount, 0) >= 0
                  AND (estimated_minutes IS NULL OR estimated_minutes > 0);
            """,
        ),

        # 6. coupons (cross-checks actual redemptions and flags stale used_count)
        "coupons": TableTransformSpec(
            source_table="coupons",
            target_table="stg_coupons",
            hard_reject_sql=f"""
                WITH ranked AS (
                    SELECT *, ROW_NUMBER() OVER (PARTITION BY id ORDER BY ctid) AS rn
                    FROM {raw}.coupons
                )
                INSERT INTO {stg}.stg_rejected_records (
                    batch_id, source_table, target_table, source_pk,
                    rejection_type, rule_code, severity, reason, raw_snapshot
                )
                SELECT
                    %(batch_id)s, 'raw.coupons', 'stg_coupons', COALESCE(id::text, 'NULL'),
                    'HARD_REJECT',
                    CASE
                        WHEN id IS NULL THEN 'NULL_PRIMARY_KEY'
                        WHEN rn > 1 THEN 'DUPLICATE_PRIMARY_KEY'
                        WHEN NULLIF(BTRIM(code), '') IS NULL THEN 'MISSING_COUPON_CODE'
                        ELSE 'INVALID_COUPON_VALUES'
                    END,
                    'CRITICAL',
                    'Coupon failed PK, code, discount_type, or non-negative amount validation',
                    jsonb_build_object('id', id, 'code', code, 'discount_type', discount_type::text, 'discount_value', discount_value)
                FROM ranked
                WHERE id IS NULL OR rn > 1 OR NULLIF(BTRIM(code), '') IS NULL
                   OR LOWER(BTRIM(discount_type::text)) NOT IN ('percent', 'fixed')
                   OR discount_value IS NULL OR discount_value < 0
                   OR COALESCE(min_order_amount, 0) < 0
                   OR (max_discount IS NOT NULL AND max_discount < 0);
            """,
            stage_insert_sql=f"""
                WITH ranked AS (
                    SELECT *, ROW_NUMBER() OVER (PARTITION BY id ORDER BY ctid) AS rn
                    FROM {raw}.coupons
                ),
                redemp AS (
                    SELECT coupon_id, COUNT(*)::BIGINT AS actual_cnt
                    FROM {raw}.coupon_redemptions
                    GROUP BY coupon_id
                )
                INSERT INTO {stg}.stg_coupons (
                    id, coupon_code, title, description, discount_type,
                    discount_value, min_order_amount, max_discount,
                    usage_limit, per_customer_limit, used_count_raw, actual_redemption_count,
                    start_date, end_date, is_active, created_at,
                    dq_stale_used_count, dq_has_any_flag, _batch_id, _source_table
                )
                SELECT
                    r.id,
                    UPPER(BTRIM(r.code)),
                    NULLIF(BTRIM(r.title), ''),
                    NULLIF(BTRIM(r.description), ''),
                    LOWER(BTRIM(r.discount_type::text)),
                    r.discount_value::NUMERIC(12,2),
                    COALESCE(r.min_order_amount, 0.00)::NUMERIC(12,2),
                    r.max_discount::NUMERIC(12,2),
                    r.usage_limit,
                    r.per_customer_limit,
                    r.used_count,
                    COALESCE(rd.actual_cnt, 0),
                    r.start_date,
                    r.end_date,
                    COALESCE(r.is_active, TRUE),
                    r.created_at,
                    (COALESCE(r.used_count, -1) <> COALESCE(rd.actual_cnt, 0)) AS dq_stale_used_count,
                    (COALESCE(r.used_count, -1) <> COALESCE(rd.actual_cnt, 0)) AS dq_has_any_flag,
                    %(batch_id)s,
                    'raw.coupons'
                FROM ranked r
                LEFT JOIN redemp rd ON rd.coupon_id = r.id
                WHERE r.id IS NOT NULL AND r.rn = 1 AND NULLIF(BTRIM(r.code), '') IS NOT NULL
                  AND LOWER(BTRIM(r.discount_type::text)) IN ('percent', 'fixed')
                  AND r.discount_value IS NOT NULL AND r.discount_value >= 0
                  AND COALESCE(r.min_order_amount, 0) >= 0
                  AND (r.max_discount IS NULL OR r.max_discount >= 0);
            """,
            soft_quarantine_sql=f"""
                INSERT INTO {stg}.stg_rejected_records (
                    batch_id, source_table, target_table, source_pk,
                    rejection_type, rule_code, severity, reason, raw_snapshot
                )
                SELECT
                    %(batch_id)s, 'raw.coupons', 'stg_coupons', id::text,
                    'SOFT_QUARANTINE',
                    'STALE_COUPON_USED_COUNT',
                    'HIGH',
                    'coupons.used_count does not match actual COUNT(*) in raw.coupon_redemptions; do not use used_count for reporting',
                    jsonb_build_object(
                        'id', id, 'coupon_code', coupon_code,
                        'used_count_raw', used_count_raw,
                        'actual_redemption_count', actual_redemption_count
                    )
                FROM {stg}.stg_coupons
                WHERE dq_stale_used_count = TRUE;
            """,
        ),

        # 7. customers (PII STRIPPED; flags stale loyalty_balance & orders preceding signup)
        "customers": TableTransformSpec(
            source_table="customers",
            target_table="stg_customers",
            hard_reject_sql=f"""
                WITH ranked AS (
                    SELECT *, ROW_NUMBER() OVER (PARTITION BY id ORDER BY ctid) AS rn
                    FROM {raw}.customers
                )
                INSERT INTO {stg}.stg_rejected_records (
                    batch_id, source_table, target_table, source_pk,
                    rejection_type, rule_code, severity, reason, raw_snapshot
                )
                SELECT
                    %(batch_id)s, 'raw.customers', 'stg_customers', COALESCE(id::text, 'NULL'),
                    'HARD_REJECT',
                    CASE WHEN id IS NULL THEN 'NULL_PRIMARY_KEY' ELSE 'DUPLICATE_PRIMARY_KEY' END,
                    'CRITICAL',
                    'Customer failed primary key uniqueness/completeness check (PII redacted from snapshot)',
                    jsonb_build_object('id', id, 'created_at', created_at)
                FROM ranked
                WHERE id IS NULL OR rn > 1;
            """,
            stage_insert_sql=f"""
                WITH ranked AS (
                    SELECT *, ROW_NUMBER() OVER (PARTITION BY id ORDER BY ctid) AS rn
                    FROM {raw}.customers
                ),
                ord_stats AS (
                    SELECT
                        o.customer_id,
                        COALESCE(SUM(o.loyalty_earned), 0)::BIGINT AS total_loyalty_earned,
                        MIN(o.placed_at) AS first_order_placed_at,
                        COUNT(*) FILTER (WHERE c.created_at IS NOT NULL AND o.placed_at < c.created_at)::INTEGER AS pre_signup_orders
                    FROM {raw}.orders o
                    JOIN {raw}.customers c ON c.id = o.customer_id
                    WHERE o.customer_id IS NOT NULL
                    GROUP BY o.customer_id
                )
                INSERT INTO {stg}.stg_customers (
                    id, customer_code, has_phone, has_email, phone_verified, email_verified,
                    loyalty_balance_raw, computed_loyalty_earned, referred_by, has_referrer,
                    first_order_placed_at, orders_before_signup_count, created_at, updated_at,
                    dq_stale_loyalty_balance, dq_orders_before_signup, dq_has_any_flag,
                    _batch_id, _source_table
                )
                SELECT
                    r.id,
                    'CUST-' || LPAD(r.id::text, 5, '0') AS customer_code,
                    (NULLIF(BTRIM(r.phone), '') IS NOT NULL) AS has_phone,
                    (NULLIF(BTRIM(r.email), '') IS NOT NULL) AS has_email,
                    COALESCE(r.phone_verified, FALSE),
                    COALESCE(r.email_verified, FALSE),
                    r.loyalty_balance,
                    COALESCE(os.total_loyalty_earned, 0),
                    r.referred_by,
                    (r.referred_by IS NOT NULL) AS has_referrer,
                    os.first_order_placed_at,
                    COALESCE(os.pre_signup_orders, 0),
                    r.created_at,
                    r.updated_at,
                    (COALESCE(r.loyalty_balance, -1) <> COALESCE(os.total_loyalty_earned, 0)) AS dq_stale_loyalty_balance,
                    (COALESCE(os.pre_signup_orders, 0) > 0) AS dq_orders_before_signup,
                    ((COALESCE(r.loyalty_balance, -1) <> COALESCE(os.total_loyalty_earned, 0))
                     OR COALESCE(os.pre_signup_orders, 0) > 0) AS dq_has_any_flag,
                    %(batch_id)s,
                    'raw.customers'
                FROM ranked r
                LEFT JOIN ord_stats os ON os.customer_id = r.id
                WHERE r.id IS NOT NULL AND r.rn = 1;
            """,
        ),

        # 8. customer_addresses (PII STRIPPED)
        "customer_addresses": TableTransformSpec(
            source_table="customer_addresses",
            target_table="stg_customer_addresses",
            hard_reject_sql=f"""
                WITH ranked AS (
                    SELECT a.*, ROW_NUMBER() OVER (PARTITION BY a.id ORDER BY a.ctid) AS rn,
                           (c.id IS NOT NULL) AS cust_exists,
                           (a.zone_id IS NULL OR z.id IS NOT NULL) AS zone_ok
                    FROM {raw}.customer_addresses a
                    LEFT JOIN {stg}.stg_customers c ON c.id = a.customer_id
                    LEFT JOIN {stg}.stg_delivery_zones z ON z.id = a.zone_id
                )
                INSERT INTO {stg}.stg_rejected_records (
                    batch_id, source_table, target_table, source_pk,
                    rejection_type, rule_code, severity, reason, raw_snapshot
                )
                SELECT
                    %(batch_id)s, 'raw.customer_addresses', 'stg_customer_addresses', COALESCE(id::text, 'NULL'),
                    'HARD_REJECT',
                    CASE
                        WHEN id IS NULL THEN 'NULL_PRIMARY_KEY'
                        WHEN rn > 1 THEN 'DUPLICATE_PRIMARY_KEY'
                        WHEN NOT cust_exists THEN 'ORPHAN_CUSTOMER_FK'
                        ELSE 'ORPHAN_ZONE_FK'
                    END,
                    'CRITICAL',
                    'Customer address failed PK or parent FK check (PII redacted from snapshot)',
                    jsonb_build_object('id', id, 'customer_id', customer_id, 'zone_id', zone_id)
                FROM ranked
                WHERE id IS NULL OR rn > 1 OR NOT cust_exists OR NOT zone_ok;
            """,
            stage_insert_sql=f"""
                WITH ranked AS (
                    SELECT a.*, ROW_NUMBER() OVER (PARTITION BY a.id ORDER BY a.ctid) AS rn,
                           (c.id IS NOT NULL) AS cust_exists,
                           (a.zone_id IS NULL OR z.id IS NOT NULL) AS zone_ok
                    FROM {raw}.customer_addresses a
                    LEFT JOIN {stg}.stg_customers c ON c.id = a.customer_id
                    LEFT JOIN {stg}.stg_delivery_zones z ON z.id = a.zone_id
                )
                INSERT INTO {stg}.stg_customer_addresses (
                    id, customer_id, zone_id, label, area, city, postal_code,
                    latitude, longitude, is_default, created_at,
                    dq_valid_coordinates, dq_missing_zone, dq_has_any_flag,
                    _batch_id, _source_table
                )
                SELECT
                    id, customer_id, zone_id,
                    NULLIF(BTRIM(label), ''),
                    NULLIF(BTRIM(area), ''),
                    NULLIF(BTRIM(city), ''),
                    NULLIF(BTRIM(postal_code), ''),
                    latitude::NUMERIC(10,7),
                    longitude::NUMERIC(10,7),
                    COALESCE(is_default, FALSE),
                    created_at,
                    (latitude IS NOT NULL AND longitude IS NOT NULL
                     AND latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180) AS dq_valid_coordinates,
                    (zone_id IS NULL) AS dq_missing_zone,
                    (zone_id IS NULL OR NOT (latitude IS NOT NULL AND longitude IS NOT NULL
                     AND latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180)) AS dq_has_any_flag,
                    %(batch_id)s,
                    'raw.customer_addresses'
                FROM ranked
                WHERE id IS NOT NULL AND rn = 1 AND cust_exists AND zone_ok;
            """,
        ),

        # 9. users (PII STRIPPED)
        "users": TableTransformSpec(
            source_table="users",
            target_table="stg_users",
            hard_reject_sql=f"""
                WITH ranked AS (
                    SELECT u.*, ROW_NUMBER() OVER (PARTITION BY u.id ORDER BY u.ctid) AS rn,
                           (u.branch_id IS NULL OR b.id IS NOT NULL) AS branch_ok
                    FROM {raw}.users u
                    LEFT JOIN {stg}.stg_branches b ON b.id = u.branch_id
                )
                INSERT INTO {stg}.stg_rejected_records (
                    batch_id, source_table, target_table, source_pk,
                    rejection_type, rule_code, severity, reason, raw_snapshot
                )
                SELECT
                    %(batch_id)s, 'raw.users', 'stg_users', COALESCE(id::text, 'NULL'),
                    'HARD_REJECT',
                    CASE
                        WHEN id IS NULL THEN 'NULL_PRIMARY_KEY'
                        WHEN rn > 1 THEN 'DUPLICATE_PRIMARY_KEY'
                        WHEN NOT branch_ok THEN 'ORPHAN_BRANCH_FK'
                        ELSE 'INVALID_USER_ROLE'
                    END,
                    'CRITICAL',
                    'User record failed PK, branch FK, or role validation (PII redacted)',
                    jsonb_build_object('id', id, 'branch_id', branch_id, 'role', role::text)
                FROM ranked
                WHERE id IS NULL OR rn > 1 OR NOT branch_ok
                   OR LOWER(BTRIM(role::text)) NOT IN ('admin', 'manager', 'staff', 'delivery');
            """,
            stage_insert_sql=f"""
                WITH ranked AS (
                    SELECT u.*, ROW_NUMBER() OVER (PARTITION BY u.id ORDER BY u.ctid) AS rn,
                           (u.branch_id IS NULL OR b.id IS NOT NULL) AS branch_ok
                    FROM {raw}.users u
                    LEFT JOIN {stg}.stg_branches b ON b.id = u.branch_id
                )
                INSERT INTO {stg}.stg_users (
                    id, user_code, branch_id, role, is_active,
                    last_login_at, created_at, updated_at, dq_has_any_flag,
                    _batch_id, _source_table
                )
                SELECT
                    id,
                    'USER-' || LPAD(id::text, 4, '0'),
                    branch_id,
                    LOWER(BTRIM(role::text)),
                    COALESCE(is_active, TRUE),
                    last_login_at,
                    created_at,
                    updated_at,
                    FALSE,
                    %(batch_id)s,
                    'raw.users'
                FROM ranked
                WHERE id IS NOT NULL AND rn = 1 AND branch_ok
                  AND LOWER(BTRIM(role::text)) IN ('admin', 'manager', 'staff', 'delivery');
            """,
        ),

        # 10. delivery_personnel (PII STRIPPED)
        "delivery_personnel": TableTransformSpec(
            source_table="delivery_personnel",
            target_table="stg_delivery_personnel",
            hard_reject_sql=f"""
                WITH ranked AS (
                    SELECT dp.*, ROW_NUMBER() OVER (PARTITION BY dp.id ORDER BY dp.ctid) AS rn,
                           (u.id IS NOT NULL) AS user_exists
                    FROM {raw}.delivery_personnel dp
                    LEFT JOIN {stg}.stg_users u ON u.id = dp.user_id
                )
                INSERT INTO {stg}.stg_rejected_records (
                    batch_id, source_table, target_table, source_pk,
                    rejection_type, rule_code, severity, reason, raw_snapshot
                )
                SELECT
                    %(batch_id)s, 'raw.delivery_personnel', 'stg_delivery_personnel', COALESCE(id::text, 'NULL'),
                    'HARD_REJECT',
                    CASE
                        WHEN id IS NULL THEN 'NULL_PRIMARY_KEY'
                        WHEN rn > 1 THEN 'DUPLICATE_PRIMARY_KEY'
                        ELSE 'ORPHAN_USER_FK'
                    END,
                    'CRITICAL',
                    'Delivery personnel failed PK or user FK validation (PII redacted)',
                    jsonb_build_object('id', id, 'user_id', user_id, 'vehicle_type', vehicle_type)
                FROM ranked
                WHERE id IS NULL OR rn > 1 OR NOT user_exists;
            """,
            stage_insert_sql=f"""
                WITH ranked AS (
                    SELECT dp.*, ROW_NUMBER() OVER (PARTITION BY dp.id ORDER BY dp.ctid) AS rn,
                           (u.id IS NOT NULL) AS user_exists
                    FROM {raw}.delivery_personnel dp
                    LEFT JOIN {stg}.stg_users u ON u.id = dp.user_id
                )
                INSERT INTO {stg}.stg_delivery_personnel (
                    id, agent_code, user_id, vehicle_type, availability,
                    current_latitude, current_longitude, dq_valid_coordinates, dq_has_any_flag,
                    _batch_id, _source_table
                )
                SELECT
                    id,
                    'RIDER-' || LPAD(id::text, 2, '0'),
                    user_id,
                    NULLIF(BTRIM(vehicle_type), ''),
                    LOWER(BTRIM(availability::text)),
                    current_latitude::NUMERIC(10,7),
                    current_longitude::NUMERIC(10,7),
                    (current_latitude IS NOT NULL AND current_longitude IS NOT NULL
                     AND current_latitude BETWEEN -90 AND 90 AND current_longitude BETWEEN -180 AND 180) AS dq_valid_coordinates,
                    NOT (current_latitude IS NOT NULL AND current_longitude IS NOT NULL
                         AND current_latitude BETWEEN -90 AND 90 AND current_longitude BETWEEN -180 AND 180) AS dq_has_any_flag,
                    %(batch_id)s,
                    'raw.delivery_personnel'
                FROM ranked
                WHERE id IS NOT NULL AND rn = 1 AND user_exists;
            """,
        ),

        # 11. orders (1,000,000 rows — exact NUMERIC financials + 6 DQ flags + soft quarantine for 6 anomalies)
        "orders": TableTransformSpec(
            source_table="orders",
            target_table="stg_orders",
            hard_reject_sql=f"""
                WITH ranked AS (
                    SELECT
                        o.*,
                        ROW_NUMBER() OVER (PARTITION BY o.id ORDER BY o.ctid) AS rn,
                        (b.id IS NOT NULL) AS branch_ok,
                        (o.customer_id IS NULL OR c.id IS NOT NULL) AS customer_ok,
                        (o.address_id IS NULL OR a.id IS NOT NULL) AS address_ok,
                        (o.coupon_id IS NULL OR cp.id IS NOT NULL) AS coupon_ok,
                        LOWER(BTRIM(o.order_type::text)) AS norm_order_type,
                        LOWER(BTRIM(o.status::text)) AS norm_status,
                        ABS(
                            o.total_amount::NUMERIC(12,2) - (
                                o.subtotal::NUMERIC(12,2)
                                - COALESCE(o.coupon_discount, 0.00)::NUMERIC(12,2)
                                + COALESCE(o.delivery_fee, 0.00)::NUMERIC(12,2)
                                + COALESCE(o.tax, 0.00)::NUMERIC(12,2)
                            )
                        ) AS formula_diff
                    FROM {raw}.orders o
                    LEFT JOIN {stg}.stg_branches b ON b.id = o.branch_id
                    LEFT JOIN {stg}.stg_customers c ON c.id = o.customer_id
                    LEFT JOIN {stg}.stg_customer_addresses a ON a.id = o.address_id
                    LEFT JOIN {stg}.stg_coupons cp ON cp.id = o.coupon_id
                )
                INSERT INTO {stg}.stg_rejected_records (
                    batch_id, source_table, target_table, source_pk,
                    rejection_type, rule_code, severity, reason, raw_snapshot
                )
                SELECT
                    %(batch_id)s, 'raw.orders', 'stg_orders', COALESCE(id::text, 'NULL'),
                    'HARD_REJECT',
                    CASE
                        WHEN id IS NULL THEN 'NULL_PRIMARY_KEY'
                        WHEN rn > 1 THEN 'DUPLICATE_PRIMARY_KEY'
                        WHEN NULLIF(BTRIM(order_number), '') IS NULL THEN 'MISSING_ORDER_NUMBER'
                        WHEN NOT branch_ok THEN 'ORPHAN_BRANCH_FK'
                        WHEN NOT customer_ok THEN 'ORPHAN_CUSTOMER_FK'
                        WHEN NOT address_ok THEN 'ORPHAN_ADDRESS_FK'
                        WHEN NOT coupon_ok THEN 'ORPHAN_COUPON_FK'
                        WHEN placed_at IS NULL THEN 'NULL_PLACED_AT'
                        WHEN norm_order_type NOT IN ('dine_in', 'delivery') THEN 'INVALID_ORDER_TYPE'
                        WHEN norm_status NOT IN ('pending','confirmed','in_prep','ready','served','out_for_delivery','delivered','completed','cancelled') THEN 'INVALID_ORDER_STATUS'
                        WHEN subtotal IS NULL OR total_amount IS NULL OR subtotal < 0 OR total_amount < 0
                             OR COALESCE(discount_amount,0) < 0 OR COALESCE(coupon_discount,0) < 0
                             OR COALESCE(delivery_fee,0) < 0 OR COALESCE(tax,0) < 0 THEN 'NEGATIVE_OR_NULL_MONETARY'
                        WHEN COALESCE(coupon_discount, 0) > subtotal THEN 'COUPON_DISCOUNT_EXCEEDS_SUBTOTAL'
                        ELSE 'FINANCIAL_FORMULA_MISMATCH'
                    END,
                    'CRITICAL',
                    'Order failed structural key, order_number, FK, timestamp, non-negative monetary, coupon<=subtotal, or exact total_amount arithmetic check (PII redacted)',
                    jsonb_build_object(
                        'id', id, 'order_number', order_number, 'branch_id', branch_id,
                        'customer_id', customer_id, 'order_type', norm_order_type, 'status', norm_status,
                        'subtotal', subtotal, 'coupon_discount', coupon_discount,
                        'delivery_fee', delivery_fee, 'tax', tax, 'total_amount', total_amount,
                        'formula_diff', formula_diff
                    )
                FROM ranked
                WHERE id IS NULL OR rn > 1
                   OR NULLIF(BTRIM(order_number), '') IS NULL
                   OR NOT branch_ok OR NOT customer_ok OR NOT address_ok OR NOT coupon_ok
                   OR placed_at IS NULL
                   OR norm_order_type NOT IN ('dine_in', 'delivery')
                   OR norm_status NOT IN ('pending','confirmed','in_prep','ready','served','out_for_delivery','delivered','completed','cancelled')
                   OR subtotal IS NULL OR total_amount IS NULL
                   OR subtotal < 0 OR total_amount < 0
                   OR COALESCE(discount_amount, 0) < 0 OR COALESCE(coupon_discount, 0) < 0
                   OR COALESCE(delivery_fee, 0) < 0 OR COALESCE(tax, 0) < 0
                   OR COALESCE(coupon_discount, 0) > subtotal
                   OR formula_diff > 0.00;
            """,
            stage_insert_sql=f"""
                WITH latest_hist AS (
                    SELECT DISTINCT ON (order_id)
                        order_id,
                        LOWER(BTRIM(status::text)) AS latest_hist_status
                    FROM {raw}.order_status_history
                    ORDER BY order_id, created_at DESC, id DESC
                ),
                ranked AS (
                    SELECT
                        o.*,
                        ROW_NUMBER() OVER (PARTITION BY o.id ORDER BY o.ctid) AS rn,
                        (b.id IS NOT NULL) AS branch_ok,
                        (o.customer_id IS NULL OR c.id IS NOT NULL) AS customer_ok,
                        (o.address_id IS NULL OR a.id IS NOT NULL) AS address_ok,
                        (o.coupon_id IS NULL OR cp.id IS NOT NULL) AS coupon_ok,
                        a.zone_id AS resolved_zone_id,
                        z.standard_delivery_fee AS zone_standard_fee,
                        c.created_at AS customer_created_at,
                        cp.coupon_code AS resolved_coupon_code,
                        lh.latest_hist_status,
                        LOWER(BTRIM(o.order_type::text)) AS norm_order_type,
                        LOWER(BTRIM(o.status::text)) AS norm_status,
                        ABS(
                            o.total_amount::NUMERIC(12,2) - (
                                o.subtotal::NUMERIC(12,2)
                                - COALESCE(o.coupon_discount, 0.00)::NUMERIC(12,2)
                                + COALESCE(o.delivery_fee, 0.00)::NUMERIC(12,2)
                                + COALESCE(o.tax, 0.00)::NUMERIC(12,2)
                            )
                        ) AS formula_diff
                    FROM {raw}.orders o
                    LEFT JOIN {stg}.stg_branches b ON b.id = o.branch_id
                    LEFT JOIN {stg}.stg_customers c ON c.id = o.customer_id
                    LEFT JOIN {stg}.stg_customer_addresses a ON a.id = o.address_id
                    LEFT JOIN {stg}.stg_delivery_zones z ON z.id = a.zone_id
                    LEFT JOIN {stg}.stg_coupons cp ON cp.id = o.coupon_id
                    LEFT JOIN latest_hist lh ON lh.order_id = o.id
                ),
                flagged AS (
                    SELECT
                        r.*,
                        COALESCE(r.norm_order_type = 'dine_in' AND r.norm_status = 'out_for_delivery', FALSE) AS flg_invalid_channel,
                        COALESCE(r.latest_hist_status IS NOT NULL AND r.latest_hist_status <> r.norm_status, FALSE) AS flg_hist_mismatch,
                        COALESCE(r.norm_order_type = 'delivery' AND r.zone_standard_fee IS NOT NULL
                         AND COALESCE(r.delivery_fee, 0.00)::NUMERIC(12,2) <> r.zone_standard_fee, FALSE) AS flg_fee_zone_mismatch,
                        COALESCE(r.customer_created_at IS NOT NULL AND r.placed_at < r.customer_created_at, FALSE) AS flg_before_signup,
                        COALESCE(r.norm_order_type = 'dine_in' AND r.resolved_coupon_code = 'FREEDEL', FALSE) AS flg_dinein_freedel,
                        COALESCE(r.formula_diff > 0.00, FALSE) AS flg_formula_mismatch
                    FROM ranked r
                    WHERE r.id IS NOT NULL AND r.rn = 1
                      AND NULLIF(BTRIM(r.order_number), '') IS NOT NULL
                      AND r.branch_ok AND r.customer_ok AND r.address_ok AND r.coupon_ok
                      AND r.placed_at IS NOT NULL
                      AND r.norm_order_type IN ('dine_in', 'delivery')
                      AND r.norm_status IN ('pending','confirmed','in_prep','ready','served','out_for_delivery','delivered','completed','cancelled')
                      AND r.subtotal IS NOT NULL AND r.total_amount IS NOT NULL
                      AND r.subtotal >= 0 AND r.total_amount >= 0
                      AND COALESCE(r.discount_amount, 0) >= 0 AND COALESCE(r.coupon_discount, 0) >= 0
                      AND COALESCE(r.delivery_fee, 0) >= 0 AND COALESCE(r.tax, 0) >= 0
                      AND COALESCE(r.coupon_discount, 0) <= r.subtotal
                      AND r.formula_diff = 0.00
                )
                INSERT INTO {stg}.stg_orders (
                    id, order_number, customer_id, branch_id, order_type, table_id,
                    address_id, zone_id, coupon_id, status, is_completed, is_cancelled,
                    subtotal_bdt, item_discount_bdt, coupon_discount_bdt,
                    net_merchandise_revenue_bdt, delivery_fee_bdt, net_operating_revenue_bdt,
                    tax_bdt, total_amount_bdt, loyalty_earned, loyalty_used,
                    cancellation_reason, placed_at, completed_at, created_at, updated_at,
                    dq_invalid_channel_status, dq_status_history_mismatch,
                    dq_delivery_fee_zone_mismatch, dq_precedes_customer_created_at,
                    dq_dine_in_freedel_coupon, dq_financial_formula_mismatch, dq_has_any_flag,
                    _batch_id, _source_table
                )
                SELECT
                    id,
                    BTRIM(order_number),
                    customer_id,
                    branch_id,
                    norm_order_type,
                    table_id,
                    address_id,
                    resolved_zone_id,
                    coupon_id,
                    norm_status,
                    (norm_status = 'completed'),
                    (norm_status = 'cancelled'),
                    subtotal::NUMERIC(12,2),
                    COALESCE(discount_amount, 0.00)::NUMERIC(12,2),
                    COALESCE(coupon_discount, 0.00)::NUMERIC(12,2),
                    (subtotal::NUMERIC(12,2) - COALESCE(coupon_discount, 0.00)::NUMERIC(12,2))::NUMERIC(12,2),
                    COALESCE(delivery_fee, 0.00)::NUMERIC(12,2),
                    (subtotal::NUMERIC(12,2) - COALESCE(coupon_discount, 0.00)::NUMERIC(12,2)
                     + COALESCE(delivery_fee, 0.00)::NUMERIC(12,2))::NUMERIC(12,2),
                    COALESCE(tax, 0.00)::NUMERIC(12,2),
                    total_amount::NUMERIC(12,2),
                    COALESCE(loyalty_earned, 0),
                    COALESCE(loyalty_used, 0),
                    NULLIF(BTRIM(cancellation_reason), ''),
                    placed_at,
                    completed_at,
                    created_at,
                    updated_at,
                    flg_invalid_channel,
                    flg_hist_mismatch,
                    flg_fee_zone_mismatch,
                    flg_before_signup,
                    flg_dinein_freedel,
                    flg_formula_mismatch,
                    (flg_invalid_channel OR flg_hist_mismatch OR flg_fee_zone_mismatch
                     OR flg_before_signup OR flg_dinein_freedel OR flg_formula_mismatch),
                    %(batch_id)s,
                    'raw.orders'
                FROM flagged;
            """,
            soft_quarantine_sql=f"""
                INSERT INTO {stg}.stg_rejected_records (
                    batch_id, source_table, target_table, source_pk,
                    rejection_type, rule_code, severity, reason, raw_snapshot
                )
                SELECT
                    %(batch_id)s, 'raw.orders', 'stg_orders', id::text,
                    'SOFT_QUARANTINE',
                    'DINE_IN_OUT_FOR_DELIVERY',
                    'HIGH',
                    'dine_in order has status=out_for_delivery (completed_at IS NULL) while order_status_history logged completed; retained in staging with dq_invalid_channel_status=TRUE using authoritative orders.status',
                    jsonb_build_object(
                        'id', id, 'order_number', order_number, 'order_type', order_type,
                        'status', status, 'placed_at', placed_at, 'completed_at', completed_at,
                        'total_amount_bdt', total_amount_bdt,
                        'dq_status_history_mismatch', dq_status_history_mismatch
                    )
                FROM {stg}.stg_orders
                WHERE dq_invalid_channel_status = TRUE;
            """,
        ),

        # 12. order_items (2,498,660 rows — exact NUMERIC line-item math)
        "order_items": TableTransformSpec(
            source_table="order_items",
            target_table="stg_order_items",
            hard_reject_sql=f"""
                WITH ranked AS (
                    SELECT
                        oi.*,
                        ROW_NUMBER() OVER (PARTITION BY oi.id ORDER BY oi.ctid) AS rn,
                        (o.id IS NOT NULL) AS order_ok,
                        (p.id IS NOT NULL) AS product_ok,
                        ABS(
                            oi.subtotal::NUMERIC(12,2) - (
                                (oi.quantity * oi.unit_price)::NUMERIC(12,2)
                                - COALESCE(oi.discount, 0.00)::NUMERIC(12,2)
                            )
                        ) AS line_diff
                    FROM {raw}.order_items oi
                    LEFT JOIN {stg}.stg_orders o ON o.id = oi.order_id
                    LEFT JOIN {stg}.stg_products p ON p.id = oi.product_id
                )
                INSERT INTO {stg}.stg_rejected_records (
                    batch_id, source_table, target_table, source_pk,
                    rejection_type, rule_code, severity, reason, raw_snapshot
                )
                SELECT
                    %(batch_id)s, 'raw.order_items', 'stg_order_items', COALESCE(id::text, 'NULL'),
                    'HARD_REJECT',
                    CASE
                        WHEN id IS NULL THEN 'NULL_PRIMARY_KEY'
                        WHEN rn > 1 THEN 'DUPLICATE_PRIMARY_KEY'
                        WHEN NOT order_ok THEN 'ORPHAN_ORDER_FK'
                        WHEN NOT product_ok THEN 'ORPHAN_PRODUCT_FK'
                        WHEN quantity IS NULL OR quantity <= 0 THEN 'INVALID_QUANTITY'
                        WHEN unit_price IS NULL OR unit_price < 0 OR COALESCE(discount,0) < 0 OR subtotal IS NULL OR subtotal < 0 THEN 'NEGATIVE_OR_NULL_MONETARY'
                        ELSE 'ORDER_ITEM_LINE_MATH_MISMATCH'
                    END,
                    'CRITICAL',
                    'Order item failed key, FK, positive quantity, non-negative price, or line subtotal formula check',
                    jsonb_build_object(
                        'id', id, 'order_id', order_id, 'product_id', product_id,
                        'quantity', quantity, 'unit_price', unit_price,
                        'discount', discount, 'subtotal', subtotal, 'line_diff', line_diff
                    )
                FROM ranked
                WHERE id IS NULL OR rn > 1 OR NOT order_ok OR NOT product_ok
                   OR quantity IS NULL OR quantity <= 0
                   OR unit_price IS NULL OR unit_price < 0
                   OR COALESCE(discount, 0) < 0
                   OR subtotal IS NULL OR subtotal < 0
                   OR line_diff > 0.00;
            """,
            stage_insert_sql=f"""
                WITH ranked AS (
                    SELECT
                        oi.*,
                        ROW_NUMBER() OVER (PARTITION BY oi.id ORDER BY oi.ctid) AS rn,
                        (o.id IS NOT NULL) AS order_ok,
                        (p.id IS NOT NULL) AS product_ok,
                        ABS(
                            oi.subtotal::NUMERIC(12,2) - (
                                (oi.quantity * oi.unit_price)::NUMERIC(12,2)
                                - COALESCE(oi.discount, 0.00)::NUMERIC(12,2)
                            )
                        ) AS line_diff
                    FROM {raw}.order_items oi
                    LEFT JOIN {stg}.stg_orders o ON o.id = oi.order_id
                    LEFT JOIN {stg}.stg_products p ON p.id = oi.product_id
                )
                INSERT INTO {stg}.stg_order_items (
                    id, order_id, product_id, quantity, unit_price_bdt,
                    gross_item_value_bdt, item_discount_bdt, line_subtotal_bdt,
                    has_special_instructions, dq_line_math_mismatch, dq_has_any_flag,
                    _batch_id, _source_table
                )
                SELECT
                    id, order_id, product_id, quantity,
                    unit_price::NUMERIC(12,2),
                    (quantity * unit_price)::NUMERIC(12,2),
                    COALESCE(discount, 0.00)::NUMERIC(12,2),
                    subtotal::NUMERIC(12,2),
                    (NULLIF(BTRIM(special_instructions), '') IS NOT NULL),
                    (line_diff > 0.00),
                    (line_diff > 0.00),
                    %(batch_id)s,
                    'raw.order_items'
                FROM ranked
                WHERE id IS NOT NULL AND rn = 1 AND order_ok AND product_ok
                  AND quantity IS NOT NULL AND quantity > 0
                  AND unit_price IS NOT NULL AND unit_price >= 0
                  AND COALESCE(discount, 0) >= 0
                  AND subtotal IS NOT NULL AND subtotal >= 0
                  AND line_diff = 0.00;
            """,
        ),

        # 13. payments (1,000,000 rows)
        "payments": TableTransformSpec(
            source_table="payments",
            target_table="stg_payments",
            hard_reject_sql=f"""
                WITH ranked AS (
                    SELECT
                        p.*,
                        ROW_NUMBER() OVER (PARTITION BY p.id ORDER BY p.ctid) AS rn,
                        (o.id IS NOT NULL) AS order_ok,
                        LOWER(BTRIM(p.method::text)) AS norm_method,
                        LOWER(BTRIM(p.status::text)) AS norm_status
                    FROM {raw}.payments p
                    LEFT JOIN {stg}.stg_orders o ON o.id = p.order_id
                )
                INSERT INTO {stg}.stg_rejected_records (
                    batch_id, source_table, target_table, source_pk,
                    rejection_type, rule_code, severity, reason, raw_snapshot
                )
                SELECT
                    %(batch_id)s, 'raw.payments', 'stg_payments', COALESCE(id::text, 'NULL'),
                    'HARD_REJECT',
                    CASE
                        WHEN id IS NULL THEN 'NULL_PRIMARY_KEY'
                        WHEN rn > 1 THEN 'DUPLICATE_PRIMARY_KEY'
                        WHEN NOT order_ok THEN 'ORPHAN_ORDER_FK'
                        WHEN amount IS NULL OR amount < 0 THEN 'NEGATIVE_OR_NULL_AMOUNT'
                        WHEN norm_method NOT IN ('cash','card','bkash','nagad','rocket','gateway') THEN 'INVALID_PAYMENT_METHOD'
                        ELSE 'INVALID_PAYMENT_STATUS'
                    END,
                    'CRITICAL',
                    'Payment failed PK, order FK, non-negative amount, or method/status enum check',
                    jsonb_build_object('id', id, 'order_id', order_id, 'method', norm_method, 'status', norm_status, 'amount', amount)
                FROM ranked
                WHERE id IS NULL OR rn > 1 OR NOT order_ok
                   OR amount IS NULL OR amount < 0
                   OR norm_method NOT IN ('cash','card','bkash','nagad','rocket','gateway')
                   OR norm_status NOT IN ('pending','paid','failed','refunded');
            """,
            stage_insert_sql=f"""
                WITH ranked AS (
                    SELECT
                        p.*,
                        ROW_NUMBER() OVER (PARTITION BY p.id ORDER BY p.ctid) AS rn,
                        (o.id IS NOT NULL) AS order_ok,
                        o.total_amount_bdt AS order_total_bdt,
                        o.status AS order_status,
                        LOWER(BTRIM(p.method::text)) AS norm_method,
                        LOWER(BTRIM(p.status::text)) AS norm_status
                    FROM {raw}.payments p
                    LEFT JOIN {stg}.stg_orders o ON o.id = p.order_id
                ),
                flagged AS (
                    SELECT
                        r.*,
                        (r.amount::NUMERIC(12,2) <> r.order_total_bdt) AS flg_amt_mismatch,
                        (
                            (r.norm_status = 'paid' AND r.order_status <> 'completed')
                            OR (r.norm_status = 'refunded' AND r.order_status <> 'cancelled')
                            OR (r.norm_status = 'pending' AND r.order_status IN ('completed', 'cancelled'))
                        ) AS flg_status_mismatch
                    FROM ranked r
                    WHERE r.id IS NOT NULL AND r.rn = 1 AND r.order_ok
                      AND r.amount IS NOT NULL AND r.amount >= 0
                      AND r.norm_method IN ('cash','card','bkash','nagad','rocket','gateway')
                      AND r.norm_status IN ('pending','paid','failed','refunded')
                )
                INSERT INTO {stg}.stg_payments (
                    id, order_id, method, method_group, amount_bdt, transaction_id,
                    status, paid_at, created_at,
                    dq_order_amount_mismatch, dq_status_order_mismatch, dq_has_any_flag,
                    _batch_id, _source_table
                )
                SELECT
                    id, order_id, norm_method,
                    CASE
                        WHEN norm_method = 'cash' THEN 'Cash'
                        WHEN norm_method = 'card' THEN 'Card'
                        WHEN norm_method IN ('bkash', 'nagad', 'rocket') THEN 'Mobile Wallet'
                        ELSE 'Gateway'
                    END,
                    amount::NUMERIC(12,2),
                    NULLIF(BTRIM(transaction_id), ''),
                    norm_status,
                    paid_at,
                    created_at,
                    flg_amt_mismatch,
                    flg_status_mismatch,
                    (flg_amt_mismatch OR flg_status_mismatch),
                    %(batch_id)s,
                    'raw.payments'
                FROM flagged;
            """,
        ),

        # 14. refunds (10 rows)
        "refunds": TableTransformSpec(
            source_table="refunds",
            target_table="stg_refunds",
            hard_reject_sql=f"""
                WITH ranked AS (
                    SELECT
                        rf.*,
                        ROW_NUMBER() OVER (PARTITION BY rf.id ORDER BY rf.ctid) AS rn,
                        (o.id IS NOT NULL) AS order_ok,
                        (p.id IS NOT NULL) AS payment_ok,
                        LOWER(BTRIM(rf.status::text)) AS norm_status
                    FROM {raw}.refunds rf
                    LEFT JOIN {stg}.stg_orders o ON o.id = rf.order_id
                    LEFT JOIN {stg}.stg_payments p ON p.id = rf.payment_id
                )
                INSERT INTO {stg}.stg_rejected_records (
                    batch_id, source_table, target_table, source_pk,
                    rejection_type, rule_code, severity, reason, raw_snapshot
                )
                SELECT
                    %(batch_id)s, 'raw.refunds', 'stg_refunds', COALESCE(id::text, 'NULL'),
                    'HARD_REJECT',
                    CASE
                        WHEN id IS NULL THEN 'NULL_PRIMARY_KEY'
                        WHEN rn > 1 THEN 'DUPLICATE_PRIMARY_KEY'
                        WHEN NOT order_ok THEN 'ORPHAN_ORDER_FK'
                        WHEN NOT payment_ok THEN 'ORPHAN_PAYMENT_FK'
                        WHEN amount IS NULL OR amount < 0 THEN 'NEGATIVE_OR_NULL_AMOUNT'
                        ELSE 'INVALID_REFUND_STATUS'
                    END,
                    'CRITICAL',
                    'Refund failed PK, order/payment FK, non-negative amount, or status check',
                    jsonb_build_object('id', id, 'order_id', order_id, 'payment_id', payment_id, 'amount', amount, 'status', norm_status)
                FROM ranked
                WHERE id IS NULL OR rn > 1 OR NOT order_ok OR NOT payment_ok
                   OR amount IS NULL OR amount < 0
                   OR norm_status NOT IN ('requested','approved','processed','rejected');
            """,
            stage_insert_sql=f"""
                WITH ranked AS (
                    SELECT
                        rf.*,
                        ROW_NUMBER() OVER (PARTITION BY rf.id ORDER BY rf.ctid) AS rn,
                        (o.id IS NOT NULL) AS order_ok,
                        (p.id IS NOT NULL) AS payment_ok,
                        p.amount_bdt AS payment_amount_bdt,
                        LOWER(BTRIM(rf.status::text)) AS norm_status
                    FROM {raw}.refunds rf
                    LEFT JOIN {stg}.stg_orders o ON o.id = rf.order_id
                    LEFT JOIN {stg}.stg_payments p ON p.id = rf.payment_id
                )
                INSERT INTO {stg}.stg_refunds (
                    id, order_id, payment_id, amount_bdt, reason, status,
                    processed_by, processed_at, created_at,
                    dq_exceeds_payment_amount, dq_has_any_flag,
                    _batch_id, _source_table
                )
                SELECT
                    id, order_id, payment_id, amount::NUMERIC(12,2),
                    NULLIF(BTRIM(reason), ''),
                    norm_status,
                    processed_by, processed_at, created_at,
                    (amount::NUMERIC(12,2) > payment_amount_bdt),
                    (amount::NUMERIC(12,2) > payment_amount_bdt),
                    %(batch_id)s,
                    'raw.refunds'
                FROM ranked
                WHERE id IS NOT NULL AND rn = 1 AND order_ok AND payment_ok
                  AND amount IS NOT NULL AND amount >= 0
                  AND norm_status IN ('requested','approved','processed','rejected');
            """,
        ),

        # 15. coupon_redemptions (386,527 rows)
        "coupon_redemptions": TableTransformSpec(
            source_table="coupon_redemptions",
            target_table="stg_coupon_redemptions",
            hard_reject_sql=f"""
                WITH ranked AS (
                    SELECT
                        cr.*,
                        ROW_NUMBER() OVER (PARTITION BY cr.id ORDER BY cr.ctid) AS rn,
                        (cp.id IS NOT NULL) AS coupon_ok,
                        (c.id IS NOT NULL) AS customer_ok,
                        (o.id IS NOT NULL) AS order_ok
                    FROM {raw}.coupon_redemptions cr
                    LEFT JOIN {stg}.stg_coupons cp ON cp.id = cr.coupon_id
                    LEFT JOIN {stg}.stg_customers c ON c.id = cr.customer_id
                    LEFT JOIN {stg}.stg_orders o ON o.id = cr.order_id
                )
                INSERT INTO {stg}.stg_rejected_records (
                    batch_id, source_table, target_table, source_pk,
                    rejection_type, rule_code, severity, reason, raw_snapshot
                )
                SELECT
                    %(batch_id)s, 'raw.coupon_redemptions', 'stg_coupon_redemptions', COALESCE(id::text, 'NULL'),
                    'HARD_REJECT',
                    CASE
                        WHEN id IS NULL THEN 'NULL_PRIMARY_KEY'
                        WHEN rn > 1 THEN 'DUPLICATE_PRIMARY_KEY'
                        WHEN NOT coupon_ok THEN 'ORPHAN_COUPON_FK'
                        WHEN NOT customer_ok THEN 'ORPHAN_CUSTOMER_FK'
                        WHEN NOT order_ok THEN 'ORPHAN_ORDER_FK'
                        ELSE 'NEGATIVE_OR_NULL_DISCOUNT'
                    END,
                    'CRITICAL',
                    'Coupon redemption failed PK, FK, or non-negative discount check',
                    jsonb_build_object('id', id, 'coupon_id', coupon_id, 'customer_id', customer_id, 'order_id', order_id, 'discount_amount', discount_amount)
                FROM ranked
                WHERE id IS NULL OR rn > 1 OR NOT coupon_ok OR NOT customer_ok OR NOT order_ok
                   OR discount_amount IS NULL OR discount_amount < 0;
            """,
            stage_insert_sql=f"""
                WITH ranked AS (
                    SELECT
                        cr.*,
                        ROW_NUMBER() OVER (PARTITION BY cr.id ORDER BY cr.ctid) AS rn,
                        (cp.id IS NOT NULL) AS coupon_ok,
                        (c.id IS NOT NULL) AS customer_ok,
                        (o.id IS NOT NULL) AS order_ok,
                        cp.coupon_code,
                        o.order_type,
                        o.coupon_discount_bdt AS order_coupon_discount_bdt
                    FROM {raw}.coupon_redemptions cr
                    LEFT JOIN {stg}.stg_coupons cp ON cp.id = cr.coupon_id
                    LEFT JOIN {stg}.stg_customers c ON c.id = cr.customer_id
                    LEFT JOIN {stg}.stg_orders o ON o.id = cr.order_id
                )
                INSERT INTO {stg}.stg_coupon_redemptions (
                    id, coupon_id, customer_id, order_id, discount_amount_bdt, redeemed_at,
                    dq_order_coupon_discount_mismatch, dq_dine_in_freedel, dq_has_any_flag,
                    _batch_id, _source_table
                )
                SELECT
                    id, coupon_id, customer_id, order_id,
                    discount_amount::NUMERIC(12,2),
                    redeemed_at,
                    COALESCE(discount_amount::NUMERIC(12,2) <> order_coupon_discount_bdt, FALSE),
                    COALESCE(order_type = 'dine_in' AND coupon_code = 'FREEDEL', FALSE),
                    COALESCE((discount_amount::NUMERIC(12,2) <> order_coupon_discount_bdt)
                     OR (order_type = 'dine_in' AND coupon_code = 'FREEDEL'), FALSE),
                    %(batch_id)s,
                    'raw.coupon_redemptions'
                FROM ranked
                WHERE id IS NOT NULL AND rn = 1 AND coupon_ok AND customer_ok AND order_ok
                  AND discount_amount IS NOT NULL AND discount_amount >= 0;
            """,
        ),

        # 16. deliveries (550,245 rows — flags synthetic constant 45.0-min durations)
        "deliveries": TableTransformSpec(
            source_table="deliveries",
            target_table="stg_deliveries",
            hard_reject_sql=f"""
                WITH ranked AS (
                    SELECT
                        d.*,
                        ROW_NUMBER() OVER (PARTITION BY d.id ORDER BY d.ctid) AS rn,
                        (o.id IS NOT NULL) AS order_ok,
                        (d.delivery_person_id IS NULL OR dp.id IS NOT NULL) AS rider_ok,
                        LOWER(BTRIM(d.status::text)) AS norm_status
                    FROM {raw}.deliveries d
                    LEFT JOIN {stg}.stg_orders o ON o.id = d.order_id
                    LEFT JOIN {stg}.stg_delivery_personnel dp ON dp.id = d.delivery_person_id
                )
                INSERT INTO {stg}.stg_rejected_records (
                    batch_id, source_table, target_table, source_pk,
                    rejection_type, rule_code, severity, reason, raw_snapshot
                )
                SELECT
                    %(batch_id)s, 'raw.deliveries', 'stg_deliveries', COALESCE(id::text, 'NULL'),
                    'HARD_REJECT',
                    CASE
                        WHEN id IS NULL THEN 'NULL_PRIMARY_KEY'
                        WHEN rn > 1 THEN 'DUPLICATE_PRIMARY_KEY'
                        WHEN NOT order_ok THEN 'ORPHAN_ORDER_FK'
                        WHEN NOT rider_ok THEN 'ORPHAN_DELIVERY_PERSON_FK'
                        ELSE 'INVALID_DELIVERY_STATUS'
                    END,
                    'CRITICAL',
                    'Delivery record failed PK, FK, or status enum check',
                    jsonb_build_object('id', id, 'order_id', order_id, 'delivery_person_id', delivery_person_id, 'status', norm_status)
                FROM ranked
                WHERE id IS NULL OR rn > 1 OR NOT order_ok OR NOT rider_ok
                   OR norm_status NOT IN ('assigned','picked_up','on_way','delivered','failed');
            """,
            stage_insert_sql=f"""
                WITH ranked AS (
                    SELECT
                        d.*,
                        ROW_NUMBER() OVER (PARTITION BY d.id ORDER BY d.ctid) AS rn,
                        (o.id IS NOT NULL) AS order_ok,
                        (d.delivery_person_id IS NULL OR dp.id IS NOT NULL) AS rider_ok,
                        o.placed_at AS order_placed_at,
                        LOWER(BTRIM(d.status::text)) AS norm_status,
                        CASE WHEN d.assigned_at IS NOT NULL AND d.picked_up_at IS NOT NULL
                             THEN ROUND(EXTRACT(EPOCH FROM (d.picked_up_at - d.assigned_at)) / 60.0, 2)::NUMERIC(10,2)
                             ELSE NULL END AS a2p_min,
                        CASE WHEN d.picked_up_at IS NOT NULL AND d.delivered_at IS NOT NULL
                             THEN ROUND(EXTRACT(EPOCH FROM (d.delivered_at - d.picked_up_at)) / 60.0, 2)::NUMERIC(10,2)
                             ELSE NULL END AS p2d_min,
                        CASE WHEN o.placed_at IS NOT NULL AND d.delivered_at IS NOT NULL
                             THEN ROUND(EXTRACT(EPOCH FROM (d.delivered_at - o.placed_at)) / 60.0, 2)::NUMERIC(10,2)
                             ELSE NULL END AS tot_min
                    FROM {raw}.deliveries d
                    LEFT JOIN {stg}.stg_orders o ON o.id = d.order_id
                    LEFT JOIN {stg}.stg_delivery_personnel dp ON dp.id = d.delivery_person_id
                ),
                flagged AS (
                    SELECT
                        r.*,
                        COALESCE(r.norm_status = 'delivered' AND r.a2p_min = 10.00 AND r.p2d_min = 20.00 AND r.tot_min = 45.00, FALSE) AS flg_synth_const,
                        COALESCE(
                            (r.a2p_min IS NOT NULL AND r.a2p_min < 0)
                            OR (r.p2d_min IS NOT NULL AND r.p2d_min < 0)
                            OR (r.tot_min IS NOT NULL AND r.tot_min < 0),
                            FALSE
                        ) AS flg_ts_invalid
                    FROM ranked r
                    WHERE r.id IS NOT NULL AND r.rn = 1 AND r.order_ok AND r.rider_ok
                      AND r.norm_status IN ('assigned','picked_up','on_way','delivered','failed')
                )
                INSERT INTO {stg}.stg_deliveries (
                    id, order_id, delivery_person_id, status,
                    assigned_at, picked_up_at, delivered_at,
                    assign_to_pickup_min, pickup_to_delivered_min, placed_to_delivered_min,
                    failure_reason, dq_synthetic_constant_duration, dq_timestamp_sequence_invalid,
                    dq_has_any_flag, _batch_id, _source_table
                )
                SELECT
                    id, order_id, delivery_person_id, norm_status,
                    assigned_at, picked_up_at, delivered_at,
                    a2p_min, p2d_min, tot_min,
                    NULLIF(BTRIM(failure_reason), ''),
                    flg_synth_const,
                    flg_ts_invalid,
                    (flg_synth_const OR flg_ts_invalid),
                    %(batch_id)s,
                    'raw.deliveries'
                FROM flagged;
            """,
        ),

        # 17. reviews (748,743 rows — flags 33 reviews on non-completed/cancelled orders)
        "reviews": TableTransformSpec(
            source_table="reviews",
            target_table="stg_reviews",
            hard_reject_sql=f"""
                WITH ranked AS (
                    SELECT
                        rv.*,
                        ROW_NUMBER() OVER (PARTITION BY rv.id ORDER BY rv.ctid) AS rn,
                        (c.id IS NOT NULL) AS cust_ok,
                        (p.id IS NOT NULL) AS prod_ok,
                        (rv.order_id IS NULL OR o.id IS NOT NULL) AS ord_ok
                    FROM {raw}.reviews rv
                    LEFT JOIN {stg}.stg_customers c ON c.id = rv.customer_id
                    LEFT JOIN {stg}.stg_products p ON p.id = rv.product_id
                    LEFT JOIN {stg}.stg_orders o ON o.id = rv.order_id
                )
                INSERT INTO {stg}.stg_rejected_records (
                    batch_id, source_table, target_table, source_pk,
                    rejection_type, rule_code, severity, reason, raw_snapshot
                )
                SELECT
                    %(batch_id)s, 'raw.reviews', 'stg_reviews', COALESCE(id::text, 'NULL'),
                    'HARD_REJECT',
                    CASE
                        WHEN id IS NULL THEN 'NULL_PRIMARY_KEY'
                        WHEN rn > 1 THEN 'DUPLICATE_PRIMARY_KEY'
                        WHEN NOT cust_ok THEN 'ORPHAN_CUSTOMER_FK'
                        WHEN NOT prod_ok THEN 'ORPHAN_PRODUCT_FK'
                        WHEN NOT ord_ok THEN 'ORPHAN_ORDER_FK'
                        ELSE 'RATING_OUT_OF_RANGE'
                    END,
                    'CRITICAL',
                    'Review failed PK, FK, or rating 1..5 range check',
                    jsonb_build_object('id', id, 'customer_id', customer_id, 'product_id', product_id, 'order_id', order_id, 'rating', rating)
                FROM ranked
                WHERE id IS NULL OR rn > 1 OR NOT cust_ok OR NOT prod_ok OR NOT ord_ok
                   OR rating IS NULL OR rating NOT BETWEEN 1 AND 5;
            """,
            stage_insert_sql=f"""
                WITH ranked AS (
                    SELECT
                        rv.*,
                        ROW_NUMBER() OVER (PARTITION BY rv.id ORDER BY rv.ctid) AS rn,
                        (c.id IS NOT NULL) AS cust_ok,
                        (p.id IS NOT NULL) AS prod_ok,
                        (rv.order_id IS NULL OR o.id IS NOT NULL) AS ord_ok,
                        o.status AS parent_order_status
                    FROM {raw}.reviews rv
                    LEFT JOIN {stg}.stg_customers c ON c.id = rv.customer_id
                    LEFT JOIN {stg}.stg_products p ON p.id = rv.product_id
                    LEFT JOIN {stg}.stg_orders o ON o.id = rv.order_id
                )
                INSERT INTO {stg}.stg_reviews (
                    id, customer_id, product_id, order_id, rating,
                    has_comment, comment_length, is_approved, created_at,
                    is_completed_order_review, dq_non_completed_order_review, dq_has_any_flag,
                    _batch_id, _source_table
                )
                SELECT
                    id, customer_id, product_id, order_id, rating,
                    (NULLIF(BTRIM(comment), '') IS NOT NULL),
                    COALESCE(LENGTH(NULLIF(BTRIM(comment), '')), 0),
                    COALESCE(is_approved, FALSE),
                    created_at,
                    COALESCE(parent_order_status = 'completed', FALSE),
                    COALESCE(order_id IS NOT NULL AND parent_order_status <> 'completed', FALSE),
                    COALESCE(order_id IS NOT NULL AND parent_order_status <> 'completed', FALSE),
                    %(batch_id)s,
                    'raw.reviews'
                FROM ranked
                WHERE id IS NOT NULL AND rn = 1 AND cust_ok AND prod_ok AND ord_ok
                  AND rating IS NOT NULL AND rating BETWEEN 1 AND 5;
            """,
            soft_quarantine_sql=f"""
                INSERT INTO {stg}.stg_rejected_records (
                    batch_id, source_table, target_table, source_pk,
                    rejection_type, rule_code, severity, reason, raw_snapshot
                )
                SELECT
                    %(batch_id)s, 'raw.reviews', 'stg_reviews', rv.id::text,
                    'SOFT_QUARANTINE',
                    'REVIEW_ON_NON_COMPLETED_ORDER',
                    'MEDIUM',
                    'Review references an order whose authoritative status is not completed (in-flight or cancelled); retained with dq_non_completed_order_review=TRUE',
                    jsonb_build_object(
                        'id', rv.id, 'order_id', rv.order_id, 'product_id', rv.product_id,
                        'rating', rv.rating, 'order_status', o.status, 'created_at', rv.created_at
                    )
                FROM {stg}.stg_reviews rv
                JOIN {stg}.stg_orders o ON o.id = rv.order_id
                WHERE rv.dq_non_completed_order_review = TRUE;
            """,
        ),
    }


def get_transform_spec(source_table: str, raw_schema: str = "raw", staging_schema: str = "staging") -> TableTransformSpec:
    specs = _build_specs(raw=raw_schema, stg=staging_schema)
    if source_table not in specs:
        raise KeyError(f"Unsupported staging source table '{source_table}'.")
    return specs[source_table]
