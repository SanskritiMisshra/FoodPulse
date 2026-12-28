"""Phase 2 Step 5: Independent PostgreSQL database validation (tables, rows, constraints, financials, RBAC)."""

from __future__ import annotations

import json
import logging
from decimal import Decimal
from typing import Any

import pandas as pd
import psycopg
from psycopg import sql

from .config import WarehouseConfig
from .db import get_connection

logger = logging.getLogger("foodpulse.warehouse.validator")

EXPECTED_TOTAL_ROWS = 14_486_962
FINANCIAL_BENCHMARKS_DECIMAL: dict[str, Decimal] = {
    "completed_orders": Decimal("999950"),
    "gross_item_value_bdt": Decimal("1141327650.00"),
    "item_discounts_bdt": Decimal("52373730.00"),
    "order_subtotal_bdt": Decimal("1088953920.00"),
    "coupon_discounts_bdt": Decimal("26466066.00"),
    "net_merchandise_revenue_bdt": Decimal("1062487854.00"),
    "delivery_fees_bdt": Decimal("31948000.00"),
    "net_operating_revenue_bdt": Decimal("1094435854.00"),
    "vat_tax_bdt": Decimal("53124392.47"),
    "gross_customer_billed_bdt": Decimal("1147560246.47"),
    "completed_items_subtotal_bdt": Decimal("1088953920.00"),
    "paid_payments_bdt": Decimal("1147560246.47"),
    "pending_payments_bdt": Decimal("45124.13"),
    "refunded_payments_bdt": Decimal("12653.00"),
    "processed_refunds_bdt": Decimal("12653.00"),
    "all_orders_gross_billed_bdt": Decimal("1147618023.60"),
}


def run_database_validation(config: WarehouseConfig) -> dict[str, Any]:
    """Independently verify all 44 tables, exact row counts, types, PK/FK constraints, financials, and RBAC."""
    config.ensure_dirs()
    inv_df = pd.read_csv(config.phase0_reports_dir / "source_inventory.csv")
    inv_csv = inv_df[inv_df["file_format"] == ".csv"].copy()
    expected_rows = {str(r["table_name"]): int(r["row_count"]) for _, r in inv_csv.iterrows()}
    expected_cols = {str(r["table_name"]): int(r["column_count"]) for _, r in inv_csv.iterrows()}

    table_checks: list[dict[str, Any]] = []
    constraint_summary: dict[str, Any] = {}
    financial_checks: list[dict[str, Any]] = []
    numeric_type_audit: list[dict[str, Any]] = []

    with get_connection(config, role="admin") as conn:
        with conn.cursor() as cur:
            # 1. Verify schemas
            cur.execute(
                "SELECT schema_name FROM information_schema.schemata WHERE schema_name IN ('raw','staging','analytics','audit') ORDER BY schema_name"
            )
            schemas_found = [r[0] for r in cur.fetchall()]

            # 2. Verify all raw tables + exact row counts + column counts
            cur.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = 'raw' AND table_type = 'BASE TABLE' ORDER BY table_name"
            )
            db_tables = [r[0] for r in cur.fetchall()]

            for tname in sorted(set(expected_rows) | set(db_tables)):
                in_db = tname in db_tables
                if not in_db:
                    table_checks.append(
                        {"table_name": tname, "expected_rows": expected_rows.get(tname), "db_rows": None, "row_diff": None, "expected_source_cols": expected_cols.get(tname), "db_total_cols": None, "status": "MISSING_TABLE"}
                    )
                    continue
                cur.execute(sql.SQL("SELECT COUNT(*) FROM raw.{};").format(sql.Identifier(tname)))
                db_cnt = int(cur.fetchone()[0])
                cur.execute(
                    "SELECT COUNT(*) FROM information_schema.columns WHERE table_schema='raw' AND table_name=%s",
                    (tname,),
                )
                db_col_cnt = int(cur.fetchone()[0])
                exp_r = expected_rows.get(tname, -1)
                exp_c = expected_cols.get(tname, -1)
                # Expect exact source columns + 3 lineage metadata columns
                ok = (db_cnt == exp_r) and (db_col_cnt == exp_c + 3)
                table_checks.append(
                    {
                        "table_name": tname,
                        "expected_rows": exp_r,
                        "db_rows": db_cnt,
                        "row_diff": db_cnt - exp_r,
                        "expected_source_cols": exp_c,
                        "db_total_cols": db_col_cnt,
                        "status": "PASS" if ok else "FAIL",
                    }
                )

            # 3. Verify all monetary columns use exact NUMERIC (0 FLOAT/REAL/DOUBLE PRECISION)
            cur.execute(
                """
                SELECT table_name, column_name, data_type, numeric_precision, numeric_scale
                FROM information_schema.columns
                WHERE table_schema = 'raw'
                  AND data_type IN ('real', 'double precision', 'numeric')
                ORDER BY table_name, column_name
                """
            )
            float_cols = []
            for t, c, dt, prec, scale in cur.fetchall():
                numeric_type_audit.append({"table_name": t, "column_name": c, "data_type": dt, "precision": prec, "scale": scale})
                if dt in ("real", "double precision"):
                    float_cols.append(f"{t}.{c}")

            # 4. Verify PK, UNIQUE, CHECK, FK constraints in pg_constraint (all validated!)
            cur.execute(
                """
                SELECT c.contype, COUNT(*) AS total,
                       SUM(CASE WHEN c.convalidated THEN 1 ELSE 0 END) AS validated
                FROM pg_constraint c
                JOIN pg_namespace n ON n.oid = c.connamespace
                WHERE n.nspname = 'raw'
                GROUP BY c.contype
                ORDER BY c.contype
                """
            )
            type_labels = {"p": "primary_keys", "f": "foreign_keys", "u": "unique_constraints", "c": "check_constraints"}
            for contype, tot, val in cur.fetchall():
                constraint_summary[type_labels.get(contype, contype)] = {"total": int(tot), "validated": int(val)}

            # 5. Independent Financial Reconciliation directly in PostgreSQL (exact NUMERIC!)
            cur.execute(
                """
                SELECT
                    COUNT(*),
                    SUM(subtotal + discount_amount),
                    SUM(discount_amount),
                    SUM(subtotal),
                    SUM(coupon_discount),
                    SUM(subtotal - coupon_discount),
                    SUM(delivery_fee),
                    SUM(subtotal - coupon_discount + delivery_fee),
                    SUM(tax),
                    SUM(total_amount)
                FROM raw.orders
                WHERE status = 'completed'
                """
            )
            r_comp = cur.fetchone()

            cur.execute("SELECT SUM(total_amount) FROM raw.orders")
            all_orders_tot = cur.fetchone()[0]

            cur.execute(
                """
                SELECT SUM(oi.subtotal)
                FROM raw.order_items oi
                JOIN raw.orders o ON o.id = oi.order_id
                WHERE o.status = 'completed'
                """
            )
            comp_items_sub = cur.fetchone()[0]

            cur.execute("SELECT status::text, SUM(amount) FROM raw.payments GROUP BY status")
            pay_map = {k: v for k, v in cur.fetchall()}

            cur.execute("SELECT SUM(amount) FROM raw.refunds WHERE status = 'processed'")
            proc_refunds = cur.fetchone()[0]

            observed_fin: dict[str, Decimal] = {
                "completed_orders": Decimal(str(r_comp[0])),
                "gross_item_value_bdt": Decimal(str(r_comp[1])),
                "item_discounts_bdt": Decimal(str(r_comp[2])),
                "order_subtotal_bdt": Decimal(str(r_comp[3])),
                "coupon_discounts_bdt": Decimal(str(r_comp[4])),
                "net_merchandise_revenue_bdt": Decimal(str(r_comp[5])),
                "delivery_fees_bdt": Decimal(str(r_comp[6])),
                "net_operating_revenue_bdt": Decimal(str(r_comp[7])),
                "vat_tax_bdt": Decimal(str(r_comp[8])),
                "gross_customer_billed_bdt": Decimal(str(r_comp[9])),
                "completed_items_subtotal_bdt": Decimal(str(comp_items_sub)),
                "paid_payments_bdt": Decimal(str(pay_map.get("paid", Decimal("0.00")))),
                "pending_payments_bdt": Decimal(str(pay_map.get("pending", Decimal("0.00")))),
                "refunded_payments_bdt": Decimal(str(pay_map.get("refunded", Decimal("0.00")))),
                "processed_refunds_bdt": Decimal(str(proc_refunds)),
                "all_orders_gross_billed_bdt": Decimal(str(all_orders_tot)),
            }

            for k, exp in FINANCIAL_BENCHMARKS_DECIMAL.items():
                obs = observed_fin[k]
                diff = obs - exp
                financial_checks.append(
                    {
                        "metric": k,
                        "expected": str(exp),
                        "postgres_observed": str(obs),
                        "difference": str(diff),
                        "status": "PASS" if diff == Decimal("0") else "FAIL",
                    }
                )

    # 6. Least-privilege RBAC test: verify foodpulse_bi_ro CANNOT read raw.customers (PII)
    bi_blocked_from_raw = False
    try:
        with get_connection(config, role="bi") as bi_conn:
            with bi_conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) FROM raw.customers;")
    except psycopg.errors.InsufficientPrivilege:
        bi_blocked_from_raw = True

    total_db_rows = sum(r["db_rows"] or 0 for r in table_checks)
    all_tables_pass = all(r["status"] == "PASS" for r in table_checks) and len(db_tables) == 44
    all_fin_pass = all(r["status"] == "PASS" for r in financial_checks)

    payload = {
        "schemas_verified": schemas_found,
        "raw_table_count": len(db_tables),
        "total_db_rows": total_db_rows,
        "expected_total_rows": EXPECTED_TOTAL_ROWS,
        "exact_total_row_match": total_db_rows == EXPECTED_TOTAL_ROWS,
        "all_44_tables_pass": all_tables_pass,
        "float_columns_found": float_cols,
        "numeric_columns_count": len(numeric_type_audit),
        "constraints_verified": constraint_summary,
        "all_financial_benchmarks_pass": all_fin_pass,
        "bi_role_blocked_from_raw_pii": bi_blocked_from_raw,
        "financial_checks": financial_checks,
        "table_checks": table_checks,
    }
    (config.phase2_reports_dir / "validation_report.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    pd.DataFrame(table_checks).to_csv(config.phase2_reports_dir / "validation_table_counts.csv", index=False)
    pd.DataFrame(financial_checks).to_csv(config.phase2_reports_dir / "validation_financial_checks.csv", index=False)
    return payload
