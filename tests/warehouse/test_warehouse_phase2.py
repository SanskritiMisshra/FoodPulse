"""Automated tests for Phase 2 PostgreSQL warehouse DDL generation, security, and live DB validation."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import psycopg
import pytest

from foodpulse.warehouse.config import WarehouseConfig
from foodpulse.warehouse.db import get_connection
from foodpulse.warehouse.ddl_generator import generate_raw_ddl_files


def test_warehouse_config_never_exposes_passwords_in_repr_or_summary() -> None:
    cfg = WarehouseConfig(
        password="SUPER_SECRET_ETL_PW",
        admin_password="SUPER_SECRET_ADMIN_PW",
        bi_password="SUPER_SECRET_BI_PW",
    )
    assert "SUPER_SECRET" not in repr(cfg)
    assert "SUPER_SECRET" not in cfg.safe_connection_summary("etl")
    assert "SUPER_SECRET" not in cfg.safe_connection_summary("admin")
    assert "SUPER_SECRET" not in cfg.safe_connection_summary("bi")
    assert "***" in cfg.safe_connection_summary("etl")


def test_ddl_generator_produces_valid_44_table_numeric_sql(tmp_path: Path) -> None:
    root = Path(r"d:\FoodPulse")
    cfg = WarehouseConfig(project_root=root)
    # Write into tmp_path/sql via subclassed path check
    f1, f2, summary = generate_raw_ddl_files(cfg)
    assert f1.exists() and f2.exists()
    assert summary["enums"] == 23
    assert summary["tables"] == 44
    assert summary["foreign_keys"] == 60
    assert summary["unique_constraints"] >= 19

    sql_text = f1.read_text(encoding="utf-8")
    non_comment_sql = "\n".join(
        ln for ln in sql_text.splitlines() if not ln.lstrip().startswith("--")
    )
    assert "CREATE TABLE raw.orders" in non_comment_sql
    assert "CREATE TABLE raw.settings" in non_comment_sql
    assert '"group"' in non_comment_sql
    assert "NUMERIC(12,2)" in non_comment_sql
    assert "DOUBLE PRECISION" not in non_comment_sql.upper()
    assert "FLOAT" not in non_comment_sql.upper()
    assert "_batch_id" in non_comment_sql

    con_text = f2.read_text(encoding="utf-8")
    assert "idx_auth_tokens_tokenable" in con_text
    assert "chk_reviews_rating" in con_text


def _pg_reachable(cfg: WarehouseConfig) -> bool:
    if not cfg.admin_password:
        return False
    try:
        with get_connection(cfg, role="admin") as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1;")
                return cur.fetchone() == (1,)
    except Exception:
        return False


def test_live_postgresql_schemas_row_counts_financials_and_rbac() -> None:
    cfg = WarehouseConfig.from_env()
    if not _pg_reachable(cfg):
        pytest.skip("Local PostgreSQL 17 server is not running; skipping live DB integration test.")

    with get_connection(cfg, role="admin") as conn:
        with conn.cursor() as cur:
            # 1. All 4 schemas exist
            cur.execute(
                "SELECT schema_name FROM information_schema.schemata WHERE schema_name IN ('raw','staging','analytics','audit') ORDER BY 1"
            )
            assert [r[0] for r in cur.fetchall()] == ["analytics", "audit", "raw", "staging"]

            # 2. All 44 raw tables exist
            cur.execute(
                "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='raw' AND table_type='BASE TABLE'"
            )
            assert cur.fetchone()[0] == 44

            # 3. Exact financial benchmarks on raw.orders (exact NUMERIC, 0.00 variance)
            cur.execute(
                """
                SELECT COUNT(*),
                       SUM(subtotal - coupon_discount),
                       SUM(total_amount)
                FROM raw.orders
                WHERE status = 'completed'
                """
            )
            comp_ord, net_merch, gross_billed = cur.fetchone()
            assert comp_ord == 999_950
            assert net_merch == Decimal("1062487854.00")
            assert gross_billed == Decimal("1147560246.47")

            # 4. All 44 PKs & 60 FKs validated in pg_constraint
            cur.execute(
                """
                SELECT c.contype, COUNT(*)
                FROM pg_constraint c
                JOIN pg_namespace n ON n.oid = c.connamespace
                WHERE n.nspname = 'raw' AND c.convalidated = true
                GROUP BY c.contype
                """
            )
            con_map = dict(cur.fetchall())
            assert con_map.get("p") == 44
            assert con_map.get("f") == 60
            assert con_map.get("c") == 1

    # 5. Least-privilege RBAC: foodpulse_bi_ro MUST be blocked from reading raw.customers (PII)
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with get_connection(cfg, role="bi") as bi_conn:
            with bi_conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) FROM raw.customers;")
