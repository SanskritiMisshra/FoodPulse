"""Automated tests for FoodPulse Phase 4: Analytics Star Schema & BI Reporting Views.

Validates:
  1. Fact-table grain uniqueness & source-to-target row reconciliation.
  2. Dimension key uniqueness (surrogate & natural keys + sentinel rows).
  3. Foreign-key integrity (27/27 validated FKs, 0 fact-to-fact FKs, 0 orphans).
  4. Exact NUMERIC financial types & zero PII/stale columns in analytics.
  5. Financial reconciliation against staging (20/20 benchmarks, 0.00 BDT variance).
  6. Stored VAT preservation (1,247 banker-rounded rows verbatim, never PG ROUND()).
  7. Join fan-out prevention across star joins & all 9 BI-ready reporting views.
  8. Correct handling of non-completed orders, cancellations, refunds, pending payments,
     FREEDEL channel breakdown, and partial-month MoM guards.
  9. BI-role (foodpulse_bi_ro) read-only access on 22/22 analytics objects & denial on raw/staging/audit.
 10. Idempotent reruns verified across consecutive COMPLETED batches in audit.analytics_batches.
 11. Raw (44 tables / 14,486,962 rows) and staging (17 tables / 6,195,886 rows) immutability.
"""

from __future__ import annotations

from decimal import Decimal
import uuid

import psycopg

from foodpulse.warehouse.analytics_builder import (
    ANALYTICS_DIMENSIONS,
    ANALYTICS_FACTS,
    ANALYTICS_VIEWS,
)
from foodpulse.warehouse.analytics_validator import validate_analytics_layer
from foodpulse.warehouse.config import WarehouseConfig
from foodpulse.warehouse.db import get_connection


def test_phase4_full_validation_grain_fks_financials_fanout_and_immutability() -> None:
    cfg = WarehouseConfig.from_env()
    with get_connection(cfg, role="etl") as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT batch_id
                FROM audit.analytics_batches
                WHERE status = 'COMPLETED'
                ORDER BY batch_id DESC
                LIMIT 1;
                """
            )
            row = cur.fetchone()
    assert row is not None, "No completed Phase 4 analytics batch found"

    report = validate_analytics_layer(batch_id=int(row[0]), config=cfg, persist_to_audit=False, min_c_free_gib=0.01)
    failed_checks = [f"{c.check_code}: {c.actual_value} != {c.expected_value}" for c in report.checks if not c.passed]
    assert failed_checks == [], f"Analytics validation checks failed: {failed_checks}"
    failed_fin = [f for f in report.financial_reconciliation if not f["passed"]]
    assert failed_fin == [], f"Financial benchmarks failed: {failed_fin}"
    assert report.all_passed is True
    assert report.bi_accessible_objects == len(ANALYTICS_DIMENSIONS) + len(ANALYTICS_FACTS) + len(ANALYTICS_VIEWS)
    assert report.bi_blocked_non_analytics == 4
    assert report.raw_immutable_ok is True
    assert report.staging_immutable_ok is True


def test_phase4_non_completed_orders_refunds_partial_months_and_freedel() -> None:
    cfg = WarehouseConfig.from_env()
    with get_connection(cfg, role="bi") as conn:
        with conn.cursor() as cur:
            # 1. Executive summary via BI read-only role
            cur.execute(
                """
                SELECT
                    total_orders_all, completed_orders, in_flight_orders, cancelled_orders,
                    completed_gross_item_value_bdt, completed_item_discounts_bdt,
                    completed_subtotal_bdt, completed_coupon_discounts_bdt,
                    completed_net_merchandise_revenue_bdt, completed_delivery_fees_bdt,
                    completed_net_operating_revenue_bdt, completed_stored_vat_bdt,
                    completed_gross_customer_billed_bdt, all_orders_gross_billed_bdt,
                    paid_payments_bdt, pending_payments_bdt, refunded_payments_bdt, processed_refunds_bdt
                FROM analytics.vw_executive_kpi_summary;
                """
            )
            exec_row = cur.fetchone()
            assert exec_row == (
                1_000_000,
                999_950,
                40,
                10,
                Decimal("1141327650.00"),
                Decimal("52373730.00"),
                Decimal("1088953920.00"),
                Decimal("26466066.00"),
                Decimal("1062487854.00"),
                Decimal("31948000.00"),
                Decimal("1094435854.00"),
                Decimal("53124392.47"),
                Decimal("1147560246.47"),
                Decimal("1147618023.60"),
                Decimal("1147560246.47"),
                Decimal("45124.13"),
                Decimal("12653.00"),
                Decimal("12653.00"),
            )

            # 2. Monthly revenue partial boundary guards (Jan & Jun 2026 must have NULL MoM growth)
            cur.execute(
                """
                SELECT year_month, is_complete_order_month, mom_net_merchandise_growth_pct
                FROM analytics.vw_monthly_revenue
                ORDER BY year_month;
                """
            )
            months = {ym: (comp, mom) for ym, comp, mom in cur.fetchall()}
            assert months["2026-01"][0] is False and months["2026-01"][1] is None
            assert months["2026-02"][0] is True and months["2026-02"][1] is None  # prior month Jan is partial
            assert months["2026-03"][0] is True and months["2026-03"][1] is not None
            assert months["2026-04"][0] is True and months["2026-04"][1] is not None
            assert months["2026-05"][0] is True and months["2026-05"][1] is not None
            assert months["2026-06"][0] is False and months["2026-06"][1] is None

            # 3. FREEDEL dine_in vs delivery coupon discount distinction
            cur.execute(
                """
                SELECT order_type, total_redemptions_all, completed_redemptions,
                       all_coupon_discounts_bdt, completed_coupon_discounts_bdt, completed_delivery_fees_bdt
                FROM analytics.vw_coupon_discount_analysis
                WHERE coupon_code = 'FREEDEL'
                ORDER BY order_type;
                """
            )
            freedel_rows = cur.fetchall()
            assert freedel_rows == [
                ("delivery", 35465, 35463, Decimal("1773250.00"), Decimal("1773150.00"), Decimal("2059650.00")),
                ("dine_in", 28995, 28994, Decimal("1449750.00"), Decimal("1449700.00"), Decimal("0.00")),
            ]

            # 4. Single-brand honesty on dim_restaurant & sentinel rows on nullable dims
            cur.execute("SELECT restaurant_name, is_single_brand_source, active_branch_count FROM analytics.dim_restaurant;")
            assert cur.fetchall() == [("Juice Corner BD", True, 3)]

            for tbl, col in (
                ("dim_date", "date_key"),
                ("dim_branch", "branch_sk"),
                ("dim_customer", "customer_sk"),
                ("dim_coupon", "coupon_sk"),
                ("dim_delivery_zone", "zone_sk"),
            ):
                cur.execute(f"SELECT is_unknown_sentinel FROM analytics.{tbl} WHERE {col} = -1;")
                assert cur.fetchone() == (True,)


def test_phase4_idempotent_rerun_and_bi_write_denial() -> None:
    cfg = WarehouseConfig.from_env()
    with get_connection(cfg, role="etl") as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT batch_id, dimensions_loaded, facts_loaded, views_created,
                       total_dimension_rows, total_fact_rows
                FROM audit.analytics_batches
                WHERE status = 'COMPLETED'
                ORDER BY batch_id DESC
                LIMIT 2;
                """
            )
            batches = cur.fetchall()

    assert len(batches) >= 2, "Expected at least 2 completed batches proving idempotent rerun"
    assert batches[0][4] == 5_477  # 427 + 1 + 4 (incl. W-02 -1 branch sentinel) + 5001 + 5 + 20 + 6 + 7 + 6
    assert batches[0][5] == 5_247_403  # 1,000,000 + 2,498,660 + 1,000,000 + 748,743

    # Verify foodpulse_bi_ro is strictly read-only even on analytics schema (cannot INSERT/DELETE/TRUNCATE)
    with get_connection(cfg, role="bi") as bconn:
        try:
            with bconn.cursor() as bcur:
                bcur.execute("DELETE FROM analytics.dim_restaurant WHERE restaurant_sk = -999;")
            raise AssertionError("BI role should NOT have DELETE privilege on analytics.dim_restaurant")
        except psycopg.errors.InsufficientPrivilege:
            bconn.rollback()


def test_w02_and_w03_regression_null_order_review_and_zero_item_order() -> None:
    """Regression test for Phase 4 audit W-02 (review with NULL order_id) and W-03 (zero-item order).

    Executes the exact production 06/07/08/09 SQL scripts inside isolated temporary schemas so
    production raw, staging, and analytics remain untouched.
    """
    cfg = WarehouseConfig.from_env()
    sfx = uuid.uuid4().hex[:8]
    stg_s = f"test_stg_w0203_{sfx}"
    ana_s = f"test_ana_w0203_{sfx}"
    aud_s = f"test_aud_w0203_{sfx}"

    def rewrite_sql(filename: str) -> str:
        raw_txt = (cfg.sql_dir / filename).read_text(encoding="utf-8")
        lines = [ln for ln in raw_txt.splitlines() if not ln.strip().startswith(("GRANT ", "REVOKE "))]
        return (
            "\n".join(lines)
            .replace("staging.", f"{stg_s}.")
            .replace("analytics.", f"{ana_s}.")
            .replace("audit.", f"{aud_s}.")
            .replace("CREATE SCHEMA IF NOT EXISTS analytics;", f"CREATE SCHEMA IF NOT EXISTS {ana_s};")
            .replace("CREATE SCHEMA IF NOT EXISTS audit;", f"CREATE SCHEMA IF NOT EXISTS {aud_s};")
        )

    ddl_staging = (
        "\n".join(
            ln for ln in (cfg.sql_dir / "04_create_staging_schema.sql").read_text(encoding="utf-8").splitlines()
            if not ln.strip().startswith(("GRANT ", "REVOKE "))
        )
        .replace("staging.", f"{stg_s}.")
        .replace("audit.", f"{aud_s}.")
        .replace("CREATE SCHEMA IF NOT EXISTS staging;", f"CREATE SCHEMA IF NOT EXISTS {stg_s};")
        .replace("CREATE SCHEMA IF NOT EXISTS audit;", f"CREATE SCHEMA IF NOT EXISTS {aud_s};")
    )

    try:
        with get_connection(cfg, role="admin") as conn:
            with conn.cursor() as cur:
                cur.execute(f"CREATE SCHEMA {stg_s}; CREATE SCHEMA {ana_s}; CREATE SCHEMA {aud_s};")
                cur.execute(ddl_staging)
                cur.execute(rewrite_sql("06_create_analytics_schema.sql"))

                # Seed minimal valid dimensions + 1 normal order + 1 ZERO-ITEM order (W-03) + 1 NULL-order_id review (W-02)
                cur.execute(
                    f"""
                    INSERT INTO {stg_s}.stg_branches (id, branch_name, is_active, _batch_id) VALUES (1, 'Dhanmondi Branch', TRUE, 1);
                    INSERT INTO {stg_s}.stg_categories (id, category_name, display_order, is_active, _batch_id) VALUES (1, 'Juices', 1, TRUE, 1);
                    INSERT INTO {stg_s}.stg_products (id, category_id, product_name, catalog_price, has_catalog_discount, is_seasonal, is_available, _batch_id)
                    VALUES (1, 1, 'Mango Juice', 200.00, FALSE, FALSE, TRUE, 1);
                    INSERT INTO {stg_s}.stg_delivery_zones (id, zone_name, standard_delivery_fee, min_order_amount, zone_estimated_minutes, is_active, _batch_id)
                    VALUES (1, 'Zone 1', 50.00, 100.00, 30, TRUE, 1);
                    INSERT INTO {stg_s}.stg_coupons (id, coupon_code, discount_type, discount_value, min_order_amount, is_active, _batch_id)
                    VALUES (1, 'WELCOME10', 'fixed', 50.00, 100.00, TRUE, 1);
                    INSERT INTO {stg_s}.stg_customers (id, customer_code, has_phone, has_email, phone_verified, email_verified, has_referrer, _batch_id)
                    VALUES (1, 'CUST-00001', TRUE, TRUE, TRUE, TRUE, FALSE, 1);

                    INSERT INTO {stg_s}.stg_orders (
                        id, order_number, customer_id, branch_id, order_type, zone_id, coupon_id,
                        status, is_completed, is_cancelled, subtotal_bdt, item_discount_bdt, coupon_discount_bdt,
                        net_merchandise_revenue_bdt, delivery_fee_bdt, net_operating_revenue_bdt, tax_bdt,
                        total_amount_bdt, placed_at, completed_at, _batch_id
                    ) VALUES
                        (100, 'ORD-100', 1, 1, 'dine_in', NULL, NULL, 'completed', TRUE, FALSE,
                         200.00, 0.00, 0.00, 200.00, 0.00, 200.00, 10.00, 210.00,
                         '2026-03-10 12:00:00', '2026-03-10 12:25:00', 1),
                        -- W-03 regression case: cancelled order with ZERO order_items!
                        (101, 'ORD-101-ZERO-ITEMS', 1, 1, 'dine_in', NULL, NULL, 'cancelled', FALSE, TRUE,
                         0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00,
                         '2026-03-11 12:00:00', NULL, 1);

                    INSERT INTO {stg_s}.stg_order_items (
                        id, order_id, product_id, quantity, unit_price_bdt, gross_item_value_bdt,
                        item_discount_bdt, line_subtotal_bdt, _batch_id
                    ) VALUES (1, 100, 1, 1, 200.00, 200.00, 0.00, 200.00, 1);

                    INSERT INTO {stg_s}.stg_payments (
                        id, order_id, method, method_group, amount_bdt, status, paid_at, created_at, _batch_id
                    ) VALUES (1, 100, 'cash', 'Cash', 210.00, 'paid', '2026-03-10 12:01:00', '2026-03-10 12:00:00', 1);

                    INSERT INTO {stg_s}.stg_reviews (
                        id, customer_id, product_id, order_id, rating, has_comment, comment_length,
                        is_approved, created_at, is_completed_order_review, dq_non_completed_order_review, _batch_id
                    ) VALUES
                        (1, 1, 1, 100,  5, TRUE, 4, TRUE, '2026-03-10 13:00:00', TRUE,  FALSE, 1),
                        -- W-02 regression case: product review with NULL order_id!
                        (2, 1, 1, NULL, 4, FALSE, 0, TRUE, '2026-03-11 14:00:00', FALSE, FALSE, 1);
                    """
                )

                # Execute production 07, 08, and 09 SQL scripts against the isolated sandbox
                cur.execute(rewrite_sql("07_load_analytics_dimensions.sql"))
                cur.execute(rewrite_sql("08_load_analytics_facts.sql").replace("%(batch_id)s", "1"))
                cur.execute(rewrite_sql("09_add_analytics_constraints_and_indexes.sql"))

                # Assert W-03: Zero-item order #101 preserved cleanly with item_line_count=0, total_units=0, gross=0.00
                cur.execute(
                    f"SELECT order_id, item_line_count, total_units, gross_item_value_bdt FROM {ana_s}.fact_order ORDER BY order_id;"
                )
                assert cur.fetchall() == [
                    (100, 1, 1, Decimal("200.00")),
                    (101, 0, 0, Decimal("0.00")),
                ]

                # Assert W-02: Review #2 with NULL order_id preserved cleanly with branch_sk=-1 sentinel & FK valid!
                cur.execute(
                    f"""
                    SELECT review_id, order_id, branch_sk, parent_order_status, is_completed_order_review
                    FROM {ana_s}.fact_review
                    ORDER BY review_id;
                    """
                )
                assert cur.fetchall() == [
                    (1, 100, 1, "completed", True),
                    (2, None, -1, None, False),
                ]
            conn.commit()
    finally:
        with get_connection(cfg, role="admin") as conn:
            with conn.cursor() as cur:
                cur.execute(f"DROP SCHEMA IF EXISTS {ana_s} CASCADE;")
                cur.execute(f"DROP SCHEMA IF EXISTS {stg_s} CASCADE;")
                cur.execute(f"DROP SCHEMA IF EXISTS {aud_s} CASCADE;")
            conn.commit()
