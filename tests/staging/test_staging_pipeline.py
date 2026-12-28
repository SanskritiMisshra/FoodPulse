"""Automated tests for Phase 3: Staging Transformations & Data Quality Engineering.

Covers:
  1. Disk-space safety guard behavior.
  2. Live staging schema exact NUMERIC data types & zero forbidden PII columns.
  3. Live financial reconciliation against all 20 Phase 2 benchmarks (0.00 BDT).
  4. Live referential integrity & row-count reconciliation across all 17 staged tables.
  5. Live raw schema immutability (44 tables, 14,486,962 rows) & RBAC isolation.
  6. Isolated synthetic test schema (zero touch on production raw/staging):
     - HARD_REJECT quarantine (NULL PK, duplicate PK, orphan FK, bad formula, bad qty, bad rating).
     - SOFT_QUARANTINE & dq_* flags + NULL/whitespace normalization.
     - Double-run idempotency (identical row counts & zero duplicate rejections).
     - Batch recovery via resume_batch_id after simulated mid-batch failure.
"""

from __future__ import annotations

from decimal import Decimal
import uuid

import psycopg
import pytest

from foodpulse.staging.config import (
    DiskSpaceGuardError,
    STAGING_TABLE_ORDER,
    StagingConfig,
    check_disk_space_guard,
)
from foodpulse.staging.dq_validator import validate_staging_layer
from foodpulse.staging.pipeline import StagingPipeline
from foodpulse.warehouse.db import get_connection


# ---------------------------------------------------------------------------
# 1. Disk-Space Safety Guard
# ---------------------------------------------------------------------------
def test_disk_space_guard_raises_when_threshold_breached() -> None:
    snap = check_disk_space_guard(min_c_gib=0.01, min_d_gib=0.01, stage="unit_ok")
    assert snap.c_free_gib > 0
    assert snap.d_free_gib > 0

    with pytest.raises(DiskSpaceGuardError, match="SAFETY STOP"):
        check_disk_space_guard(min_c_gib=999_999.0, min_d_gib=0.01, stage="unit_trip")


# ---------------------------------------------------------------------------
# 2. Live Staging Types, PII Boundary, Financial Reconciliation & Immutability
# ---------------------------------------------------------------------------
def test_live_staging_types_are_exact_numeric_and_pii_free() -> None:
    cfg = StagingConfig()
    forbidden_pii = {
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
    with get_connection(cfg.warehouse, role="etl") as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT table_name, column_name, data_type
                FROM information_schema.columns
                WHERE table_schema = 'staging'
                ORDER BY table_name, ordinal_position;
                """
            )
            cols = cur.fetchall()

    assert len(cols) > 0, "staging schema has no columns"
    float_cols = [f"{t}.{c} ({dt})" for t, c, dt in cols if dt in ("real", "double precision")]
    assert float_cols == [], f"Found floating-point columns in staging: {float_cols}"

    pii_found = [f"{t}.{c}" for t, c, _ in cols if c in forbidden_pii]
    assert pii_found == [], f"Found forbidden PII columns in staging: {pii_found}"

    monetary_cols = [
        (t, c, dt)
        for t, c, dt in cols
        if c.endswith("_bdt") or c in ("catalog_price", "discounted_price", "standard_delivery_fee", "min_order_amount", "discount_value", "max_discount")
    ]
    assert len(monetary_cols) >= 20
    assert all(dt == "numeric" for _, _, dt in monetary_cols)


def test_live_staging_validation_financials_ri_and_raw_immutability() -> None:
    cfg = StagingConfig()
    with get_connection(cfg.warehouse, role="etl") as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT batch_id, total_raw_rows, total_staged_rows, tables_completed
                FROM audit.staging_batches
                WHERE status = 'COMPLETED'
                ORDER BY batch_id DESC
                LIMIT 1;
                """
            )
            latest_row = cur.fetchone()
    assert latest_row is not None, "No completed staging batch found"
    latest_batch, batch_raw_tot, batch_stg_tot, batch_tbl_cnt = latest_row
    assert batch_tbl_cnt == 17
    assert int(batch_raw_tot) == 6_195_886
    assert int(batch_stg_tot) == 6_195_886

    report = validate_staging_layer(batch_id=int(latest_batch), config=cfg, persist_to_audit=False)
    assert report.all_hard_gates_passed is True
    assert report.raw_table_count == 44
    assert report.raw_total_rows == 14_486_962
    assert report.raw_immutable_ok is True
    assert report.bi_role_blocked_from_staging is True
    assert report.staging_pii_columns_found == []
    assert all(r["reconciled"] for r in report.row_reconciliation)
    assert sum(r["staged_rows"] for r in report.row_reconciliation) == 6_195_886
    assert len(report.financial_checks) == 20
    assert all(f.passed for f in report.financial_checks)

    dq_by_code = {c.rule_code: c for c in report.dq_checks}
    assert sum(1 for c in report.dq_checks if c.rule_type == "HARD_GATE") == 23
    for required_rule in (
        "UNIQUENESS_ORDER_NUMBER",
        "CONSISTENCY_CHANNEL_ATTRIBUTES",
        "TIMELINESS_ORDER_COMPLETED_AFTER_PLACED",
        "COMPLETENESS_DELIVERY_DISPATCH",
        "VALIDITY_VAT_WITHIN_ONE_PAISA",
    ):
        assert dq_by_code[required_rule].status == "PASS"
        assert dq_by_code[required_rule].failed_count == 0

    # Verify -0.01 BDT banker's-rounding VAT anomaly is preserved verbatim (never recomputed)
    assert dq_by_code["ANOMALY_VAT_BANKERS_ROUNDING_DRIFT"].failed_count == 1247


# ---------------------------------------------------------------------------
# 3. Isolated Synthetic Sandbox: Hard Rejects, Null Handling, Idempotency & Batch Recovery
# ---------------------------------------------------------------------------
@pytest.fixture()
def isolated_staging_sandbox():
    """Create isolated temporary schemas (raw, staging, audit) inside foodpulse DB, tear down cleanly."""
    suffix = uuid.uuid4().hex[:8]
    raw_s = f"test_raw_{suffix}"
    stg_s = f"test_stg_{suffix}"
    aud_s = f"test_aud_{suffix}"

    base_cfg = StagingConfig()
    test_cfg = StagingConfig(
        warehouse=base_cfg.warehouse,
        raw_schema=raw_s,
        staging_schema=stg_s,
        audit_schema=aud_s,
        min_c_free_gib=0.01,
        min_d_free_gib=0.01,
    )

    ddl_template = base_cfg.ddl_path.read_text(encoding="utf-8")
    # Strip production role grant lines & rewrite schema names for isolated test schemas
    sandbox_ddl_lines = [
        ln for ln in ddl_template.splitlines()
        if not ln.strip().startswith(("GRANT ", "REVOKE "))
    ]
    sandbox_ddl = (
        "\n".join(sandbox_ddl_lines)
        .replace("staging.", f"{stg_s}.")
        .replace("audit.", f"{aud_s}.")
        .replace("CREATE SCHEMA IF NOT EXISTS staging;", f"CREATE SCHEMA IF NOT EXISTS {stg_s};")
        .replace("CREATE SCHEMA IF NOT EXISTS audit;", f"CREATE SCHEMA IF NOT EXISTS {aud_s};")
    )

    with get_connection(base_cfg.warehouse, role="admin") as conn:
        with conn.cursor() as cur:
            cur.execute(f"CREATE SCHEMA {raw_s};")
            cur.execute(f"CREATE SCHEMA {stg_s};")
            cur.execute(f"CREATE SCHEMA {aud_s};")
            cur.execute(sandbox_ddl)

            # Create lightweight raw test tables (no PK/FK constraints so we can inject corrupt rows!)
            cur.execute(
                f"""
                CREATE TABLE {raw_s}.branches (
                    id INTEGER, name VARCHAR(255), address TEXT, phone VARCHAR(50),
                    latitude NUMERIC(10,7), longitude NUMERIC(10,7), is_active BOOLEAN,
                    created_at TIMESTAMP, updated_at TIMESTAMP
                );
                CREATE TABLE {raw_s}.holidays (
                    id INTEGER, branch_id INTEGER, holiday_date DATE, reason VARCHAR(255), is_closed BOOLEAN
                );
                CREATE TABLE {raw_s}.categories (
                    id INTEGER, name VARCHAR(255), description TEXT, display_order INTEGER,
                    is_active BOOLEAN, created_at TIMESTAMP, updated_at TIMESTAMP
                );
                CREATE TABLE {raw_s}.products (
                    id INTEGER, category_id INTEGER, name VARCHAR(255), description TEXT,
                    price NUMERIC(10,2), discounted_price NUMERIC(10,2), is_seasonal BOOLEAN,
                    is_available BOOLEAN, created_at TIMESTAMP, updated_at TIMESTAMP
                );
                CREATE TABLE {raw_s}.delivery_zones (
                    id INTEGER, name VARCHAR(255), delivery_fee NUMERIC(10,2),
                    min_order_amount NUMERIC(10,2), estimated_minutes INTEGER, is_active BOOLEAN
                );
                CREATE TABLE {raw_s}.coupons (
                    id INTEGER, code VARCHAR(100), title VARCHAR(255), description TEXT,
                    discount_type VARCHAR(20), discount_value NUMERIC(10,2),
                    min_order_amount NUMERIC(10,2), max_discount NUMERIC(10,2),
                    usage_limit INTEGER, per_customer_limit INTEGER, used_count INTEGER,
                    start_date DATE, end_date DATE, is_active BOOLEAN, created_at TIMESTAMP
                );
                CREATE TABLE {raw_s}.customers (
                    id INTEGER, name VARCHAR(255), phone VARCHAR(50), email VARCHAR(255),
                    password_hash VARCHAR(255), phone_verified BOOLEAN, email_verified BOOLEAN,
                    loyalty_balance INTEGER, referral_code VARCHAR(100), referred_by INTEGER,
                    created_at TIMESTAMP, updated_at TIMESTAMP
                );
                CREATE TABLE {raw_s}.customer_addresses (
                    id INTEGER, customer_id INTEGER, zone_id INTEGER, label VARCHAR(100),
                    recipient_name VARCHAR(255), recipient_phone VARCHAR(50), address_line VARCHAR(255),
                    area VARCHAR(255), city VARCHAR(255), postal_code VARCHAR(20),
                    landmark VARCHAR(255), delivery_instructions TEXT,
                    latitude NUMERIC(10,7), longitude NUMERIC(10,7), is_default BOOLEAN, created_at TIMESTAMP
                );
                CREATE TABLE {raw_s}.users (
                    id INTEGER, branch_id INTEGER, name VARCHAR(255), email VARCHAR(255),
                    phone VARCHAR(50), password_hash VARCHAR(255), role VARCHAR(30),
                    is_active BOOLEAN, last_login_at TIMESTAMP, created_at TIMESTAMP, updated_at TIMESTAMP
                );
                CREATE TABLE {raw_s}.delivery_personnel (
                    id INTEGER, user_id INTEGER, vehicle_type VARCHAR(100), vehicle_number VARCHAR(100),
                    license_number VARCHAR(100), availability VARCHAR(30),
                    current_latitude NUMERIC(10,7), current_longitude NUMERIC(10,7)
                );
                CREATE TABLE {raw_s}.orders (
                    id INTEGER, order_number VARCHAR(100), customer_id INTEGER, branch_id INTEGER,
                    order_type VARCHAR(30), table_id INTEGER, address_id INTEGER, coupon_id INTEGER,
                    recipient_name VARCHAR(255), recipient_phone VARCHAR(50), address_snapshot TEXT,
                    delivery_latitude NUMERIC(10,7), delivery_longitude NUMERIC(10,7), status VARCHAR(30),
                    subtotal NUMERIC(12,2), discount_amount NUMERIC(10,2), coupon_discount NUMERIC(10,2),
                    delivery_fee NUMERIC(10,2), tax NUMERIC(10,2), total_amount NUMERIC(12,2),
                    loyalty_earned INTEGER, loyalty_used INTEGER, notes TEXT, cancellation_reason TEXT,
                    placed_at TIMESTAMP, completed_at TIMESTAMP, created_at TIMESTAMP, updated_at TIMESTAMP
                );
                CREATE TABLE {raw_s}.order_status_history (
                    id INTEGER, order_id INTEGER, status VARCHAR(30), changed_by INTEGER,
                    notes TEXT, created_at TIMESTAMP
                );
                CREATE TABLE {raw_s}.order_items (
                    id INTEGER, order_id INTEGER, product_id INTEGER, quantity INTEGER,
                    unit_price NUMERIC(10,2), discount NUMERIC(10,2), subtotal NUMERIC(12,2),
                    special_instructions TEXT
                );
                CREATE TABLE {raw_s}.payments (
                    id INTEGER, order_id INTEGER, method VARCHAR(30), amount NUMERIC(12,2),
                    transaction_id VARCHAR(100), status VARCHAR(30), paid_at TIMESTAMP,
                    gateway_response TEXT, created_at TIMESTAMP
                );
                CREATE TABLE {raw_s}.refunds (
                    id INTEGER, order_id INTEGER, payment_id INTEGER, amount NUMERIC(12,2),
                    reason TEXT, status VARCHAR(30), processed_by INTEGER,
                    processed_at TIMESTAMP, created_at TIMESTAMP
                );
                CREATE TABLE {raw_s}.coupon_redemptions (
                    id INTEGER, coupon_id INTEGER, customer_id INTEGER, order_id INTEGER,
                    discount_amount NUMERIC(10,2), redeemed_at TIMESTAMP
                );
                CREATE TABLE {raw_s}.deliveries (
                    id INTEGER, order_id INTEGER, delivery_person_id INTEGER, status VARCHAR(30),
                    assigned_at TIMESTAMP, picked_up_at TIMESTAMP, delivered_at TIMESTAMP,
                    delivery_notes TEXT, failure_reason TEXT, proof_image_url VARCHAR(255)
                );
                CREATE TABLE {raw_s}.reviews (
                    id INTEGER, customer_id INTEGER, product_id INTEGER, order_id INTEGER,
                    rating INTEGER, comment TEXT, is_approved BOOLEAN, created_at TIMESTAMP
                );
                """
            )

            # Seed valid rows + deliberately corrupt rows to exercise every quarantine path
            cur.execute(
                f"""
                INSERT INTO {raw_s}.branches VALUES
                    (1, '  Gulshan Branch  ', '123 Road', '01700000001', 23.79, 90.41, TRUE, '2026-01-01 00:00:00', '2026-01-01 00:00:00'),
                    (1, 'Duplicate Branch',   '123 Road', '01700000002', 23.79, 90.41, TRUE, '2026-01-01 00:00:00', '2026-01-01 00:00:00'),
                    (NULL, 'Null PK Branch',  '123 Road', '01700000003', 23.79, 90.41, TRUE, '2026-01-01 00:00:00', '2026-01-01 00:00:00');

                INSERT INTO {raw_s}.holidays VALUES
                    (1, 1, '2026-02-21', '  Language Day  ', TRUE),
                    (2, 999, '2026-03-26', 'Orphan Branch Holiday', TRUE);

                INSERT INTO {raw_s}.categories VALUES
                    (1, '  Juices ', '   ', 1, TRUE, '2026-01-01', '2026-01-01');

                INSERT INTO {raw_s}.products VALUES
                    (1, 1, 'Mango Juice', 'Fresh', 200.00, 180.00, FALSE, TRUE, '2026-01-01', '2026-01-01'),
                    (2, 1, 'Bad Negative Price', NULL, -50.00, NULL, FALSE, TRUE, '2026-01-01', '2026-01-01');

                INSERT INTO {raw_s}.delivery_zones VALUES
                    (1, 'Zone 1', 80.00, 100.00, 35, TRUE);

                INSERT INTO {raw_s}.coupons VALUES
                    (1, ' freedel ', 'Free Delivery', '   ', 'fixed', 0.00, 0.00, NULL, 100, 1, 99, '2026-01-01', '2026-12-31', TRUE, '2026-01-01');

                INSERT INTO {raw_s}.customers VALUES
                    (1, 'Sensitive Name', '01711111111', 'pii@example.com', 'hash123', TRUE, TRUE, 500, 'REF1', NULL, '2026-02-01 00:00:00', '2026-02-01 00:00:00');

                INSERT INTO {raw_s}.customer_addresses VALUES
                    (1, 1, 1, 'Home', 'Sensitive Recipient', '01711111111', 'Secret St', 'Gulshan', 'Dhaka', '1212', NULL, NULL, 23.79, 90.41, TRUE, '2026-02-01');

                INSERT INTO {raw_s}.users VALUES
                    (1, 1, 'Staff PII', 'staff@example.com', '01722222222', 'hash456', 'delivery', TRUE, NULL, '2026-01-01', '2026-01-01');

                INSERT INTO {raw_s}.delivery_personnel VALUES
                    (1, 1, 'Bike', 'DHAKA-1234', 'LIC-999', 'available', 23.79, 90.41);

                -- Orders:
                --   #100 valid completed delivery (1:1 delivery row)
                --   #101 valid dine_in+out_for_delivery soft anomaly with FREEDEL fixed 50 BDT discount
                --   #102 HARD_REJECT formula mismatch (999.99)
                --   #103 HARD_REJECT blank order_number (must NOT crash NotNullViolation)
                --   #104 HARD_REJECT coupon_discount > subtotal
                --   #105 valid pre-dispatch cancelled delivery WITHOUT delivery row (must NOT fail COMPLETENESS_DELIVERY_DISPATCH)
                INSERT INTO {raw_s}.orders VALUES
                    (100, 'ORD-100', 1, 1, 'delivery', NULL, 1, NULL, 'PII', '017', 'Addr', 23.79, 90.41, 'completed',
                     400.00, 0.00, 0.00, 60.00, 20.00, 480.00, 4, 0, NULL, '   ',
                     '2026-01-15 10:00:00', '2026-01-15 10:45:00', '2026-01-15 10:00:00', '2026-01-15 10:45:00'),
                    (101, 'ORD-101', 1, 1, 'dine_in', 1, NULL, 1, NULL, NULL, NULL, NULL, NULL, 'out_for_delivery',
                     200.00, 0.00, 50.00, 0.00, 7.50, 157.50, 2, 0, NULL, NULL,
                     '2026-02-15 10:00:00', NULL, '2026-02-15 10:00:00', '2026-02-15 10:05:00'),
                    (102, 'ORD-102', 1, 1, 'dine_in', 1, NULL, NULL, NULL, NULL, NULL, NULL, NULL, 'completed',
                     200.00, 0.00, 0.00, 0.00, 10.00, 999.99, 2, 0, NULL, NULL,
                     '2026-02-16 10:00:00', '2026-02-16 10:30:00', '2026-02-16 10:00:00', '2026-02-16 10:30:00'),
                    (103, '   ',     1, 1, 'dine_in', 1, NULL, NULL, NULL, NULL, NULL, NULL, NULL, 'completed',
                     200.00, 0.00, 0.00, 0.00, 10.00, 210.00, 2, 0, NULL, NULL,
                     '2026-02-16 11:00:00', '2026-02-16 11:20:00', '2026-02-16 11:00:00', '2026-02-16 11:20:00'),
                    (104, 'ORD-104', 1, 1, 'dine_in', 1, NULL, 1, NULL, NULL, NULL, NULL, NULL, 'completed',
                     100.00, 0.00, 150.00, 0.00, 0.00, 0.00, 0, 0, NULL, NULL,
                     '2026-02-16 12:00:00', '2026-02-16 12:20:00', '2026-02-16 12:00:00', '2026-02-16 12:20:00'),
                    (105, 'ORD-105', 1, 1, 'delivery', NULL, 1, NULL, 'PII', '017', 'Addr', 23.79, 90.41, 'cancelled',
                     200.00, 0.00, 0.00, 60.00, 10.00, 270.00, 0, 0, NULL, 'Customer cancelled before dispatch',
                     '2026-02-17 10:00:00', NULL, '2026-02-17 10:00:00', '2026-02-17 10:05:00');

                INSERT INTO {raw_s}.order_status_history VALUES
                    (1, 101, 'completed', 1, NULL, '2026-02-15 10:15:00');

                INSERT INTO {raw_s}.order_items VALUES
                    (1, 100, 1, 2, 200.00, 0.00, 400.00, '   '),
                    (2, 101, 1, 1, 200.00, 0.00, 200.00, NULL),
                    (3, 100, 1, 0, 200.00, 0.00, 0.00, 'Zero qty corrupt'),
                    (4, 105, 1, 1, 200.00, 0.00, 200.00, NULL);

                INSERT INTO {raw_s}.payments VALUES
                    (1, 100, 'bkash', 480.00, 'TXN-1', 'paid',     '2026-01-15 10:01:00', NULL, '2026-01-15 10:00:00'),
                    (2, 101, 'cash',  157.50, NULL,    'pending',  NULL,                  NULL, '2026-02-15 10:00:00'),
                    (3, 105, 'card',  270.00, 'TXN-3', 'refunded', '2026-02-17 10:01:00', NULL, '2026-02-17 10:00:00');

                INSERT INTO {raw_s}.refunds VALUES
                    (1, 105, 3, 270.00, 'Pre-dispatch cancel refund', 'processed', 1, '2026-02-17 10:10:00', '2026-02-17 10:06:00');

                INSERT INTO {raw_s}.coupon_redemptions VALUES
                    (1, 1, 1, 101, 50.00, '2026-02-15 10:00:00');

                INSERT INTO {raw_s}.deliveries VALUES
                    (1, 100, 1, 'delivered', '2026-01-15 10:15:00', '2026-01-15 10:25:00', '2026-01-15 10:45:00', NULL, NULL, NULL);

                INSERT INTO {raw_s}.reviews VALUES
                    (1, 1, 1, 100, 5, 'Great!', TRUE, '2026-01-16 12:00:00'),
                    (2, 1, 1, 101, 4, '   ',    TRUE, '2026-02-16 12:00:00'),
                    (3, 1, 1, 100, 9, 'Invalid 9 star', TRUE, '2026-01-16 12:05:00');
                """
            )
            cur.execute(f"GRANT USAGE, CREATE ON SCHEMA {raw_s}, {stg_s}, {aud_s} TO foodpulse_etl;")
            cur.execute(f"GRANT SELECT ON ALL TABLES IN SCHEMA {raw_s} TO foodpulse_etl;")
            cur.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE, TRUNCATE ON ALL TABLES IN SCHEMA {stg_s}, {aud_s} TO foodpulse_etl;")
            cur.execute(f"GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA {stg_s}, {aud_s} TO foodpulse_etl;")
        conn.commit()

    try:
        yield test_cfg
    finally:
        with get_connection(base_cfg.warehouse, role="admin") as conn:
            with conn.cursor() as cur:
                cur.execute(f"DROP SCHEMA IF EXISTS {raw_s} CASCADE;")
                cur.execute(f"DROP SCHEMA IF EXISTS {stg_s} CASCADE;")
                cur.execute(f"DROP SCHEMA IF EXISTS {aud_s} CASCADE;")
            conn.commit()


def test_sandbox_quarantine_null_handling_idempotency_and_batch_recovery(
    isolated_staging_sandbox: StagingConfig,
) -> None:
    cfg = isolated_staging_sandbox
    pipeline = StagingPipeline(cfg)

    # Run 1: Full 17-table execution on synthetic sandbox
    res1 = pipeline.run(role="etl", notes="Sandbox run 1")
    assert res1.status == "COMPLETED"
    assert res1.tables_completed == len(STAGING_TABLE_ORDER)
    assert all(r.reconciled for r in res1.table_results)

    by_tbl = {r.source_table: r for r in res1.table_results}
    # Verify HARD_REJECT catches every injected bad record and preserves raw == staged + hard_rejected
    assert by_tbl["branches"].raw_row_count == 3
    assert by_tbl["branches"].staged_row_count == 1
    assert by_tbl["branches"].hard_rejected_count == 2  # NULL PK + duplicate PK

    assert by_tbl["holidays"].hard_rejected_count == 1  # orphan branch FK
    assert by_tbl["products"].hard_rejected_count == 1  # negative price
    assert by_tbl["orders"].staged_row_count == 3       # #100, #101, #105
    assert by_tbl["orders"].hard_rejected_count == 3    # #102 formula, #103 blank order_number, #104 coupon>subtotal
    assert by_tbl["order_items"].hard_rejected_count == 1  # qty=0
    assert by_tbl["reviews"].hard_rejected_count == 1   # rating=9

    with get_connection(cfg.warehouse, role="etl") as conn:
        with conn.cursor() as cur:
            # Verify NULL & whitespace normalization
            cur.execute(f"SELECT branch_name FROM {cfg.staging_schema}.stg_branches WHERE id = 1;")
            assert cur.fetchone()[0] == "Gulshan Branch"

            cur.execute(f"SELECT description FROM {cfg.staging_schema}.stg_categories WHERE id = 1;")
            assert cur.fetchone()[0] is None  # whitespace-only normalized to NULL

            cur.execute(f"SELECT coupon_code, dq_stale_used_count FROM {cfg.staging_schema}.stg_coupons WHERE id = 1;")
            code, stale = cur.fetchone()
            assert code == "FREEDEL" and stale is True

            # Verify soft flags & non-null boolean guards on orders (#100, #101, #105)
            cur.execute(
                f"""
                SELECT id, cancellation_reason, dq_invalid_channel_status, dq_status_history_mismatch,
                       dq_delivery_fee_zone_mismatch, dq_precedes_customer_created_at,
                       dq_dine_in_freedel_coupon, net_merchandise_revenue_bdt
                FROM {cfg.staging_schema}.stg_orders
                ORDER BY id;
                """
            )
            o100, o101, o105 = cur.fetchall()
            assert o100[1] is None  # '   ' -> NULL
            assert o100[2] is False and o100[4] is True and o100[5] is True and o100[6] is False
            assert o100[7] == Decimal("400.00")
            assert o101[2] is True and o101[3] is True and o101[6] is True
            assert o101[7] == Decimal("150.00")  # 200 subtotal - 50 FREEDEL fixed coupon discount
            assert o105[1] == "Customer cancelled before dispatch"

            # Verify exact HARD_REJECT rule codes for newly guarded malformed orders (#103 & #104)
            cur.execute(
                f"""
                SELECT source_pk, rule_code
                FROM {cfg.staging_schema}.stg_rejected_records
                WHERE target_table = 'stg_orders' AND rejection_type = 'HARD_REJECT'
                ORDER BY source_pk::int;
                """
            )
            ord_rejects = dict(cur.fetchall())
            assert ord_rejects == {
                "102": "FINANCIAL_FORMULA_MISMATCH",
                "103": "MISSING_ORDER_NUMBER",
                "104": "COUPON_DISCOUNT_EXCEEDS_SUBTOTAL",
            }

            # Verify SOFT_QUARANTINE logged for order 101, review 2, coupon 1
            cur.execute(
                f"""
                SELECT rejection_type, COUNT(*)
                FROM {cfg.staging_schema}.stg_rejected_records
                GROUP BY rejection_type
                ORDER BY rejection_type;
                """
            )
            rej_counts_run1 = dict(cur.fetchall())
            assert rej_counts_run1["HARD_REJECT"] == 9
            assert rej_counts_run1["SOFT_QUARANTINE"] == 3  # 1 coupon + 1 order + 1 review

    # Verify new DQ rules directly on sandbox (including pre-dispatch cancelled delivery #105 NOT flagged as missing!)
    from foodpulse.staging.dq_validator import _evaluate_dq_rules
    with get_connection(cfg.warehouse, role="etl") as conn:
        with conn.cursor() as cur:
            sb_dq = {c.rule_code: c for c in _evaluate_dq_rules(cur, stg=cfg.staging_schema)}
    assert sb_dq["UNIQUENESS_ORDER_NUMBER"].status == "PASS"
    assert sb_dq["CONSISTENCY_CHANNEL_ATTRIBUTES"].status == "PASS"
    assert sb_dq["TIMELINESS_ORDER_COMPLETED_AFTER_PLACED"].status == "PASS"
    assert sb_dq["COMPLETENESS_DELIVERY_DISPATCH"].status == "PASS"
    assert sb_dq["COMPLETENESS_DELIVERY_DISPATCH"].failed_count == 0
    assert sb_dq["VALIDITY_VAT_WITHIN_ONE_PAISA"].status == "PASS"

    # Run 2: Full idempotency rerun must produce IDENTICAL staged & rejected counts (zero duplicate rejections)
    res2 = pipeline.run(role="etl", notes="Sandbox idempotency run 2")
    assert res2.status == "COMPLETED"
    assert res2.total_raw_rows == res1.total_raw_rows
    assert res2.total_staged_rows == res1.total_staged_rows
    assert res2.total_hard_rejected == res1.total_hard_rejected
    with get_connection(cfg.warehouse, role="etl") as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT rejection_type, COUNT(*)
                FROM {cfg.staging_schema}.stg_rejected_records
                GROUP BY rejection_type
                ORDER BY rejection_type;
                """
            )
            rej_counts_run2 = dict(cur.fetchall())
    assert rej_counts_run2 == rej_counts_run1

    # Run 3: Batch recovery + failed/retried log non-inflation test
    with get_connection(cfg.warehouse, role="etl") as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                INSERT INTO {cfg.audit_schema}.staging_batches (status, tables_planned, notes)
                VALUES ('FAILED', 17, 'Simulated mid-batch crash with failed + superseded retry log')
                RETURNING batch_id;
                """
            )
            failed_batch_id = int(cur.fetchone()[0])
            # Superseded older SUCCESS row for branches (must NOT inflate totals!)
            cur.execute(
                f"""
                INSERT INTO {cfg.audit_schema}.staging_table_logs (
                    batch_id, source_table, target_table, raw_row_count, staged_row_count,
                    hard_rejected_count, soft_flagged_count, reconciled, duration_sec, status
                )
                VALUES (%s, %s, %s, 999, 999, 0, 0, TRUE, 0.01, 'SUCCESS');
                """,
                (failed_batch_id, f"{cfg.raw_schema}.branches", f"{cfg.staging_schema}.stg_branches"),
            )
            # Latest real SUCCESS rows for first 3 tables (matching actual sandbox counts)
            for src_t, stg_t in STAGING_TABLE_ORDER[:3]:
                tr = by_tbl[src_t]
                cur.execute(
                    f"""
                    INSERT INTO {cfg.audit_schema}.staging_table_logs (
                        batch_id, source_table, target_table, raw_row_count, staged_row_count,
                        hard_rejected_count, soft_flagged_count, reconciled, duration_sec, status
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, TRUE, 0.01, 'SUCCESS');
                    """,
                    (
                        failed_batch_id,
                        f"{cfg.raw_schema}.{src_t}",
                        f"{cfg.staging_schema}.{stg_t}",
                        tr.raw_row_count,
                        tr.staged_row_count,
                        tr.hard_rejected_count,
                        tr.soft_flagged_count,
                    ),
                )
            # Prior FAILED attempt row for products (must NOT inflate totals!)
            cur.execute(
                f"""
                INSERT INTO {cfg.audit_schema}.staging_table_logs (
                    batch_id, source_table, target_table, raw_row_count, staged_row_count,
                    hard_rejected_count, soft_flagged_count, reconciled, duration_sec, status, error_message
                )
                VALUES (%s, %s, %s, 500, 0, 0, 0, FALSE, 0.01, 'FAILED', 'Simulated transient failure');
                """,
                (failed_batch_id, f"{cfg.raw_schema}.products", f"{cfg.staging_schema}.stg_products"),
            )
        conn.commit()

    res_resume = pipeline.run(resume_batch_id=failed_batch_id, role="etl")
    assert res_resume.batch_id == failed_batch_id
    assert res_resume.status == "COMPLETED"
    assert len(res_resume.table_results) == len(STAGING_TABLE_ORDER) - 3  # skipped first 3!
    assert res_resume.tables_completed == len(STAGING_TABLE_ORDER)
    # Exact full-batch totals across all 17 tables (0 inflation from superseded 999 or failed 500!)
    assert res_resume.total_raw_rows == res1.total_raw_rows
    assert res_resume.total_staged_rows == res1.total_staged_rows
    assert res_resume.total_hard_rejected == res1.total_hard_rejected
    with get_connection(cfg.warehouse, role="etl") as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT tables_completed, total_raw_rows, total_staged_rows, total_hard_rejected
                FROM {cfg.audit_schema}.staging_batches
                WHERE batch_id = %s;
                """,
                (failed_batch_id,),
            )
            db_totals = cur.fetchone()
    assert db_totals == (17, res1.total_raw_rows, res1.total_staged_rows, res1.total_hard_rejected)
