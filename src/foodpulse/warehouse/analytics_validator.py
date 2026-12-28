"""Independent Phase 4 Analytics Star Schema, Financial, Fan-Out & RBAC Validator."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

import psycopg

from foodpulse.staging.config import PHASE_2_FINANCIAL_BENCHMARKS, check_disk_space_guard
from foodpulse.warehouse.analytics_builder import (
    ANALYTICS_DIMENSIONS,
    ANALYTICS_FACTS,
    ANALYTICS_VIEWS,
)
from foodpulse.warehouse.config import WarehouseConfig
from foodpulse.warehouse.db import get_connection

_FORBIDDEN_PII_COLUMNS = {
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
    "loyalty_balance",
    "loyalty_balance_raw",
    "used_count",
    "used_count_raw",
}


@dataclass(slots=True)
class AnalyticsCheckResult:
    check_code: str
    category: str
    target_object: str
    expected_value: str
    actual_value: str
    passed: bool
    details: str


@dataclass(slots=True)
class AnalyticsValidationReport:
    batch_id: int
    checks: list[AnalyticsCheckResult] = field(default_factory=list)
    financial_reconciliation: list[dict] = field(default_factory=list)
    row_reconciliation: list[dict] = field(default_factory=list)
    bi_accessible_objects: int = 0
    bi_total_analytics_objects: int = 0
    bi_blocked_non_analytics: int = 0
    raw_immutable_ok: bool = False
    staging_immutable_ok: bool = False
    c_free_gib: float = 0.0
    d_free_gib: float = 0.0

    @property
    def all_passed(self) -> bool:
        return (
            all(c.passed for c in self.checks)
            and all(f["passed"] for f in self.financial_reconciliation)
            and all(r["reconciled"] for r in self.row_reconciliation)
            and self.bi_accessible_objects == self.bi_total_analytics_objects
            and self.bi_blocked_non_analytics == 4
            and self.raw_immutable_ok
            and self.staging_immutable_ok
        )


def validate_analytics_layer(
    batch_id: int,
    config: WarehouseConfig | None = None,
    persist_to_audit: bool = True,
    min_c_free_gib: float = 8.0,
) -> AnalyticsValidationReport:
    """Execute exhaustive Phase 4 validation across grain, FKs, financials, fan-out, RBAC & immutability."""
    cfg = config or WarehouseConfig.from_env()
    disk = check_disk_space_guard(min_c_gib=min_c_free_gib, min_d_gib=10.0, stage="phase4_validation")

    report = AnalyticsValidationReport(
        batch_id=batch_id,
        bi_total_analytics_objects=len(ANALYTICS_DIMENSIONS) + len(ANALYTICS_FACTS) + len(ANALYTICS_VIEWS),
        c_free_gib=disk.c_free_gib,
        d_free_gib=disk.d_free_gib,
    )

    def add_check(code: str, cat: str, obj: str, exp: str, act: str, ok: bool, details: str) -> None:
        report.checks.append(
            AnalyticsCheckResult(
                check_code=code,
                category=cat,
                target_object=obj,
                expected_value=exp,
                actual_value=act,
                passed=ok,
                details=details,
            )
        )

    with get_connection(cfg, role="etl") as conn:
        with conn.cursor() as cur:
            # 1. Fact-table grain uniqueness & source-to-target reconciliation
            fact_meta = [
                ("fact_order", "order_id", "staging.stg_orders"),
                ("fact_order_item", "order_item_id", "staging.stg_order_items"),
                ("fact_payment", "payment_id", "staging.stg_payments"),
                ("fact_review", "review_id", "staging.stg_reviews"),
            ]
            for f_tbl, pk_col, src_tbl in fact_meta:
                cur.execute(f"SELECT COUNT(*) FROM {src_tbl};")
                src_cnt = int(cur.fetchone()[0])
                cur.execute(f"SELECT COUNT(*), COUNT(DISTINCT {pk_col}) FROM analytics.{f_tbl};")
                f_cnt, f_dist = cur.fetchone()
                f_cnt, f_dist = int(f_cnt), int(f_dist)
                report.row_reconciliation.append(
                    {
                        "object_type": "FACT",
                        "source": src_tbl,
                        "target": f"analytics.{f_tbl}",
                        "expected_rows": src_cnt,
                        "actual_rows": f_cnt,
                        "reconciled": (src_cnt == f_cnt == f_dist),
                    }
                )
                add_check(
                    f"GRAIN_UNIQUENESS_{f_tbl.upper()}",
                    "Grain",
                    f"analytics.{f_tbl}",
                    f"{src_cnt:,}",
                    f"rows={f_cnt:,}, distinct_pk={f_dist:,}",
                    src_cnt == f_cnt == f_dist,
                    f"Exact 1:1 grain with {src_tbl} and 100% unique PK {pk_col}",
                )

            # 2. Dimension key uniqueness (PK + natural/business key) & row reconciliation
            dim_meta = [
                ("dim_date", "date_key", "full_date", "SELECT 427"),
                ("dim_restaurant", "restaurant_sk", "restaurant_code", "SELECT 1"),
                ("dim_branch", "branch_sk", "branch_name", "SELECT COUNT(*) + 1 FROM staging.stg_branches"),
                ("dim_customer", "customer_sk", "customer_code", "SELECT COUNT(*) + 1 FROM staging.stg_customers"),
                ("dim_category", "category_sk", "category_bk", "SELECT COUNT(*) FROM staging.stg_categories"),
                ("dim_product", "product_sk", "product_bk", "SELECT COUNT(*) FROM staging.stg_products"),
                ("dim_payment_method", "payment_method_sk", "method_code", "SELECT COUNT(DISTINCT method) FROM staging.stg_payments"),
                ("dim_coupon", "coupon_sk", "coupon_code", "SELECT COUNT(*) + 1 FROM staging.stg_coupons"),
                ("dim_delivery_zone", "zone_sk", "zone_name", "SELECT COUNT(*) + 1 FROM staging.stg_delivery_zones"),
            ]
            for d_tbl, pk_col, nk_col, exp_sql in dim_meta:
                cur.execute(exp_sql)
                exp_cnt = int(cur.fetchone()[0])
                cur.execute(
                    f"""
                    SELECT COUNT(*), COUNT(DISTINCT {pk_col}),
                           COUNT({nk_col}) - COUNT(DISTINCT {nk_col})
                    FROM analytics.{d_tbl};
                    """
                )
                d_cnt, d_dist, nk_dups = (int(x) for x in cur.fetchone())
                report.row_reconciliation.append(
                    {
                        "object_type": "DIMENSION",
                        "source": exp_sql,
                        "target": f"analytics.{d_tbl}",
                        "expected_rows": exp_cnt,
                        "actual_rows": d_cnt,
                        "reconciled": (exp_cnt == d_cnt == d_dist and nk_dups == 0),
                    }
                )
                add_check(
                    f"DIM_KEY_UNIQUENESS_{d_tbl.upper()}",
                    "Dimension Keys",
                    f"analytics.{d_tbl}",
                    f"rows={exp_cnt}, nk_dups=0",
                    f"rows={d_cnt}, distinct_pk={d_dist}, nk_dups={nk_dups}",
                    exp_cnt == d_cnt == d_dist and nk_dups == 0,
                    f"Surrogate PK {pk_col} and natural key {nk_col} 100% unique",
                )

            # 3. Foreign-key constraint validation (all 26 FKs valid AND 0 fact-to-fact FKs)
            cur.execute(
                """
                SELECT
                    COUNT(*) AS total_fks,
                    COUNT(*) FILTER (WHERE c.convalidated) AS validated_fks,
                    COUNT(*) FILTER (
                        WHERE cl.relname LIKE 'fact_%' AND fcl.relname LIKE 'fact_%'
                    ) AS fact_to_fact_fks
                FROM pg_constraint c
                JOIN pg_class cl ON cl.oid = c.conrelid
                JOIN pg_namespace n ON n.oid = cl.relnamespace
                JOIN pg_class fcl ON fcl.oid = c.confrelid
                WHERE n.nspname = 'analytics' AND c.contype = 'f';
                """
            )
            tot_fks, val_fks, f2f_fks = (int(x) for x in cur.fetchone())
            add_check(
                "FK_CONSTRAINTS_VALIDATED",
                "Referential Integrity",
                "analytics.*",
                "27 validated FKs, 0 fact-to-fact FKs",
                f"{val_fks}/{tot_fks} validated, {f2f_fks} fact-to-fact",
                tot_fks == 27 and val_fks == 27 and f2f_fks == 0,
                "All Star Schema FKs enforced and validated; zero fact-to-fact links",
            )

            # 4. Schema governance: zero FLOAT columns & zero forbidden PII/stale columns
            cur.execute(
                """
                SELECT table_name, column_name, data_type
                FROM information_schema.columns
                WHERE table_schema = 'analytics'
                ORDER BY table_name, ordinal_position;
                """
            )
            all_cols = cur.fetchall()
            float_cols = [f"{t}.{c}" for t, c, dt in all_cols if dt in ("real", "double precision")]
            pii_or_stale = [f"{t}.{c}" for t, c, _ in all_cols if c in _FORBIDDEN_PII_COLUMNS]
            add_check(
                "EXACT_NUMERIC_NO_FLOAT",
                "Data Types",
                "analytics.*",
                "0 floating-point columns",
                f"{len(float_cols)} ({float_cols[:5]})",
                len(float_cols) == 0,
                "All monetary and rate columns use exact PostgreSQL NUMERIC",
            )
            add_check(
                "ZERO_PII_AND_STALE_COLUMNS",
                "Privacy & Governance",
                "analytics.*",
                "0 forbidden PII/stale columns",
                f"{len(pii_or_stale)} ({pii_or_stale[:5]})",
                len(pii_or_stale) == 0,
                "No PII, stale loyalty_balance, or stale used_count exposed in analytics",
            )

            # 5. Exact Financial Reconciliation: analytics vs staging & Phase 2 benchmarks (0.00 BDT)
            cur.execute(
                """
                SELECT
                    COUNT(*)                                                                AS all_orders_count,
                    COUNT(*) FILTER (WHERE is_completed)                                    AS completed_orders_count,
                    COUNT(*) FILTER (WHERE is_in_flight)                                    AS incomplete_in_flight_orders_count,
                    COUNT(*) FILTER (WHERE is_cancelled)                                    AS cancelled_orders_count,
                    SUM(gross_item_value_bdt)        FILTER (WHERE is_completed)            AS completed_gross_item_value_bdt,
                    SUM(item_discount_bdt)           FILTER (WHERE is_completed)            AS completed_item_discounts_bdt,
                    SUM(item_discount_bdt)                                                  AS all_item_discounts_bdt,
                    SUM(subtotal_bdt)                FILTER (WHERE is_completed)            AS completed_order_subtotal_bdt,
                    SUM(coupon_discount_bdt)         FILTER (WHERE is_completed)            AS completed_coupon_discounts_bdt,
                    SUM(coupon_discount_bdt)                                                AS all_coupon_discounts_bdt,
                    SUM(net_merchandise_revenue_bdt) FILTER (WHERE is_completed)            AS completed_net_merchandise_revenue_bdt,
                    SUM(delivery_fee_bdt)            FILTER (WHERE is_completed)            AS completed_delivery_fees_bdt,
                    SUM(net_operating_revenue_bdt)   FILTER (WHERE is_completed)            AS completed_net_operating_revenue_bdt,
                    SUM(stored_vat_bdt)              FILTER (WHERE is_completed)            AS completed_vat_bdt,
                    SUM(gross_customer_billed_bdt)   FILTER (WHERE is_completed)            AS completed_gross_billed_bdt,
                    SUM(gross_customer_billed_bdt)                                          AS all_orders_gross_billed_bdt
                FROM analytics.fact_order;
                """
            )
            actuals: dict[str, Decimal | int] = dict(zip([d.name for d in cur.description], cur.fetchone()))

            cur.execute(
                """
                SELECT
                    SUM(payment_amount_bdt) FILTER (WHERE is_paid)      AS paid_payments_bdt,
                    SUM(payment_amount_bdt) FILTER (WHERE is_pending)   AS pending_payments_bdt,
                    SUM(payment_amount_bdt) FILTER (WHERE is_refunded)  AS refunded_payments_bdt,
                    SUM(processed_refund_amount_bdt)                    AS processed_refunds_bdt
                FROM analytics.fact_payment;
                """
            )
            actuals.update(dict(zip([d.name for d in cur.description], cur.fetchone())))

            for metric, expected in PHASE_2_FINANCIAL_BENCHMARKS.items():
                actual = actuals[metric]
                if isinstance(expected, int):
                    diff = int(actual) - expected
                    ok = diff == 0
                    report.financial_reconciliation.append(
                        {
                            "metric": metric,
                            "expected": f"{expected:,}",
                            "actual": f"{int(actual):,}",
                            "diff": str(diff),
                            "passed": ok,
                        }
                    )
                else:
                    act_d = Decimal(str(actual)).quantize(Decimal("0.01"))
                    diff_d = (act_d - expected).quantize(Decimal("0.01"))
                    ok = diff_d == Decimal("0.00")
                    report.financial_reconciliation.append(
                        {
                            "metric": metric,
                            "expected": f"{expected:,.2f}",
                            "actual": f"{act_d:,.2f}",
                            "diff": f"{diff_d:,.2f}",
                            "passed": ok,
                        }
                    )

            # 6. Cross-fact & BI-view Fan-Out Checks (Zero Revenue Multiplication)
            cur.execute(
                """
                SELECT
                    SUM(gross_item_value_bdt) FILTER (WHERE is_completed_order),
                    SUM(item_discount_bdt)    FILTER (WHERE is_completed_order),
                    SUM(line_subtotal_bdt)    FILTER (WHERE is_completed_order)
                FROM analytics.fact_order_item;
                """
            )
            foi_giv, foi_disc, foi_sub = cur.fetchone()
            foi_match = (
                foi_giv == Decimal("1141327650.00")
                and foi_disc == Decimal("52373730.00")
                and foi_sub == Decimal("1088953920.00")
            )
            add_check(
                "CROSS_FACT_ORDER_VS_ORDER_ITEM",
                "Financial Reconciliation",
                "analytics.fact_order_item",
                "GIV=1,141,327,650.00 | Sub=1,088,953,920.00",
                f"GIV={foi_giv:,.2f} | Sub={foi_sub:,.2f}",
                foi_match,
                "fact_order_item sums match fact_order completed gross item value, discounts, and subtotal to 0.00 BDT",
            )

            # Multi-fact view fan-out reconciliation (Executive, Daily, Monthly, Branch, Product, Payment, Coupon)
            view_fanout_checks = [
                (
                    "VIEW_EXECUTIVE_KPI_RECON",
                    "analytics.vw_executive_kpi_summary",
                    """
                    SELECT COUNT(*),
                           SUM(completed_net_merchandise_revenue_bdt),
                           SUM(completed_gross_customer_billed_bdt),
                           SUM(processed_refunds_bdt)
                    FROM analytics.vw_executive_kpi_summary;
                    """,
                    (1, Decimal("1062487854.00"), Decimal("1147560246.47"), Decimal("12653.00")),
                ),
                (
                    "VIEW_DAILY_REVENUE_RECON",
                    "analytics.vw_daily_revenue",
                    """
                    SELECT COUNT(*),
                           SUM(net_merchandise_revenue_bdt),
                           SUM(stored_vat_bdt),
                           SUM(gross_customer_billed_bdt)
                    FROM analytics.vw_daily_revenue;
                    """,
                    (162, Decimal("1062487854.00"), Decimal("53124392.47"), Decimal("1147560246.47")),
                ),
                (
                    "VIEW_MONTHLY_REVENUE_RECON",
                    "analytics.vw_monthly_revenue",
                    """
                    SELECT COUNT(*),
                           COUNT(*) FILTER (WHERE is_complete_order_month),
                           SUM(net_merchandise_revenue_bdt),
                           COUNT(*) FILTER (WHERE mom_net_merchandise_growth_pct IS NOT NULL)
                    FROM analytics.vw_monthly_revenue;
                    """,
                    (6, 4, Decimal("1062487854.00"), 3),  # Mar, Apr, May only (Jan & Jun partial -> NULL)
                ),
                (
                    "VIEW_BRANCH_FANOUT_GUARD",
                    "analytics.vw_branch_performance",
                    """
                    SELECT COUNT(*),
                           SUM(completed_orders),
                           SUM(completed_net_merchandise_revenue_bdt),
                           SUM(completed_gross_customer_billed_bdt)
                    FROM analytics.vw_branch_performance;
                    """,
                    (3, 999950, Decimal("1062487854.00"), Decimal("1147560246.47")),
                ),
                (
                    "VIEW_PRODUCT_CAT_FANOUT_GUARD",
                    "analytics.vw_product_category_performance",
                    """
                    SELECT COUNT(*),
                           SUM(completed_gross_item_value_bdt),
                           SUM(completed_item_discounts_bdt),
                           SUM(completed_line_subtotal_bdt)
                    FROM analytics.vw_product_category_performance;
                    """,
                    (20, Decimal("1141327650.00"), Decimal("52373730.00"), Decimal("1088953920.00")),
                ),
                (
                    "VIEW_PAYMENT_METHOD_RECON",
                    "analytics.vw_payment_method_analysis",
                    """
                    SELECT SUM(payment_count),
                           SUM(payment_amount_bdt) FILTER (WHERE payment_status = 'paid'),
                           SUM(payment_amount_bdt) FILTER (WHERE payment_status = 'pending'),
                           SUM(processed_refund_amount_bdt)
                    FROM analytics.vw_payment_method_analysis;
                    """,
                    (1000000, Decimal("1147560246.47"), Decimal("45124.13"), Decimal("12653.00")),
                ),
                (
                    "VIEW_COUPON_DISCOUNT_RECON",
                    "analytics.vw_coupon_discount_analysis",
                    """
                    SELECT SUM(completed_redemptions),
                           SUM(completed_coupon_discounts_bdt),
                           SUM(all_coupon_discounts_bdt),
                           SUM(flagged_dine_in_freedel_orders)
                    FROM analytics.vw_coupon_discount_analysis;
                    """,
                    (386508, Decimal("26466066.00"), Decimal("26467393.50"), 28995),
                ),
                (
                    "VIEW_REVIEW_ANALYSIS_RECON",
                    "analytics.vw_review_analysis",
                    """
                    SELECT SUM(review_count),
                           SUM(review_count) FILTER (WHERE is_completed_order_review),
                           SUM(review_count) FILTER (WHERE NOT is_completed_order_review),
                           SUM(rating_1_star_count + rating_2_star_count)
                    FROM analytics.vw_review_analysis;
                    """,
                    (748743, 748710, 33, 0),
                ),
            ]
            for code, obj, sql, exp_tuple in view_fanout_checks:
                cur.execute(sql)
                act_tuple = cur.fetchone()
                add_check(
                    code,
                    "Fan-Out & View Reconciliation",
                    obj,
                    str(exp_tuple),
                    str(act_tuple),
                    act_tuple == exp_tuple,
                    f"BI view {obj} matches exact fact totals with zero join fan-out",
                )

            # 7. Stored VAT preservation check (1,247 banker-rounded rows preserved verbatim)
            cur.execute(
                """
                SELECT
                    COUNT(*) FILTER (WHERE stored_vat_bdt <> ROUND(net_merchandise_revenue_bdt * 0.05, 2)),
                    COUNT(*) FILTER (WHERE ABS(stored_vat_bdt - ROUND(net_merchandise_revenue_bdt * 0.05, 2)) > 0.01)
                FROM analytics.fact_order;
                """
            )
            vat_drifted, vat_over = (int(x) for x in cur.fetchone())
            add_check(
                "STORED_VAT_PRESERVATION",
                "Financial Reconciliation",
                "analytics.fact_order",
                "drifted=1247, over_1_paisa=0",
                f"drifted={vat_drifted}, over_1_paisa={vat_over}",
                vat_drifted == 1247 and vat_over == 0,
                "Stored stg_orders.tax_bdt preserved verbatim (never recomputed with PG ROUND())",
            )

            # 8. Dimension star-join fan-out test on fact_order
            cur.execute(
                """
                SELECT COUNT(*), SUM(fo.net_merchandise_revenue_bdt) FILTER (WHERE fo.is_completed)
                FROM analytics.fact_order fo
                JOIN analytics.dim_date d1         ON d1.date_key = fo.placed_date_key
                JOIN analytics.dim_date d2         ON d2.date_key = fo.completed_date_key
                JOIN analytics.dim_restaurant r    ON r.restaurant_sk = fo.restaurant_sk
                JOIN analytics.dim_branch b        ON b.branch_sk = fo.branch_sk
                JOIN analytics.dim_customer c      ON c.customer_sk = fo.customer_sk
                JOIN analytics.dim_delivery_zone z ON z.zone_sk = fo.zone_sk
                JOIN analytics.dim_coupon cp       ON cp.coupon_sk = fo.coupon_sk;
                """
            )
            j_cnt, j_rev = cur.fetchone()
            add_check(
                "STAR_JOIN_ZERO_FANOUT_FACT_ORDER",
                "Fan-Out & View Reconciliation",
                "analytics.fact_order",
                "rows=1000000, net_merch=1062487854.00",
                f"rows={j_cnt}, net_merch={j_rev}",
                int(j_cnt) == 1_000_000 and j_rev == Decimal("1062487854.00"),
                "Joining fact_order across all 7 conformed dimension FKs preserves exact 1,000,000 rows and exact revenue",
            )

            # 9. Raw & Staging Immutability Checks
            cur.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_schema='raw' AND table_type='BASE TABLE';"
            )
            raw_tbls = [r[0] for r in cur.fetchall()]
            raw_rows = 0
            for t in raw_tbls:
                cur.execute(f'SELECT COUNT(*) FROM raw."{t}";')
                raw_rows += int(cur.fetchone()[0])
            report.raw_immutable_ok = (len(raw_tbls) == 44 and raw_rows == 14_486_962)
            add_check(
                "RAW_SCHEMA_IMMUTABLE",
                "Immutability",
                "raw.*",
                "44 tables, 14,486,962 rows",
                f"{len(raw_tbls)} tables, {raw_rows:,} rows",
                report.raw_immutable_ok,
                "Phase 2 raw layer remained completely untouched",
            )

            cur.execute(
                """
                SELECT table_name FROM information_schema.tables
                WHERE table_schema='staging' AND table_type='BASE TABLE' AND table_name <> 'stg_rejected_records';
                """
            )
            stg_tbls = [r[0] for r in cur.fetchall()]
            stg_rows = 0
            for t in stg_tbls:
                cur.execute(f'SELECT COUNT(*) FROM staging."{t}";')
                stg_rows += int(cur.fetchone()[0])
            report.staging_immutable_ok = (len(stg_tbls) == 17 and stg_rows == 6_195_886)
            add_check(
                "STAGING_SCHEMA_IMMUTABLE",
                "Immutability",
                "staging.*",
                "17 tables, 6,195,886 rows",
                f"{len(stg_tbls)} tables, {stg_rows:,} rows",
                report.staging_immutable_ok,
                "Phase 3 staging layer remained completely untouched",
            )

    # 10. Live RBAC verification as foodpulse_bi_ro
    all_analytics_objs = list(ANALYTICS_DIMENSIONS) + list(ANALYTICS_FACTS) + list(ANALYTICS_VIEWS)
    bi_ok = 0
    bi_failed_objs: list[str] = []
    bi_blocked = 0
    with get_connection(cfg, role="bi") as bconn:
        for obj in all_analytics_objs:
            try:
                with bconn.cursor() as bcur:
                    bcur.execute(f'SELECT 1 FROM analytics."{obj}" LIMIT 1;')
                    bcur.fetchone()
                bi_ok += 1
            except psycopg.Error:
                bconn.rollback()
                bi_failed_objs.append(obj)

        for restricted in ("raw.customers", "staging.stg_orders", "staging.stg_rejected_records", "audit.analytics_batches"):
            try:
                with bconn.cursor() as bcur:
                    bcur.execute(f"SELECT 1 FROM {restricted} LIMIT 1;")
            except psycopg.errors.InsufficientPrivilege:
                bconn.rollback()
                bi_blocked += 1

    report.bi_accessible_objects = bi_ok
    report.bi_blocked_non_analytics = bi_blocked
    add_check(
        "RBAC_BI_ROLE_ANALYTICS_ACCESS",
        "RBAC",
        "analytics.*",
        f"{len(all_analytics_objs)}/{len(all_analytics_objs)} readable, 4/4 non-analytics blocked",
        f"{bi_ok}/{len(all_analytics_objs)} readable (failed={bi_failed_objs}), {bi_blocked}/4 blocked",
        bi_ok == len(all_analytics_objs) and bi_blocked == 4,
        "foodpulse_bi_ro can read every analytics dimension, fact, and view, and is denied raw/staging/audit",
    )

    if persist_to_audit:
        with get_connection(cfg, role="etl") as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM audit.analytics_validation_results WHERE batch_id = %s;", (batch_id,))
                for chk in report.checks:
                    cur.execute(
                        """
                        INSERT INTO audit.analytics_validation_results (
                            batch_id, check_code, category, target_object,
                            expected_value, actual_value, status, details
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s);
                        """,
                        (
                            batch_id,
                            chk.check_code,
                            chk.category,
                            chk.target_object,
                            chk.expected_value,
                            chk.actual_value,
                            "PASS" if chk.passed else "FAIL",
                            chk.details,
                        ),
                    )
            conn.commit()

    return report
