-- ============================================================================
-- FoodPulse Phase 4: 9 BI-Ready Reporting Views (`analytics.vw_*`) & BI Grants
-- ============================================================================
-- Design Guarantees:
--   1. Every multi-fact view pre-aggregates each fact table in its own CTE at
--      the target grain BEFORE joining (ZERO fan-out / double counting).
--   2. Completed-order revenue scope (`is_completed = TRUE`) is default;
--      non-completed, cancelled, pending, and refunded totals are shown explicitly.
--   3. Stored VAT (`stored_vat_bdt`) is always aggregated directly (never ROUND()).
--   4. Partial boundary months (`2026-01`, `2026-06`) are flagged explicitly and
--      excluded from MoM growth percentages.
--   5. `foodpulse_bi_ro` receives SELECT on all `analytics` tables and views ONLY.

-- 1. Executive KPI Summary (Grain: 1 overall executive row)
CREATE OR REPLACE VIEW analytics.vw_executive_kpi_summary AS
WITH ord AS (
    SELECT
        COUNT(*)                                                                        AS total_orders_all,
        COUNT(*) FILTER (WHERE is_completed)                                            AS completed_orders,
        COUNT(*) FILTER (WHERE is_in_flight)                                            AS in_flight_orders,
        COUNT(*) FILTER (WHERE is_cancelled)                                            AS cancelled_orders,
        ROUND(COUNT(*) FILTER (WHERE is_completed)::NUMERIC / NULLIF(COUNT(*), 0) * 100, 4) AS completion_rate_pct,
        ROUND(COUNT(*) FILTER (WHERE is_cancelled)::NUMERIC / NULLIF(COUNT(*), 0) * 100, 4) AS cancellation_rate_pct,
        SUM(gross_item_value_bdt)        FILTER (WHERE is_completed)                    AS completed_gross_item_value_bdt,
        SUM(item_discount_bdt)           FILTER (WHERE is_completed)                    AS completed_item_discounts_bdt,
        SUM(subtotal_bdt)                FILTER (WHERE is_completed)                    AS completed_subtotal_bdt,
        SUM(coupon_discount_bdt)         FILTER (WHERE is_completed)                    AS completed_coupon_discounts_bdt,
        SUM(net_merchandise_revenue_bdt) FILTER (WHERE is_completed)                    AS completed_net_merchandise_revenue_bdt,
        SUM(delivery_fee_bdt)            FILTER (WHERE is_completed)                    AS completed_delivery_fees_bdt,
        SUM(net_operating_revenue_bdt)   FILTER (WHERE is_completed)                    AS completed_net_operating_revenue_bdt,
        SUM(stored_vat_bdt)              FILTER (WHERE is_completed)                    AS completed_stored_vat_bdt,
        SUM(gross_customer_billed_bdt)   FILTER (WHERE is_completed)                    AS completed_gross_customer_billed_bdt,
        SUM(gross_customer_billed_bdt)                                                  AS all_orders_gross_billed_bdt,
        ROUND(AVG(net_merchandise_revenue_bdt) FILTER (WHERE is_completed), 2)          AS completed_aov_net_merchandise_bdt,
        ROUND(AVG(gross_customer_billed_bdt)   FILTER (WHERE is_completed), 2)          AS completed_aov_gross_billed_bdt,
        SUM(total_units)                 FILTER (WHERE is_completed)                    AS completed_total_units_sold,
        COUNT(DISTINCT placed_date_key)                                                 AS active_order_days
    FROM analytics.fact_order
),
pay AS (
    SELECT
        SUM(payment_amount_bdt) FILTER (WHERE is_paid)                                  AS paid_payments_bdt,
        SUM(payment_amount_bdt) FILTER (WHERE is_pending)                               AS pending_payments_bdt,
        SUM(payment_amount_bdt) FILTER (WHERE is_refunded)                              AS refunded_payments_bdt,
        SUM(processed_refund_amount_bdt)                                                AS processed_refunds_bdt
    FROM analytics.fact_payment
),
rev AS (
    SELECT
        COUNT(*)                                                                        AS total_reviews_all,
        COUNT(*) FILTER (WHERE is_completed_order_review)                               AS completed_order_reviews,
        ROUND(AVG(rating) FILTER (WHERE is_completed_order_review), 4)                  AS avg_completed_order_rating
    FROM analytics.fact_review
)
SELECT
    r.restaurant_name,
    r.currency_code,
    r.active_branch_count,
    o.active_order_days,
    o.total_orders_all,
    o.completed_orders,
    o.in_flight_orders,
    o.cancelled_orders,
    o.completion_rate_pct,
    o.cancellation_rate_pct,
    o.completed_total_units_sold,
    o.completed_gross_item_value_bdt,
    o.completed_item_discounts_bdt,
    o.completed_subtotal_bdt,
    o.completed_coupon_discounts_bdt,
    o.completed_net_merchandise_revenue_bdt,
    o.completed_delivery_fees_bdt,
    o.completed_net_operating_revenue_bdt,
    o.completed_stored_vat_bdt,
    o.completed_gross_customer_billed_bdt,
    o.all_orders_gross_billed_bdt,
    o.completed_aov_net_merchandise_bdt,
    o.completed_aov_gross_billed_bdt,
    p.paid_payments_bdt,
    p.pending_payments_bdt,
    p.refunded_payments_bdt,
    p.processed_refunds_bdt,
    rv.total_reviews_all,
    rv.completed_order_reviews,
    rv.avg_completed_order_rating
FROM analytics.dim_restaurant r
CROSS JOIN ord o
CROSS JOIN pay p
CROSS JOIN rev rv;

-- 2. Daily Revenue (Grain: 1 row per calendar date with orders; 162 rows)
CREATE OR REPLACE VIEW analytics.vw_daily_revenue AS
SELECT
    d.date_key,
    d.full_date,
    d.year_month,
    d.day_name,
    d.is_weekend,
    d.is_holiday,
    d.holiday_name,
    d.is_complete_order_month,
    COUNT(*)                                                                            AS total_orders_all,
    COUNT(*) FILTER (WHERE fo.is_completed)                                             AS completed_orders,
    COUNT(*) FILTER (WHERE fo.is_cancelled)                                             AS cancelled_orders,
    COUNT(*) FILTER (WHERE fo.is_completed AND fo.order_type = 'delivery')              AS completed_delivery_orders,
    COUNT(*) FILTER (WHERE fo.is_completed AND fo.order_type = 'dine_in')               AS completed_dine_in_orders,
    COALESCE(SUM(fo.gross_item_value_bdt)        FILTER (WHERE fo.is_completed), 0.00)  AS gross_item_value_bdt,
    COALESCE(SUM(fo.item_discount_bdt)           FILTER (WHERE fo.is_completed), 0.00)  AS item_discounts_bdt,
    COALESCE(SUM(fo.subtotal_bdt)                FILTER (WHERE fo.is_completed), 0.00)  AS subtotal_bdt,
    COALESCE(SUM(fo.coupon_discount_bdt)         FILTER (WHERE fo.is_completed), 0.00)  AS coupon_discounts_bdt,
    COALESCE(SUM(fo.net_merchandise_revenue_bdt) FILTER (WHERE fo.is_completed), 0.00)  AS net_merchandise_revenue_bdt,
    COALESCE(SUM(fo.delivery_fee_bdt)            FILTER (WHERE fo.is_completed), 0.00)  AS delivery_fees_bdt,
    COALESCE(SUM(fo.net_operating_revenue_bdt)   FILTER (WHERE fo.is_completed), 0.00)  AS net_operating_revenue_bdt,
    COALESCE(SUM(fo.stored_vat_bdt)              FILTER (WHERE fo.is_completed), 0.00)  AS stored_vat_bdt,
    COALESCE(SUM(fo.gross_customer_billed_bdt)   FILTER (WHERE fo.is_completed), 0.00)  AS gross_customer_billed_bdt,
    ROUND(AVG(fo.net_merchandise_revenue_bdt)    FILTER (WHERE fo.is_completed), 2)     AS aov_net_merchandise_bdt,
    ROUND(AVG(fo.gross_customer_billed_bdt)      FILTER (WHERE fo.is_completed), 2)     AS aov_gross_billed_bdt
FROM analytics.fact_order fo
JOIN analytics.dim_date d ON d.date_key = fo.placed_date_key
GROUP BY
    d.date_key, d.full_date, d.year_month, d.day_name,
    d.is_weekend, d.is_holiday, d.holiday_name, d.is_complete_order_month
ORDER BY d.full_date;

-- 3. Monthly Revenue (Grain: 1 row per year_month with orders; 6 rows; guards partial months)
CREATE OR REPLACE VIEW analytics.vw_monthly_revenue AS
WITH monthly AS (
    SELECT
        d.calendar_year,
        d.month_number,
        d.month_name,
        d.year_month,
        BOOL_AND(d.is_complete_order_month)                                             AS is_complete_order_month,
        COUNT(DISTINCT d.full_date)                                                     AS active_days,
        COUNT(*)                                                                        AS total_orders_all,
        COUNT(*) FILTER (WHERE fo.is_completed)                                         AS completed_orders,
        COUNT(*) FILTER (WHERE fo.is_cancelled)                                         AS cancelled_orders,
        COALESCE(SUM(fo.gross_item_value_bdt)        FILTER (WHERE fo.is_completed), 0.00) AS gross_item_value_bdt,
        COALESCE(SUM(fo.item_discount_bdt)           FILTER (WHERE fo.is_completed), 0.00) AS item_discounts_bdt,
        COALESCE(SUM(fo.subtotal_bdt)                FILTER (WHERE fo.is_completed), 0.00) AS subtotal_bdt,
        COALESCE(SUM(fo.coupon_discount_bdt)         FILTER (WHERE fo.is_completed), 0.00) AS coupon_discounts_bdt,
        COALESCE(SUM(fo.net_merchandise_revenue_bdt) FILTER (WHERE fo.is_completed), 0.00) AS net_merchandise_revenue_bdt,
        COALESCE(SUM(fo.delivery_fee_bdt)            FILTER (WHERE fo.is_completed), 0.00) AS delivery_fees_bdt,
        COALESCE(SUM(fo.net_operating_revenue_bdt)   FILTER (WHERE fo.is_completed), 0.00) AS net_operating_revenue_bdt,
        COALESCE(SUM(fo.stored_vat_bdt)              FILTER (WHERE fo.is_completed), 0.00) AS stored_vat_bdt,
        COALESCE(SUM(fo.gross_customer_billed_bdt)   FILTER (WHERE fo.is_completed), 0.00) AS gross_customer_billed_bdt,
        ROUND(AVG(fo.net_merchandise_revenue_bdt)    FILTER (WHERE fo.is_completed), 2)    AS aov_net_merchandise_bdt
    FROM analytics.fact_order fo
    JOIN analytics.dim_date d ON d.date_key = fo.placed_date_key
    GROUP BY d.calendar_year, d.month_number, d.month_name, d.year_month
),
with_lag AS (
    SELECT
        m.*,
        ROUND(m.net_merchandise_revenue_bdt / NULLIF(m.active_days, 0), 2) AS avg_daily_net_merchandise_bdt,
        LAG(m.net_merchandise_revenue_bdt) OVER (ORDER BY m.year_month)    AS prev_net_merchandise_bdt,
        LAG(m.is_complete_order_month)     OVER (ORDER BY m.year_month)    AS prev_is_complete_month
    FROM monthly m
)
SELECT
    calendar_year,
    month_number,
    month_name,
    year_month,
    is_complete_order_month,
    active_days,
    total_orders_all,
    completed_orders,
    cancelled_orders,
    gross_item_value_bdt,
    item_discounts_bdt,
    subtotal_bdt,
    coupon_discounts_bdt,
    net_merchandise_revenue_bdt,
    delivery_fees_bdt,
    net_operating_revenue_bdt,
    stored_vat_bdt,
    gross_customer_billed_bdt,
    aov_net_merchandise_bdt,
    avg_daily_net_merchandise_bdt,
    -- Compute MoM growth ONLY across consecutive complete months (never distort partial Jan/Jun)
    CASE
        WHEN is_complete_order_month AND COALESCE(prev_is_complete_month, FALSE) AND prev_net_merchandise_bdt > 0
        THEN ROUND((net_merchandise_revenue_bdt - prev_net_merchandise_bdt) / prev_net_merchandise_bdt * 100, 2)
        ELSE NULL
    END AS mom_net_merchandise_growth_pct
FROM with_lag
ORDER BY year_month;

-- 4. Order Volume & Status (Grain: 1 row per order_type x order_status; all 1,000,000 orders)
CREATE OR REPLACE VIEW analytics.vw_order_volume_and_status AS
WITH tot AS (
    SELECT COUNT(*)::NUMERIC AS all_orders FROM analytics.fact_order
)
SELECT
    fo.order_type,
    fo.order_status,
    fo.is_completed,
    fo.is_cancelled,
    fo.is_in_flight,
    COUNT(*)                                                                AS order_count,
    ROUND(COUNT(*)::NUMERIC / NULLIF(t.all_orders, 0) * 100, 4)             AS pct_of_all_orders,
    SUM(fo.subtotal_bdt)                                                    AS subtotal_bdt,
    SUM(fo.coupon_discount_bdt)                                             AS coupon_discounts_bdt,
    SUM(fo.net_merchandise_revenue_bdt)                                     AS net_merchandise_revenue_bdt,
    SUM(fo.delivery_fee_bdt)                                                AS delivery_fees_bdt,
    SUM(fo.stored_vat_bdt)                                                  AS stored_vat_bdt,
    SUM(fo.gross_customer_billed_bdt)                                       AS gross_customer_billed_bdt,
    COUNT(*) FILTER (WHERE fo.dq_invalid_channel_status)                    AS invalid_channel_status_count
FROM analytics.fact_order fo
CROSS JOIN tot t
GROUP BY
    fo.order_type, fo.order_status, fo.is_completed, fo.is_cancelled, fo.is_in_flight, t.all_orders
ORDER BY order_count DESC, fo.order_type, fo.order_status;

-- 5. Product & Category Performance (Grain: 1 row per product; 20 rows; zero fan-out via separate CTEs)
CREATE OR REPLACE VIEW analytics.vw_product_category_performance AS
WITH item_agg AS (
    SELECT
        product_sk,
        COUNT(*)                                    AS completed_line_items,
        COUNT(DISTINCT order_id)                    AS completed_orders_with_product,
        SUM(quantity)                               AS completed_units_sold,
        SUM(gross_item_value_bdt)                   AS completed_gross_item_value_bdt,
        SUM(item_discount_bdt)                      AS completed_item_discounts_bdt,
        SUM(line_subtotal_bdt)                      AS completed_line_subtotal_bdt
    FROM analytics.fact_order_item
    WHERE is_completed_order = TRUE
    GROUP BY product_sk
),
cat_tot AS (
    SELECT
        category_sk,
        SUM(line_subtotal_bdt) AS category_line_subtotal_bdt
    FROM analytics.fact_order_item
    WHERE is_completed_order = TRUE
    GROUP BY category_sk
),
rev_agg AS (
    SELECT
        product_sk,
        COUNT(*)                                                    AS completed_review_count,
        ROUND(AVG(rating), 4)                                       AS avg_completed_rating
    FROM analytics.fact_review
    WHERE is_completed_order_review = TRUE
    GROUP BY product_sk
)
SELECT
    p.product_sk,
    p.product_name,
    c.category_sk,
    c.category_name,
    c.display_order                                                 AS category_display_order,
    p.catalog_price_bdt,
    p.discounted_price_bdt,
    p.has_catalog_discount,
    p.is_seasonal,
    p.is_available,
    COALESCE(ia.completed_line_items, 0)                            AS completed_line_items,
    COALESCE(ia.completed_orders_with_product, 0)                   AS completed_orders_with_product,
    COALESCE(ia.completed_units_sold, 0)                            AS completed_units_sold,
    COALESCE(ia.completed_gross_item_value_bdt, 0.00)               AS completed_gross_item_value_bdt,
    COALESCE(ia.completed_item_discounts_bdt, 0.00)                 AS completed_item_discounts_bdt,
    COALESCE(ia.completed_line_subtotal_bdt, 0.00)                  AS completed_line_subtotal_bdt,
    ROUND(
        COALESCE(ia.completed_line_subtotal_bdt, 0.00) / NULLIF(ct.category_line_subtotal_bdt, 0) * 100,
        2
    )                                                               AS pct_of_category_subtotal,
    COALESCE(ra.completed_review_count, 0)                          AS completed_review_count,
    ra.avg_completed_rating
FROM analytics.dim_product p
JOIN analytics.dim_category c   ON c.category_sk = p.category_sk
LEFT JOIN item_agg ia           ON ia.product_sk = p.product_sk
LEFT JOIN cat_tot ct            ON ct.category_sk = p.category_sk
LEFT JOIN rev_agg ra            ON ra.product_sk = p.product_sk
ORDER BY completed_line_subtotal_bdt DESC, p.product_sk;

-- 6. Branch Performance (Grain: 1 row per branch; 3 rows; zero fan-out via separate CTEs)
CREATE OR REPLACE VIEW analytics.vw_branch_performance AS
WITH ord_agg AS (
    SELECT
        branch_sk,
        COUNT(*)                                                                        AS total_orders_all,
        COUNT(*) FILTER (WHERE is_completed)                                            AS completed_orders,
        COUNT(*) FILTER (WHERE is_cancelled)                                            AS cancelled_orders,
        ROUND(COUNT(*) FILTER (WHERE is_cancelled)::NUMERIC / NULLIF(COUNT(*), 0) * 100, 4) AS cancellation_rate_pct,
        COUNT(*) FILTER (WHERE is_completed AND order_type = 'delivery')                AS completed_delivery_orders,
        COUNT(*) FILTER (WHERE is_completed AND order_type = 'dine_in')                 AS completed_dine_in_orders,
        ROUND(
            COUNT(*) FILTER (WHERE is_completed AND order_type = 'delivery')::NUMERIC
            / NULLIF(COUNT(*) FILTER (WHERE is_completed), 0) * 100, 2
        )                                                                               AS delivery_share_pct,
        SUM(gross_item_value_bdt)        FILTER (WHERE is_completed)                    AS completed_gross_item_value_bdt,
        SUM(item_discount_bdt)           FILTER (WHERE is_completed)                    AS completed_item_discounts_bdt,
        SUM(subtotal_bdt)                FILTER (WHERE is_completed)                    AS completed_subtotal_bdt,
        SUM(coupon_discount_bdt)         FILTER (WHERE is_completed)                    AS completed_coupon_discounts_bdt,
        SUM(net_merchandise_revenue_bdt) FILTER (WHERE is_completed)                    AS completed_net_merchandise_revenue_bdt,
        SUM(delivery_fee_bdt)            FILTER (WHERE is_completed)                    AS completed_delivery_fees_bdt,
        SUM(net_operating_revenue_bdt)   FILTER (WHERE is_completed)                    AS completed_net_operating_revenue_bdt,
        SUM(stored_vat_bdt)              FILTER (WHERE is_completed)                    AS completed_stored_vat_bdt,
        SUM(gross_customer_billed_bdt)   FILTER (WHERE is_completed)                    AS completed_gross_customer_billed_bdt,
        ROUND(AVG(net_merchandise_revenue_bdt) FILTER (WHERE is_completed), 2)          AS aov_net_merchandise_bdt,
        ROUND(AVG(gross_customer_billed_bdt)   FILTER (WHERE is_completed), 2)          AS aov_gross_billed_bdt
    FROM analytics.fact_order
    GROUP BY branch_sk
),
rev_agg AS (
    SELECT
        branch_sk,
        COUNT(*) FILTER (WHERE is_completed_order_review)                               AS completed_review_count,
        ROUND(AVG(rating) FILTER (WHERE is_completed_order_review), 4)                  AS avg_completed_rating
    FROM analytics.fact_review
    GROUP BY branch_sk
),
tot_rev AS (
    SELECT SUM(net_merchandise_revenue_bdt) FILTER (WHERE is_completed) AS total_net_merch
    FROM analytics.fact_order
)
SELECT
    b.branch_sk,
    b.branch_name,
    r.restaurant_name,
    b.is_active,
    oa.total_orders_all,
    oa.completed_orders,
    oa.cancelled_orders,
    oa.cancellation_rate_pct,
    oa.completed_delivery_orders,
    oa.completed_dine_in_orders,
    oa.delivery_share_pct,
    oa.completed_gross_item_value_bdt,
    oa.completed_item_discounts_bdt,
    oa.completed_subtotal_bdt,
    oa.completed_coupon_discounts_bdt,
    oa.completed_net_merchandise_revenue_bdt,
    ROUND(oa.completed_net_merchandise_revenue_bdt / NULLIF(tr.total_net_merch, 0) * 100, 2) AS pct_of_total_net_merchandise,
    oa.completed_delivery_fees_bdt,
    oa.completed_net_operating_revenue_bdt,
    oa.completed_stored_vat_bdt,
    oa.completed_gross_customer_billed_bdt,
    oa.aov_net_merchandise_bdt,
    oa.aov_gross_billed_bdt,
    COALESCE(ra.completed_review_count, 0)                                              AS completed_review_count,
    ra.avg_completed_rating
FROM analytics.dim_branch b
JOIN analytics.dim_restaurant r ON r.restaurant_sk = b.restaurant_sk
JOIN ord_agg oa                 ON oa.branch_sk = b.branch_sk
LEFT JOIN rev_agg ra            ON ra.branch_sk = b.branch_sk
CROSS JOIN tot_rev tr
WHERE b.is_unknown_sentinel = FALSE
ORDER BY oa.completed_net_merchandise_revenue_bdt DESC;

-- 7. Payment Method Analysis (Grain: 1 row per method_code x payment_status)
CREATE OR REPLACE VIEW analytics.vw_payment_method_analysis AS
WITH paid_tot AS (
    SELECT SUM(payment_amount_bdt) FILTER (WHERE is_paid) AS total_paid_bdt
    FROM analytics.fact_payment
)
SELECT
    pm.payment_method_sk,
    pm.method_code,
    pm.method_group,
    pm.is_digital_payment,
    fp.payment_status,
    COUNT(*)                                                                AS payment_count,
    SUM(fp.payment_amount_bdt)                                              AS payment_amount_bdt,
    SUM(fp.processed_refund_amount_bdt)                                     AS processed_refund_amount_bdt,
    SUM(fp.refund_count)                                                    AS processed_refund_count,
    CASE
        WHEN fp.payment_status = 'paid'
        THEN ROUND(SUM(fp.payment_amount_bdt) / NULLIF(pt.total_paid_bdt, 0) * 100, 2)
        ELSE 0.00
    END                                                                     AS pct_of_paid_volume
FROM analytics.fact_payment fp
JOIN analytics.dim_payment_method pm ON pm.payment_method_sk = fp.payment_method_sk
CROSS JOIN paid_tot pt
GROUP BY
    pm.payment_method_sk, pm.method_code, pm.method_group, pm.is_digital_payment,
    fp.payment_status, pt.total_paid_bdt
ORDER BY fp.payment_status, payment_amount_bdt DESC;

-- 8. Coupon & Discount Analysis (Grain: 1 row per coupon x order_type; excludes NO_COUPON sentinel)
CREATE OR REPLACE VIEW analytics.vw_coupon_discount_analysis AS
SELECT
    c.coupon_sk,
    c.coupon_code,
    c.title,
    c.discount_type,
    c.discount_value_bdt                                                                AS configured_discount_value,
    c.is_freedel_coupon,
    fo.order_type,
    COUNT(*)                                                                            AS total_redemptions_all,
    COUNT(*) FILTER (WHERE fo.is_completed)                                             AS completed_redemptions,
    SUM(fo.coupon_discount_bdt)                                                         AS all_coupon_discounts_bdt,
    COALESCE(SUM(fo.coupon_discount_bdt)         FILTER (WHERE fo.is_completed), 0.00)  AS completed_coupon_discounts_bdt,
    ROUND(AVG(fo.coupon_discount_bdt)            FILTER (WHERE fo.is_completed), 2)     AS avg_completed_coupon_discount_bdt,
    COALESCE(SUM(fo.subtotal_bdt)                FILTER (WHERE fo.is_completed), 0.00)  AS completed_order_subtotal_bdt,
    COALESCE(SUM(fo.net_merchandise_revenue_bdt) FILTER (WHERE fo.is_completed), 0.00)  AS completed_net_merchandise_revenue_bdt,
    COALESCE(SUM(fo.delivery_fee_bdt)            FILTER (WHERE fo.is_completed), 0.00)  AS completed_delivery_fees_bdt,
    COUNT(*) FILTER (WHERE fo.dq_dine_in_freedel_coupon)                                AS flagged_dine_in_freedel_orders
FROM analytics.fact_order fo
JOIN analytics.dim_coupon c ON c.coupon_sk = fo.coupon_sk
WHERE c.is_unknown_sentinel = FALSE
GROUP BY
    c.coupon_sk, c.coupon_code, c.title, c.discount_type,
    c.discount_value_bdt, c.is_freedel_coupon, fo.order_type
ORDER BY completed_coupon_discounts_bdt DESC, c.coupon_code, fo.order_type;

-- 9. Review Analysis (Grain: 1 row per product x is_completed_order_review; surfaces 3-5 star synthetic floor)
CREATE OR REPLACE VIEW analytics.vw_review_analysis AS
SELECT
    p.product_sk,
    p.product_name,
    c.category_sk,
    c.category_name,
    fr.is_completed_order_review,
    COUNT(*)                                                        AS review_count,
    ROUND(AVG(fr.rating), 4)                                        AS avg_rating,
    COUNT(*) FILTER (WHERE fr.rating = 1)                           AS rating_1_star_count,
    COUNT(*) FILTER (WHERE fr.rating = 2)                           AS rating_2_star_count,
    COUNT(*) FILTER (WHERE fr.rating = 3)                           AS rating_3_star_count,
    COUNT(*) FILTER (WHERE fr.rating = 4)                           AS rating_4_star_count,
    COUNT(*) FILTER (WHERE fr.rating = 5)                           AS rating_5_star_count,
    ROUND(COUNT(*) FILTER (WHERE fr.is_approved)::NUMERIC / NULLIF(COUNT(*), 0) * 100, 2) AS approved_pct,
    ROUND(COUNT(*) FILTER (WHERE fr.has_comment)::NUMERIC / NULLIF(COUNT(*), 0) * 100, 2) AS comment_rate_pct,
    (COUNT(*) FILTER (WHERE fr.rating IN (1, 2)) = 0)               AS dq_zero_low_star_synthetic_floor
FROM analytics.fact_review fr
JOIN analytics.dim_product p  ON p.product_sk = fr.product_sk
JOIN analytics.dim_category c ON c.category_sk = fr.category_sk
GROUP BY
    p.product_sk, p.product_name, c.category_sk, c.category_name, fr.is_completed_order_review
ORDER BY fr.is_completed_order_review DESC, review_count DESC, p.product_sk;

-- ============================================================================
-- EXPLICIT BI READ-ONLY GRANTS ON ALL ANALYTICS TABLES & VIEWS
-- ============================================================================
GRANT USAGE ON SCHEMA analytics TO foodpulse_bi_ro;
GRANT SELECT ON ALL TABLES IN SCHEMA analytics TO foodpulse_bi_ro;
REVOKE ALL ON SCHEMA raw, staging, audit FROM foodpulse_bi_ro;
REVOKE ALL ON ALL TABLES IN SCHEMA raw, staging, audit FROM foodpulse_bi_ro;
