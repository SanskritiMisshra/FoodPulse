-- ============================================================================
-- FoodPulse Phase 2: Independent PostgreSQL Financial & Row-Count Validation
-- ============================================================================

-- 1. Table count in raw schema (expect 44)
SELECT COUNT(*) AS raw_table_count
FROM information_schema.tables
WHERE table_schema = 'raw' AND table_type = 'BASE TABLE';

-- 2. Financial reconciliation on completed orders (expect exact match to Phase 0 & Phase 1)
SELECT
    COUNT(*)                                                        AS completed_orders,
    SUM(subtotal + discount_amount)                                 AS gross_item_value_bdt,
    SUM(discount_amount)                                            AS item_discounts_bdt,
    SUM(subtotal)                                                   AS order_subtotal_bdt,
    SUM(coupon_discount)                                            AS coupon_discounts_bdt,
    SUM(subtotal - coupon_discount)                                 AS net_merchandise_revenue_bdt,
    SUM(delivery_fee)                                               AS delivery_fees_bdt,
    SUM(subtotal - coupon_discount + delivery_fee)                  AS net_operating_revenue_bdt,
    SUM(tax)                                                        AS vat_tax_bdt,
    SUM(total_amount)                                               AS gross_customer_billed_bdt
FROM raw.orders
WHERE status = 'completed';

-- 3. Order items reconciliation (completed vs all)
SELECT
    COUNT(*)                                                        AS completed_order_item_lines,
    SUM(oi.quantity * oi.unit_price)                                AS items_gross_value_bdt,
    SUM(oi.discount)                                                AS items_discount_bdt,
    SUM(oi.subtotal)                                                AS items_subtotal_bdt
FROM raw.order_items oi
JOIN raw.orders o ON o.id = oi.order_id
WHERE o.status = 'completed';

-- 4. Payments & Refunds reconciliation
SELECT
    status,
    COUNT(*)        AS payment_rows,
    SUM(amount)     AS payment_amount_bdt
FROM raw.payments
GROUP BY status
ORDER BY status;

SELECT
    status,
    COUNT(*)        AS refund_rows,
    SUM(amount)     AS refund_amount_bdt
FROM raw.refunds
GROUP BY status
ORDER BY status;
