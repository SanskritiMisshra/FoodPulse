-- ============================================================================
-- FoodPulse Phase 4: Idempotent Fact Load (`staging -> analytics.fact_*`)
-- ============================================================================
-- Rules enforced:
--   1. All 4 fact tables preserve strict 1:1 grain with their staging sources.
--   2. Every child aggregation (`stg_order_items` -> `fact_order`, `stg_refunds`
--      -> `fact_payment`) is pre-aggregated in a GROUP BY CTE BEFORE joining
--      to guarantee ZERO join fan-out.
--   3. `fact_order.stored_vat_bdt` copies `staging.stg_orders.tax_bdt` verbatim
--      (NEVER recalculated with PostgreSQL ROUND()).
--   4. Nullable dimension keys map deterministically via COALESCE(..., -1).
--   5. Parameter `%(batch_id)s` is substituted by the Python warehouse loader
--      (standalone psql execution may set `\set batch_id 0`).

TRUNCATE TABLE
    analytics.fact_review,
    analytics.fact_payment,
    analytics.fact_order_item,
    analytics.fact_order;

-- 1. analytics.fact_order (Grain: 1 row per order; 1,000,000 rows)
WITH item_totals AS (
    SELECT
        order_id,
        COUNT(*)::INTEGER                       AS item_line_count,
        SUM(quantity)::INTEGER                  AS total_units,
        SUM(gross_item_value_bdt)::NUMERIC(12,2) AS gross_item_value_bdt
    FROM staging.stg_order_items
    GROUP BY order_id
)
INSERT INTO analytics.fact_order (
    order_id, order_number, placed_date_key, completed_date_key,
    restaurant_sk, branch_sk, customer_sk, zone_sk, coupon_sk,
    order_type, order_status, is_completed, is_cancelled, is_in_flight,
    item_line_count, total_units,
    gross_item_value_bdt, item_discount_bdt, subtotal_bdt,
    coupon_discount_bdt, net_merchandise_revenue_bdt,
    delivery_fee_bdt, net_operating_revenue_bdt,
    stored_vat_bdt, gross_customer_billed_bdt,
    loyalty_earned, cancellation_reason, placed_at, completed_at,
    dq_invalid_channel_status, dq_delivery_fee_zone_mismatch,
    dq_precedes_customer_created_at, dq_dine_in_freedel_coupon,
    dq_has_any_flag, _batch_id
)
SELECT
    o.id                                                                AS order_id,
    o.order_number,
    TO_CHAR(o.placed_at, 'YYYYMMDD')::INTEGER                           AS placed_date_key,
    COALESCE(TO_CHAR(o.completed_at, 'YYYYMMDD')::INTEGER, -1)          AS completed_date_key,
    1                                                                   AS restaurant_sk,
    o.branch_id                                                         AS branch_sk,
    COALESCE(o.customer_id, -1)                                         AS customer_sk,
    COALESCE(o.zone_id, -1)                                             AS zone_sk,
    COALESCE(o.coupon_id, -1)                                           AS coupon_sk,
    o.order_type,
    o.status                                                            AS order_status,
    o.is_completed,
    o.is_cancelled,
    (NOT o.is_completed AND NOT o.is_cancelled)                         AS is_in_flight,
    COALESCE(it.item_line_count, 0)                                     AS item_line_count,
    COALESCE(it.total_units, 0)                                         AS total_units,
    COALESCE(it.gross_item_value_bdt, 0.00)::NUMERIC(12,2)              AS gross_item_value_bdt,
    o.item_discount_bdt,
    o.subtotal_bdt,
    o.coupon_discount_bdt,
    o.net_merchandise_revenue_bdt,
    o.delivery_fee_bdt,
    o.net_operating_revenue_bdt,
    o.tax_bdt                                                           AS stored_vat_bdt,
    o.total_amount_bdt                                                  AS gross_customer_billed_bdt,
    o.loyalty_earned,
    o.cancellation_reason,
    o.placed_at,
    o.completed_at,
    o.dq_invalid_channel_status,
    o.dq_delivery_fee_zone_mismatch,
    o.dq_precedes_customer_created_at,
    o.dq_dine_in_freedel_coupon,
    o.dq_has_any_flag,
    %(batch_id)s
FROM staging.stg_orders o
LEFT JOIN item_totals it ON it.order_id = o.id;

-- 2. analytics.fact_order_item (Grain: 1 row per order line; 2,498,660 rows)
INSERT INTO analytics.fact_order_item (
    order_item_id, order_id, placed_date_key, restaurant_sk,
    branch_sk, customer_sk, product_sk, category_sk,
    order_type, order_status, is_completed_order,
    quantity, unit_price_bdt, gross_item_value_bdt,
    item_discount_bdt, line_subtotal_bdt, _batch_id
)
SELECT
    oi.id                                                               AS order_item_id,
    oi.order_id,
    TO_CHAR(o.placed_at, 'YYYYMMDD')::INTEGER                           AS placed_date_key,
    1                                                                   AS restaurant_sk,
    o.branch_id                                                         AS branch_sk,
    COALESCE(o.customer_id, -1)                                         AS customer_sk,
    oi.product_id                                                       AS product_sk,
    p.category_id                                                       AS category_sk,
    o.order_type,
    o.status                                                            AS order_status,
    o.is_completed                                                      AS is_completed_order,
    oi.quantity,
    oi.unit_price_bdt,
    oi.gross_item_value_bdt,
    oi.item_discount_bdt,
    oi.line_subtotal_bdt,
    %(batch_id)s
FROM staging.stg_order_items oi
JOIN staging.stg_orders o   ON o.id = oi.order_id
JOIN staging.stg_products p ON p.id = oi.product_id;

-- 3. analytics.fact_payment (Grain: 1 row per payment attempt; 1,000,000 rows)
WITH refund_agg AS (
    SELECT
        payment_id,
        COUNT(*) FILTER (WHERE status = 'processed')::INTEGER                           AS refund_count,
        COALESCE(SUM(amount_bdt) FILTER (WHERE status = 'processed'), 0.00)::NUMERIC(12,2) AS processed_refund_amount_bdt
    FROM staging.stg_refunds
    GROUP BY payment_id
)
INSERT INTO analytics.fact_payment (
    payment_id, order_id, created_date_key, paid_date_key,
    restaurant_sk, branch_sk, customer_sk, payment_method_sk,
    order_status, payment_status, has_transaction_id,
    payment_amount_bdt, processed_refund_amount_bdt, refund_count,
    is_paid, is_pending, is_failed, is_refunded,
    paid_at, created_at, _batch_id
)
SELECT
    pay.id                                                              AS payment_id,
    pay.order_id,
    TO_CHAR(COALESCE(pay.created_at, o.placed_at), 'YYYYMMDD')::INTEGER AS created_date_key,
    COALESCE(TO_CHAR(pay.paid_at, 'YYYYMMDD')::INTEGER, -1)             AS paid_date_key,
    1                                                                   AS restaurant_sk,
    o.branch_id                                                         AS branch_sk,
    COALESCE(o.customer_id, -1)                                         AS customer_sk,
    pm.payment_method_sk,
    o.status                                                            AS order_status,
    pay.status                                                          AS payment_status,
    (pay.transaction_id IS NOT NULL)                                    AS has_transaction_id,
    pay.amount_bdt                                                      AS payment_amount_bdt,
    COALESCE(ra.processed_refund_amount_bdt, 0.00)::NUMERIC(12,2)       AS processed_refund_amount_bdt,
    COALESCE(ra.refund_count, 0)                                        AS refund_count,
    (pay.status = 'paid')                                               AS is_paid,
    (pay.status = 'pending')                                            AS is_pending,
    (pay.status = 'failed')                                             AS is_failed,
    (pay.status = 'refunded')                                           AS is_refunded,
    pay.paid_at,
    pay.created_at,
    %(batch_id)s
FROM staging.stg_payments pay
JOIN staging.stg_orders o             ON o.id = pay.order_id
JOIN analytics.dim_payment_method pm  ON pm.method_code = pay.method
LEFT JOIN refund_agg ra               ON ra.payment_id = pay.id;

-- 4. analytics.fact_review (Grain: 1 row per review; 748,743 rows; W-02 LEFT JOIN preserves nullable order_id)
INSERT INTO analytics.fact_review (
    review_id, order_id, review_date_key, restaurant_sk,
    branch_sk, customer_sk, product_sk, category_sk,
    parent_order_status, rating, has_comment, comment_length,
    is_approved, is_completed_order_review, dq_non_completed_order_review,
    created_at, _batch_id
)
SELECT
    rv.id                                                               AS review_id,
    rv.order_id,
    COALESCE(TO_CHAR(rv.created_at, 'YYYYMMDD')::INTEGER, -1)           AS review_date_key,
    1                                                                   AS restaurant_sk,
    COALESCE(o.branch_id, -1)                                           AS branch_sk,
    COALESCE(rv.customer_id, -1)                                        AS customer_sk,
    rv.product_id                                                       AS product_sk,
    p.category_id                                                       AS category_sk,
    o.status                                                            AS parent_order_status,
    rv.rating::SMALLINT,
    rv.has_comment,
    rv.comment_length,
    rv.is_approved,
    rv.is_completed_order_review,
    rv.dq_non_completed_order_review,
    rv.created_at,
    %(batch_id)s
FROM staging.stg_reviews rv
LEFT JOIN staging.stg_orders o ON o.id = rv.order_id
JOIN staging.stg_products p    ON p.id = rv.product_id;
