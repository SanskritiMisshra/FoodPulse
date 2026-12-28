"""Comprehensive Phase 3 Data Quality, Financial Reconciliation & Governance Validator."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

import psycopg

from foodpulse.warehouse.db import get_connection

from .config import (
    PHASE_2_FINANCIAL_BENCHMARKS,
    STAGING_TABLE_ORDER,
    StagingConfig,
    check_disk_space_guard,
)


@dataclass(slots=True)
class DQRuleCheck:
    rule_code: str
    target_table: str
    dimension: str
    severity: str
    rule_type: str  # HARD_GATE or DOCUMENTED_ANOMALY
    total_evaluated: int
    failed_count: int
    failure_pct: float
    status: str  # PASS, FAIL, FLAGGED_ANOMALY
    details: str


@dataclass(slots=True)
class FinancialBenchmarkCheck:
    metric: str
    expected: str
    actual: str
    diff: str
    passed: bool


@dataclass(slots=True)
class StagingValidationReport:
    batch_id: int
    dq_checks: list[DQRuleCheck] = field(default_factory=list)
    financial_checks: list[FinancialBenchmarkCheck] = field(default_factory=list)
    row_reconciliation: list[dict] = field(default_factory=list)
    rejection_summary: list[dict] = field(default_factory=list)
    raw_table_count: int = 0
    raw_total_rows: int = 0
    raw_immutable_ok: bool = False
    bi_role_blocked_from_staging: bool = False
    staging_pii_columns_found: list[str] = field(default_factory=list)
    c_free_gib: float = 0.0
    d_free_gib: float = 0.0

    @property
    def all_hard_gates_passed(self) -> bool:
        dq_ok = all(c.status == "PASS" for c in self.dq_checks if c.rule_type == "HARD_GATE")
        fin_ok = all(f.passed for f in self.financial_checks)
        rec_ok = all(r["reconciled"] for r in self.row_reconciliation)
        pii_ok = len(self.staging_pii_columns_found) == 0
        return dq_ok and fin_ok and rec_ok and pii_ok and self.raw_immutable_ok and self.bi_role_blocked_from_staging


_FORBIDDEN_STAGING_PII_COLUMNS = {
    "password_hash",
    "email",
    "phone",
    "recipient_name",
    "recipient_phone",
    "address_snapshot",
    "address_line",
    "license_number",
    "vehicle_number",
    "referral_code",
}


def _evaluate_dq_rules(
    cur: psycopg.Cursor,
    stg: str,
) -> list[DQRuleCheck]:
    """Run 24 structured DQ checks covering hard integrity gates and documented anomalies."""
    rule_queries: list[tuple[str, str, str, str, str, str, str]] = [
        # (rule_code, table, dimension, severity, rule_type, sql_returning_total_and_failed, details)
        (
            "PK_UNIQUENESS_ORDERS",
            "stg_orders",
            "Uniqueness",
            "CRITICAL",
            "HARD_GATE",
            f"SELECT COUNT(*), COUNT(*) - COUNT(DISTINCT id) FROM {stg}.stg_orders;",
            "Primary key id must be 100% unique on stg_orders",
        ),
        (
            "PK_UNIQUENESS_ORDER_ITEMS",
            "stg_order_items",
            "Uniqueness",
            "CRITICAL",
            "HARD_GATE",
            f"SELECT COUNT(*), COUNT(*) - COUNT(DISTINCT id) FROM {stg}.stg_order_items;",
            "Primary key id must be 100% unique on stg_order_items",
        ),
        (
            "PK_UNIQUENESS_PAYMENTS",
            "stg_payments",
            "Uniqueness",
            "CRITICAL",
            "HARD_GATE",
            f"SELECT COUNT(*), COUNT(*) - COUNT(DISTINCT id) FROM {stg}.stg_payments;",
            "Primary key id must be 100% unique on stg_payments",
        ),
        (
            "FK_ORDER_ITEMS_TO_ORDERS",
            "stg_order_items",
            "Referential Integrity",
            "CRITICAL",
            "HARD_GATE",
            f"""
            SELECT COUNT(*),
                   COUNT(*) FILTER (WHERE o.id IS NULL)
            FROM {stg}.stg_order_items oi
            LEFT JOIN {stg}.stg_orders o ON o.id = oi.order_id;
            """,
            "Every staged order item must match a staged parent order",
        ),
        (
            "FK_PAYMENTS_TO_ORDERS",
            "stg_payments",
            "Referential Integrity",
            "CRITICAL",
            "HARD_GATE",
            f"""
            SELECT COUNT(*),
                   COUNT(*) FILTER (WHERE o.id IS NULL)
            FROM {stg}.stg_payments p
            LEFT JOIN {stg}.stg_orders o ON o.id = p.order_id;
            """,
            "Every staged payment must match a staged parent order",
        ),
        (
            "FK_REFUNDS_TO_PAYMENTS",
            "stg_refunds",
            "Referential Integrity",
            "CRITICAL",
            "HARD_GATE",
            f"""
            SELECT COUNT(*),
                   COUNT(*) FILTER (WHERE p.id IS NULL)
            FROM {stg}.stg_refunds r
            LEFT JOIN {stg}.stg_payments p ON p.id = r.payment_id;
            """,
            "Every staged refund must match a staged payment",
        ),
        (
            "FK_DELIVERIES_TO_ORDERS",
            "stg_deliveries",
            "Referential Integrity",
            "CRITICAL",
            "HARD_GATE",
            f"""
            SELECT COUNT(*),
                   COUNT(*) FILTER (WHERE o.id IS NULL)
            FROM {stg}.stg_deliveries d
            LEFT JOIN {stg}.stg_orders o ON o.id = d.order_id;
            """,
            "Every staged delivery must match a staged parent order",
        ),
        (
            "FK_REVIEWS_TO_PRODUCTS_AND_CUSTOMERS",
            "stg_reviews",
            "Referential Integrity",
            "CRITICAL",
            "HARD_GATE",
            f"""
            SELECT COUNT(*),
                   COUNT(*) FILTER (WHERE c.id IS NULL OR p.id IS NULL)
            FROM {stg}.stg_reviews r
            LEFT JOIN {stg}.stg_customers c ON c.id = r.customer_id
            LEFT JOIN {stg}.stg_products p ON p.id = r.product_id;
            """,
            "Every staged review must link to valid customer and product",
        ),
        (
            "COMPLETENESS_ORDER_REQUIRED_FIELDS",
            "stg_orders",
            "Completeness",
            "CRITICAL",
            "HARD_GATE",
            f"""
            SELECT COUNT(*),
                   COUNT(*) FILTER (
                       WHERE order_number IS NULL OR branch_id IS NULL OR placed_at IS NULL
                          OR status IS NULL OR subtotal_bdt IS NULL OR total_amount_bdt IS NULL
                   )
            FROM {stg}.stg_orders;
            """,
            "Required business keys, placed_at, status, and monetary totals must be non-null",
        ),
        (
            "VALIDITY_ORDER_FINANCIAL_FORMULA",
            "stg_orders",
            "Validity",
            "CRITICAL",
            "HARD_GATE",
            f"""
            SELECT COUNT(*),
                   COUNT(*) FILTER (WHERE dq_financial_formula_mismatch = TRUE)
            FROM {stg}.stg_orders;
            """,
            "Exact NUMERIC check: total_amount = subtotal - coupon_discount + delivery_fee + tax",
        ),
        (
            "VALIDITY_ORDER_ITEM_LINE_MATH",
            "stg_order_items",
            "Validity",
            "CRITICAL",
            "HARD_GATE",
            f"""
            SELECT COUNT(*),
                   COUNT(*) FILTER (WHERE dq_line_math_mismatch = TRUE)
            FROM {stg}.stg_order_items;
            """,
            "Exact NUMERIC check: line_subtotal = quantity * unit_price - item_discount",
        ),
        (
            "CONSISTENCY_ORDER_SUBTOTAL_VS_ITEMS",
            "stg_orders",
            "Consistency",
            "CRITICAL",
            "HARD_GATE",
            f"""
            WITH item_agg AS (
                SELECT order_id,
                       SUM(line_subtotal_bdt) AS sum_sub,
                       SUM(item_discount_bdt) AS sum_disc
                FROM {stg}.stg_order_items
                GROUP BY order_id
            )
            SELECT COUNT(*),
                   COUNT(*) FILTER (
                       WHERE ia.order_id IS NULL
                          OR o.subtotal_bdt <> ia.sum_sub
                          OR o.item_discount_bdt <> ia.sum_disc
                   )
            FROM {stg}.stg_orders o
            LEFT JOIN item_agg ia ON ia.order_id = o.id;
            """,
            "Every order subtotal_bdt and item_discount_bdt must equal SUM of child stg_order_items",
        ),
        (
            "CONSISTENCY_PAYMENT_AMOUNT_VS_ORDER",
            "stg_payments",
            "Consistency",
            "CRITICAL",
            "HARD_GATE",
            f"""
            SELECT COUNT(*),
                   COUNT(*) FILTER (WHERE dq_order_amount_mismatch = TRUE)
            FROM {stg}.stg_payments;
            """,
            "Every payment amount_bdt must equal parent stg_orders.total_amount_bdt",
        ),
        (
            "CONSISTENCY_PAYMENT_STATUS_VS_ORDER",
            "stg_payments",
            "Consistency",
            "CRITICAL",
            "HARD_GATE",
            f"""
            SELECT COUNT(*),
                   COUNT(*) FILTER (WHERE dq_status_order_mismatch = TRUE)
            FROM {stg}.stg_payments;
            """,
            "Payment status (paid/pending/refunded) must agree with parent order status",
        ),
        (
            "CONSISTENCY_COUPON_REDEMPTION_VS_ORDER",
            "stg_coupon_redemptions",
            "Consistency",
            "CRITICAL",
            "HARD_GATE",
            f"""
            SELECT COUNT(*),
                   COUNT(*) FILTER (WHERE dq_order_coupon_discount_mismatch = TRUE)
            FROM {stg}.stg_coupon_redemptions;
            """,
            "Every coupon_redemption discount_amount_bdt must match stg_orders.coupon_discount_bdt",
        ),
        (
            "VALIDITY_REFUND_NOT_EXCEEDING_PAYMENT",
            "stg_refunds",
            "Validity",
            "CRITICAL",
            "HARD_GATE",
            f"""
            SELECT COUNT(*),
                   COUNT(*) FILTER (WHERE dq_exceeds_payment_amount = TRUE)
            FROM {stg}.stg_refunds;
            """,
            "Refund amount must never exceed associated payment amount",
        ),
        (
            "VALIDITY_DELIVERY_TIMESTAMP_SEQUENCE",
            "stg_deliveries",
            "Timeliness",
            "CRITICAL",
            "HARD_GATE",
            f"""
            SELECT COUNT(*),
                   COUNT(*) FILTER (WHERE dq_timestamp_sequence_invalid = TRUE)
            FROM {stg}.stg_deliveries;
            """,
            "Delivery timestamps must be non-decreasing (placed <= assigned <= picked_up <= delivered)",
        ),
        (
            "VALIDITY_REVIEW_RATING_RANGE",
            "stg_reviews",
            "Validity",
            "CRITICAL",
            "HARD_GATE",
            f"SELECT COUNT(*), COUNT(*) FILTER (WHERE rating NOT BETWEEN 1 AND 5) FROM {stg}.stg_reviews;",
            "Review rating must lie within 1..5 inclusive",
        ),
        (
            "UNIQUENESS_ORDER_NUMBER",
            "stg_orders",
            "Uniqueness",
            "CRITICAL",
            "HARD_GATE",
            f"SELECT COUNT(*), COUNT(*) - COUNT(DISTINCT order_number) FROM {stg}.stg_orders;",
            "Business key stg_orders.order_number must be 100% unique",
        ),
        (
            "CONSISTENCY_CHANNEL_ATTRIBUTES",
            "stg_orders",
            "Consistency",
            "CRITICAL",
            "HARD_GATE",
            f"""
            SELECT COUNT(*),
                   COUNT(*) FILTER (
                       WHERE (order_type = 'dine_in' AND (address_id IS NOT NULL OR delivery_fee_bdt > 0.00))
                          OR (order_type = 'delivery' AND (table_id IS NOT NULL OR address_id IS NULL))
                   )
            FROM {stg}.stg_orders;
            """,
            "Channel-attribute exclusivity: dine_in cannot have address/delivery_fee; delivery must have address and no table_id",
        ),
        (
            "TIMELINESS_ORDER_COMPLETED_AFTER_PLACED",
            "stg_orders",
            "Timeliness",
            "CRITICAL",
            "HARD_GATE",
            f"""
            SELECT COUNT(*) FILTER (WHERE completed_at IS NOT NULL),
                   COUNT(*) FILTER (WHERE completed_at IS NOT NULL AND completed_at < placed_at)
            FROM {stg}.stg_orders;
            """,
            "Completed timestamp must never precede order placed_at timestamp",
        ),
        (
            "COMPLETENESS_DELIVERY_DISPATCH",
            "stg_deliveries",
            "Completeness",
            "CRITICAL",
            "HARD_GATE",
            f"""
            WITH dispatched_delivery AS (
                SELECT o.id, (d.id IS NULL) AS missing_dispatch
                FROM {stg}.stg_orders o
                LEFT JOIN {stg}.stg_deliveries d ON d.order_id = o.id
                WHERE o.order_type = 'delivery'
                  AND o.status IN ('out_for_delivery', 'delivered', 'completed')
            ),
            erroneous_dine_in AS (
                SELECT COUNT(*) AS dine_in_in_deliveries
                FROM {stg}.stg_deliveries d
                JOIN {stg}.stg_orders o ON o.id = d.order_id
                WHERE o.order_type = 'dine_in'
            )
            SELECT
                (SELECT COUNT(*) FROM dispatched_delivery),
                (SELECT COUNT(*) FILTER (WHERE missing_dispatch) FROM dispatched_delivery)
                + (SELECT dine_in_in_deliveries FROM erroneous_dine_in);
            """,
            "Every dispatched/completed delivery order must have a delivery row and 0 dine_in orders may appear in stg_deliveries (pre-dispatch cancelled/in_prep/ready delivery orders legitimately have no rider dispatch yet)",
        ),
        (
            "VALIDITY_VAT_WITHIN_ONE_PAISA",
            "stg_orders",
            "Validity",
            "CRITICAL",
            "HARD_GATE",
            f"""
            SELECT COUNT(*),
                   COUNT(*) FILTER (WHERE ABS(tax_bdt - ROUND(net_merchandise_revenue_bdt * 0.05, 2)) > 0.01)
            FROM {stg}.stg_orders;
            """,
            "Stored source tax_bdt must match 5% VAT on net_merchandise_revenue_bdt within 0.01 BDT banker-rounding tolerance (source tax_bdt preserved verbatim)",
        ),
        # ---- DOCUMENTED SOURCE ANOMALIES (FLAGGED VISIBLY, NOT SILENTLY ALTERED) ----
        (
            "ANOMALY_DINE_IN_OUT_FOR_DELIVERY",
            "stg_orders",
            "Consistency",
            "HIGH",
            "DOCUMENTED_ANOMALY",
            f"SELECT COUNT(*), COUNT(*) FILTER (WHERE dq_invalid_channel_status = TRUE) FROM {stg}.stg_orders;",
            "Documented anomaly: 6 dine_in orders carry status=out_for_delivery and conflict with order_status_history",
        ),
        (
            "ANOMALY_DELIVERY_FEE_ZONE_CAP",
            "stg_orders",
            "Consistency",
            "MEDIUM",
            "DOCUMENTED_ANOMALY",
            f"""
            SELECT COUNT(*) FILTER (WHERE order_type = 'delivery'),
                   COUNT(*) FILTER (WHERE dq_delivery_fee_zone_mismatch = TRUE)
            FROM {stg}.stg_orders;
            """,
            "Documented anomaly: orders.delivery_fee caps at 60.00 BDT vs delivery_zones.standard_delivery_fee in Zones 3-5",
        ),
        (
            "ANOMALY_ORDERS_PRECEDING_CUSTOMER_SIGNUP",
            "stg_orders",
            "Timeliness",
            "MEDIUM",
            "DOCUMENTED_ANOMALY",
            f"SELECT COUNT(*), COUNT(*) FILTER (WHERE dq_precedes_customer_created_at = TRUE) FROM {stg}.stg_orders;",
            "Documented anomaly: synthetic orders placed before customers.created_at (cohort/retention invalid)",
        ),
        (
            "ANOMALY_DINE_IN_FREEDEL_COUPON",
            "stg_orders",
            "Consistency",
            "MEDIUM",
            "DOCUMENTED_ANOMALY",
            f"SELECT COUNT(*), COUNT(*) FILTER (WHERE dq_dine_in_freedel_coupon = TRUE) FROM {stg}.stg_orders;",
            "Documented anomaly: FREEDEL fixed 50.00 BDT coupon redeemed on dine_in orders (0.00 BDT delivery fee; 1,449,750.00 BDT coupon discount)",
        ),
        (
            "ANOMALY_VAT_BANKERS_ROUNDING_DRIFT",
            "stg_orders",
            "Accuracy Proxy",
            "INFO",
            "DOCUMENTED_ANOMALY",
            f"""
            SELECT COUNT(*),
                   COUNT(*) FILTER (WHERE tax_bdt <> ROUND(net_merchandise_revenue_bdt * 0.05, 2))
            FROM {stg}.stg_orders;
            """,
            "Documented anomaly: 1,247 orders differ by -0.01 BDT vs PostgreSQL half-away-from-zero ROUND() due to source half-to-even banker rounding; source tax_bdt is preserved verbatim",
        ),
        (
            "ANOMALY_STALE_COUPON_USED_COUNT",
            "stg_coupons",
            "Accuracy Proxy",
            "HIGH",
            "DOCUMENTED_ANOMALY",
            f"SELECT COUNT(*), COUNT(*) FILTER (WHERE dq_stale_used_count = TRUE) FROM {stg}.stg_coupons;",
            "Documented anomaly: raw coupons.used_count (sum=190) does not match actual 386,527 redemptions",
        ),
        (
            "ANOMALY_STALE_CUSTOMER_LOYALTY_BALANCE",
            "stg_customers",
            "Accuracy Proxy",
            "HIGH",
            "DOCUMENTED_ANOMALY",
            f"SELECT COUNT(*), COUNT(*) FILTER (WHERE dq_stale_loyalty_balance = TRUE) FROM {stg}.stg_customers;",
            "Documented anomaly: raw customers.loyalty_balance matches SUM(orders.loyalty_earned) on 0/5,000 customers",
        ),
        (
            "ANOMALY_SYNTHETIC_CONSTANT_DELIVERY_DURATION",
            "stg_deliveries",
            "Accuracy Proxy",
            "HIGH",
            "DOCUMENTED_ANOMALY",
            f"SELECT COUNT(*), COUNT(*) FILTER (WHERE dq_synthetic_constant_duration = TRUE) FROM {stg}.stg_deliveries;",
            "Documented anomaly: all delivered records have constant 45.00-min duration (15/10/20 split, 0 variance)",
        ),
        (
            "ANOMALY_REVIEW_ON_NON_COMPLETED_ORDER",
            "stg_reviews",
            "Consistency",
            "MEDIUM",
            "DOCUMENTED_ANOMALY",
            f"SELECT COUNT(*), COUNT(*) FILTER (WHERE dq_non_completed_order_review = TRUE) FROM {stg}.stg_reviews;",
            "Documented anomaly: 33 product reviews reference non-completed or cancelled orders",
        ),
    ]

    checks: list[DQRuleCheck] = []
    for code, tbl, dim, sev, rtype, sql, details in rule_queries:
        cur.execute(sql)
        total, failed = cur.fetchone()
        total_i = int(total or 0)
        failed_i = int(failed or 0)
        pct = round((failed_i / total_i * 100.0), 4) if total_i > 0 else 0.0
        if rtype == "HARD_GATE":
            status = "PASS" if failed_i == 0 else "FAIL"
        else:
            status = "FLAGGED_ANOMALY" if failed_i > 0 else "PASS"
        checks.append(
            DQRuleCheck(
                rule_code=code,
                target_table=tbl,
                dimension=dim,
                severity=sev,
                rule_type=rtype,
                total_evaluated=total_i,
                failed_count=failed_i,
                failure_pct=pct,
                status=status,
                details=details,
            )
        )
    return checks


def _evaluate_financial_benchmarks(
    cur: psycopg.Cursor,
    stg: str,
) -> list[FinancialBenchmarkCheck]:
    """Verify exact NUMERIC reconciliation of all 20 Phase 2 financial benchmarks in staging."""
    cur.execute(
        f"""
        SELECT
            COUNT(*) AS all_orders_count,
            COUNT(*) FILTER (WHERE status = 'completed') AS completed_orders_count,
            COUNT(*) FILTER (WHERE status NOT IN ('completed', 'cancelled')) AS incomplete_in_flight_orders_count,
            COUNT(*) FILTER (WHERE status = 'cancelled') AS cancelled_orders_count,
            COALESCE(SUM(item_discount_bdt) FILTER (WHERE status = 'completed'), 0.00) AS completed_item_discounts_bdt,
            COALESCE(SUM(item_discount_bdt), 0.00) AS all_item_discounts_bdt,
            COALESCE(SUM(subtotal_bdt) FILTER (WHERE status = 'completed'), 0.00) AS completed_order_subtotal_bdt,
            COALESCE(SUM(coupon_discount_bdt) FILTER (WHERE status = 'completed'), 0.00) AS completed_coupon_discounts_bdt,
            COALESCE(SUM(coupon_discount_bdt), 0.00) AS all_coupon_discounts_bdt,
            COALESCE(SUM(net_merchandise_revenue_bdt) FILTER (WHERE status = 'completed'), 0.00) AS completed_net_merchandise_revenue_bdt,
            COALESCE(SUM(delivery_fee_bdt) FILTER (WHERE status = 'completed'), 0.00) AS completed_delivery_fees_bdt,
            COALESCE(SUM(net_operating_revenue_bdt) FILTER (WHERE status = 'completed'), 0.00) AS completed_net_operating_revenue_bdt,
            COALESCE(SUM(tax_bdt) FILTER (WHERE status = 'completed'), 0.00) AS completed_vat_bdt,
            COALESCE(SUM(total_amount_bdt) FILTER (WHERE status = 'completed'), 0.00) AS completed_gross_billed_bdt,
            COALESCE(SUM(total_amount_bdt), 0.00) AS all_orders_gross_billed_bdt
        FROM {stg}.stg_orders;
        """
    )
    ord_cols = [d.name for d in cur.description]
    actuals: dict[str, Decimal | int] = dict(zip(ord_cols, cur.fetchone()))

    cur.execute(
        f"""
        SELECT COALESCE(SUM(oi.gross_item_value_bdt), 0.00)
        FROM {stg}.stg_order_items oi
        JOIN {stg}.stg_orders o ON o.id = oi.order_id
        WHERE o.status = 'completed';
        """
    )
    actuals["completed_gross_item_value_bdt"] = cur.fetchone()[0]

    cur.execute(
        f"""
        SELECT
            COALESCE(SUM(amount_bdt) FILTER (WHERE status = 'paid'), 0.00) AS paid_payments_bdt,
            COALESCE(SUM(amount_bdt) FILTER (WHERE status = 'pending'), 0.00) AS pending_payments_bdt,
            COALESCE(SUM(amount_bdt) FILTER (WHERE status = 'refunded'), 0.00) AS refunded_payments_bdt
        FROM {stg}.stg_payments;
        """
    )
    pay_cols = [d.name for d in cur.description]
    actuals.update(dict(zip(pay_cols, cur.fetchone())))

    cur.execute(
        f"SELECT COALESCE(SUM(amount_bdt) FILTER (WHERE status = 'processed'), 0.00) FROM {stg}.stg_refunds;"
    )
    actuals["processed_refunds_bdt"] = cur.fetchone()[0]

    results: list[FinancialBenchmarkCheck] = []
    for metric, expected in PHASE_2_FINANCIAL_BENCHMARKS.items():
        actual = actuals[metric]
        if isinstance(expected, int):
            diff = int(actual) - expected
            passed = diff == 0
            results.append(
                FinancialBenchmarkCheck(
                    metric=metric,
                    expected=f"{expected:,}",
                    actual=f"{int(actual):,}",
                    diff=str(diff),
                    passed=passed,
                )
            )
        else:
            act_dec = Decimal(str(actual)).quantize(Decimal("0.01"))
            diff_dec = (act_dec - expected).quantize(Decimal("0.01"))
            passed = diff_dec == Decimal("0.00")
            results.append(
                FinancialBenchmarkCheck(
                    metric=metric,
                    expected=f"{expected:,.2f}",
                    actual=f"{act_dec:,.2f}",
                    diff=f"{diff_dec:,.2f}",
                    passed=passed,
                )
            )
    return results


def validate_staging_layer(
    batch_id: int,
    config: StagingConfig | None = None,
    persist_to_audit: bool = True,
) -> StagingValidationReport:
    """Execute full Phase 3 DQ, financial reconciliation, PII, RBAC, and raw-immutability validation."""
    cfg = config or StagingConfig()
    disk = check_disk_space_guard(
        min_c_gib=cfg.min_c_free_gib,
        min_d_gib=cfg.min_d_free_gib,
        stage="dq_validation",
    )
    raw = cfg.raw_schema
    stg = cfg.staging_schema
    audit = cfg.audit_schema

    report = StagingValidationReport(
        batch_id=batch_id,
        c_free_gib=disk.c_free_gib,
        d_free_gib=disk.d_free_gib,
    )

    with get_connection(cfg.warehouse, role="etl") as conn:
        with conn.cursor() as cur:
            # 1. Row-count reconciliation for all 17 staged tables
            for src_tbl, stg_tbl in STAGING_TABLE_ORDER:
                cur.execute(f'SELECT COUNT(*) FROM {raw}."{src_tbl}";')
                raw_cnt = int(cur.fetchone()[0])
                cur.execute(f'SELECT COUNT(*) FROM {stg}."{stg_tbl}";')
                stg_cnt = int(cur.fetchone()[0])
                cur.execute(
                    f"""
                    SELECT COUNT(*) FROM {stg}.stg_rejected_records
                    WHERE target_table = %s AND rejection_type = 'HARD_REJECT';
                    """,
                    (stg_tbl,),
                )
                hard_rej = int(cur.fetchone()[0])
                cur.execute(f'SELECT COUNT(*) FROM {stg}."{stg_tbl}" WHERE dq_has_any_flag = TRUE;')
                soft_flg = int(cur.fetchone()[0])
                report.row_reconciliation.append(
                    {
                        "source_table": f"{raw}.{src_tbl}",
                        "target_table": f"{stg}.{stg_tbl}",
                        "raw_rows": raw_cnt,
                        "staged_rows": stg_cnt,
                        "hard_rejected": hard_rej,
                        "soft_flagged": soft_flg,
                        "reconciled": raw_cnt == (stg_cnt + hard_rej),
                    }
                )

            # 2. Rejection / Quarantine summary
            cur.execute(
                f"""
                SELECT target_table, rejection_type, rule_code, severity, COUNT(*) AS row_count
                FROM {stg}.stg_rejected_records
                GROUP BY target_table, rejection_type, rule_code, severity
                ORDER BY rejection_type, target_table, rule_code;
                """
            )
            report.rejection_summary = [
                {
                    "target_table": r[0],
                    "rejection_type": r[1],
                    "rule_code": r[2],
                    "severity": r[3],
                    "row_count": int(r[4]),
                }
                for r in cur.fetchall()
            ]

            # 3. 26 structured DQ checks
            report.dq_checks = _evaluate_dq_rules(cur, stg=stg)

            if persist_to_audit:
                cur.execute(f"DELETE FROM {audit}.staging_dq_results WHERE batch_id = %s;", (batch_id,))
                for chk in report.dq_checks:
                    cur.execute(
                        f"""
                        INSERT INTO {audit}.staging_dq_results (
                            batch_id, rule_code, target_table, dimension, severity,
                            rule_type, total_evaluated, failed_count, failure_pct, status, details
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
                        """,
                        (
                            batch_id,
                            chk.rule_code,
                            chk.target_table,
                            chk.dimension,
                            chk.severity,
                            chk.rule_type,
                            chk.total_evaluated,
                            chk.failed_count,
                            chk.failure_pct,
                            chk.status,
                            chk.details,
                        ),
                    )
                conn.commit()

            # 4. 20 exact NUMERIC financial benchmarks
            report.financial_checks = _evaluate_financial_benchmarks(cur, stg=stg)

            # 5. PII strip check across staging schema
            cur.execute(
                """
                SELECT table_name, column_name
                FROM information_schema.columns
                WHERE table_schema = %s
                ORDER BY table_name, column_name;
                """,
                (stg,),
            )
            for tbl, col in cur.fetchall():
                if col in _FORBIDDEN_STAGING_PII_COLUMNS:
                    report.staging_pii_columns_found.append(f"{tbl}.{col}")

            # 6. Raw schema immutability check (44 tables, 14,486,962 rows)
            cur.execute(
                """
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = 'raw' AND table_type = 'BASE TABLE'
                ORDER BY table_name;
                """
            )
            raw_tables = [r[0] for r in cur.fetchall()]
            report.raw_table_count = len(raw_tables)
            raw_total = 0
            for t in raw_tables:
                cur.execute(f'SELECT COUNT(*) FROM raw."{t}";')
                raw_total += int(cur.fetchone()[0])
            report.raw_total_rows = raw_total
            report.raw_immutable_ok = (report.raw_table_count == 44 and report.raw_total_rows == 14_486_962)

    # 7. Verify foodpulse_bi_ro cannot read staging schema
    try:
        with get_connection(cfg.warehouse, role="bi") as bi_conn:
            with bi_conn.cursor() as bcur:
                bcur.execute(f"SELECT COUNT(*) FROM {stg}.stg_orders;")
        report.bi_role_blocked_from_staging = False
    except psycopg.errors.InsufficientPrivilege:
        report.bi_role_blocked_from_staging = True

    return report
