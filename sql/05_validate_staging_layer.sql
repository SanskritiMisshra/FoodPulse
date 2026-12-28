-- ============================================================================
-- FoodPulse Phase 3: Standalone SQL Staging Reconciliation & Validation Script
-- ============================================================================
-- Can be run directly via psql against database `foodpulse` as `foodpulse_etl`.

-- 1. Latest Staging Batch Summary
SELECT
    batch_id, status, tables_planned, tables_completed, tables_failed,
    total_raw_rows, total_staged_rows, total_hard_rejected, total_soft_flagged,
    c_free_gib_start, c_free_gib_end, d_free_gib_start, d_free_gib_end, duration_sec
FROM audit.staging_batches
ORDER BY batch_id DESC
LIMIT 5;

-- 2. Per-Table Row-Count Reconciliation (Latest Completed Batch, Latest SUCCESS Attempt Per Table)
WITH latest_success AS (
    SELECT DISTINCT ON (l.target_table)
        l.log_id,
        l.source_table, l.target_table,
        l.raw_row_count, l.staged_row_count, l.hard_rejected_count,
        l.soft_flagged_count, l.reconciled, l.duration_sec, l.status
    FROM audit.staging_table_logs l
    WHERE l.batch_id = (SELECT MAX(batch_id) FROM audit.staging_batches WHERE status = 'COMPLETED')
      AND l.status = 'SUCCESS'
    ORDER BY l.target_table, l.log_id DESC
)
SELECT
    source_table, target_table,
    raw_row_count, staged_row_count, hard_rejected_count,
    soft_flagged_count, reconciled, duration_sec, status
FROM latest_success
ORDER BY log_id;

-- 3. Quarantine / Rejected Records Breakdown
SELECT
    target_table, rejection_type, rule_code, severity, COUNT(*) AS row_count
FROM staging.stg_rejected_records
GROUP BY target_table, rejection_type, rule_code, severity
ORDER BY rejection_type, target_table, rule_code;

-- 4. Exact NUMERIC Financial Pipeline Reconciliation (999,950 Completed Orders)
SELECT
    COUNT(*) FILTER (WHERE status = 'completed')                                AS completed_orders,
    SUM(item_discount_bdt) FILTER (WHERE status = 'completed')                  AS completed_item_discounts_bdt,
    SUM(subtotal_bdt) FILTER (WHERE status = 'completed')                       AS completed_subtotal_bdt,
    SUM(coupon_discount_bdt) FILTER (WHERE status = 'completed')                AS completed_coupon_discounts_bdt,
    SUM(net_merchandise_revenue_bdt) FILTER (WHERE status = 'completed')        AS completed_net_merchandise_rev_bdt,
    SUM(delivery_fee_bdt) FILTER (WHERE status = 'completed')                   AS completed_delivery_fees_bdt,
    SUM(net_operating_revenue_bdt) FILTER (WHERE status = 'completed')          AS completed_net_operating_rev_bdt,
    SUM(tax_bdt) FILTER (WHERE status = 'completed')                            AS completed_vat_bdt,
    SUM(total_amount_bdt) FILTER (WHERE status = 'completed')                   AS completed_gross_billed_bdt,
    SUM(total_amount_bdt)                                                       AS all_orders_gross_billed_bdt
FROM staging.stg_orders;

-- 5. Order-Items Gross Value & Payment/Refund Reconciliation
SELECT
    SUM(oi.gross_item_value_bdt) AS completed_gross_item_value_bdt
FROM staging.stg_order_items oi
JOIN staging.stg_orders o ON o.id = oi.order_id
WHERE o.status = 'completed';

SELECT status, COUNT(*) AS payment_count, SUM(amount_bdt) AS total_amount_bdt
FROM staging.stg_payments
GROUP BY status
ORDER BY status;

SELECT status, COUNT(*) AS refund_count, SUM(amount_bdt) AS total_refund_bdt
FROM staging.stg_refunds
GROUP BY status
ORDER BY status;

-- 6. Latest Batch Data Quality Rule Results
SELECT
    rule_code, target_table, dimension, severity, rule_type,
    total_evaluated, failed_count, failure_pct, status
FROM audit.staging_dq_results
WHERE batch_id = (SELECT MAX(batch_id) FROM audit.staging_batches)
ORDER BY rule_type, target_table, rule_code;
