"""Phase 2 Step 6: PostgreSQL storage sizing and before/after index EXPLAIN ANALYZE benchmarks."""

from __future__ import annotations

import json
import logging
from typing import Any

import pandas as pd

from .config import WarehouseConfig
from .db import get_connection

logger = logging.getLogger("foodpulse.warehouse.benchmark")

BENCHMARK_QUERIES: dict[str, str] = {
    "Q1_monthly_revenue_completed": """
        SELECT date_trunc('month', placed_at) AS month,
               COUNT(*) AS completed_orders,
               SUM(subtotal - coupon_discount) AS net_merch_rev,
               SUM(total_amount) AS gross_billed
        FROM raw.orders
        WHERE status = 'completed'
        GROUP BY 1
        ORDER BY 1
    """,
    "Q2_branch_channel_summary": """
        SELECT b.name, o.order_type, COUNT(*) AS orders, SUM(o.subtotal - o.coupon_discount) AS net_merch_rev
        FROM raw.orders o
        JOIN raw.branches b ON b.id = o.branch_id
        WHERE o.status = 'completed'
        GROUP BY b.name, o.order_type
    """,
    "Q3_top_products_item_grain": """
        SELECT p.name, SUM(oi.quantity) AS units, SUM(oi.subtotal) AS item_sales
        FROM raw.order_items oi
        JOIN raw.orders o ON o.id = oi.order_id
        JOIN raw.products p ON p.id = oi.product_id
        WHERE o.status = 'completed' AND o.branch_id = 1
        GROUP BY p.name
        ORDER BY item_sales DESC
        LIMIT 10
    """,
    "Q4_single_customer_order_history": """
        SELECT o.id, o.placed_at, o.status, o.total_amount, p.method, p.status AS pay_status
        FROM raw.orders o
        JOIN raw.payments p ON p.order_id = o.id
        WHERE o.customer_id = 42
        ORDER BY o.placed_at DESC
        LIMIT 25
    """,
    "Q5_order_status_trail_lookup": """
        SELECT osh.status, osh.created_at
        FROM raw.order_status_history osh
        WHERE osh.order_id = 500000
        ORDER BY osh.created_at
    """,
}


def run_query_benchmarks(config: WarehouseConfig, stage_label: str) -> dict[str, Any]:
    """Execute representative queries with EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)."""
    results: dict[str, Any] = {}
    with get_connection(config, role="admin") as conn:
        with conn.cursor() as cur:
            for qname, qsql in BENCHMARK_QUERIES.items():
                cur.execute(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {qsql}")
                plan_json = cur.fetchone()[0][0]
                exec_ms = round(float(plan_json.get("Execution Time", 0.0)), 3)
                plan_ms = round(float(plan_json.get("Planning Time", 0.0)), 3)
                root_node = plan_json.get("Plan", {})
                results[qname] = {
                    "stage": stage_label,
                    "planning_ms": plan_ms,
                    "execution_ms": exec_ms,
                    "root_node_type": root_node.get("Node Type"),
                    "shared_hit_blocks": root_node.get("Shared Hit Blocks", 0),
                    "shared_read_blocks": root_node.get("Shared Read Blocks", 0),
                }
                logger.info("[%s] %-34s | exec=%8.2f ms | node=%s", stage_label, qname, exec_ms, root_node.get("Node Type"))
    return results


def collect_storage_metrics(config: WarehouseConfig) -> dict[str, Any]:
    """Collect exact PostgreSQL database, heap, and index sizes for all 44 raw tables."""
    with get_connection(config, role="admin") as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT pg_database_size(current_database()), pg_size_pretty(pg_database_size(current_database()))")
            db_bytes, db_pretty = cur.fetchone()
            cur.execute(
                """
                SELECT c.relname AS table_name,
                       pg_relation_size(c.oid) AS table_bytes,
                       pg_indexes_size(c.oid) AS index_bytes,
                       pg_total_relation_size(c.oid) AS total_bytes,
                       pg_size_pretty(pg_total_relation_size(c.oid)) AS total_pretty
                FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = 'raw' AND c.relkind = 'r'
                ORDER BY pg_total_relation_size(c.oid) DESC
                """
            )
            tables = [
                {
                    "table_name": r[0],
                    "table_mib": round(r[1] / (1024 * 1024), 2),
                    "index_mib": round(r[2] / (1024 * 1024), 2),
                    "total_mib": round(r[3] / (1024 * 1024), 2),
                    "total_pretty": r[4],
                }
                for r in cur.fetchall()
            ]
    pd.DataFrame(tables).to_csv(config.phase2_reports_dir / "table_storage_sizes.csv", index=False)
    return {
        "database_size_bytes": int(db_bytes),
        "database_size_mib": round(int(db_bytes) / (1024 * 1024), 2),
        "database_size_pretty": db_pretty,
        "total_raw_heap_mib": round(sum(t["table_mib"] for t in tables), 2),
        "total_raw_index_mib": round(sum(t["index_mib"] for t in tables), 2),
        "tables": tables,
    }
