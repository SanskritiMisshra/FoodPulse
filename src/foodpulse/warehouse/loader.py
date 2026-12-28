"""Phase 2 Step 4: Streaming psycopg COPY bulk loader with audit logging and idempotent recovery."""

from __future__ import annotations

import csv
import json
import logging
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
import psycopg
from psycopg import sql

from .config import WarehouseConfig
from .db import get_connection

logger = logging.getLogger("foodpulse.warehouse.loader")

# Parent-first topological order of all 44 source tables (safe even when FKs exist)
ORDERED_TABLES: tuple[str, ...] = (
    "branches",
    "categories",
    "ingredients",
    "suppliers",
    "delivery_zones",
    "promotions",
    "coupons",
    "settings",
    "operating_hours",
    "holidays",
    "products",
    "product_images",
    "product_ingredients",
    "product_promotions",
    "users",
    "dining_tables",
    "delivery_personnel",
    "customers",
    "customer_addresses",
    "otp_verifications",
    "password_resets",
    "auth_tokens",
    "favorites",
    "referrals",
    "carts",
    "cart_items",
    "banners",
    "activity_logs",
    "purchase_orders",
    "purchase_order_items",
    "stock_movements",
    "orders",
    "order_items",
    "order_status_history",
    "coupon_redemptions",
    "payments",
    "refunds",
    "deliveries",
    "delivery_tracking",
    "reviews",
    "loyalty_transactions",
    "support_tickets",
    "ticket_messages",
    "notifications",
)


def _read_csv_header(csv_path: Path) -> list[str]:
    with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.reader(fh)
        return next(reader)


def _expected_row_counts(config: WarehouseConfig) -> dict[str, int]:
    inv_path = config.phase0_reports_dir / "source_inventory.csv"
    if not inv_path.exists():
        return {}
    df = pd.read_csv(inv_path)
    df = df[df["file_format"] == ".csv"]
    return {str(r["table_name"]): int(r["row_count"]) for _, r in df.iterrows()}


def _start_batch(conn: psycopg.Connection, notes: str) -> int:
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO audit.etl_load_batches (phase, status, notes) VALUES ('phase_2_raw_load', 'RUNNING', %s) RETURNING batch_id",
            (notes,),
        )
        batch_id = int(cur.fetchone()[0])
    conn.commit()
    return batch_id


def _finish_batch(
    conn: psycopg.Connection,
    batch_id: int,
    table_count: int,
    total_rows: int,
    duration_sec: float,
    status: str,
) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE audit.etl_load_batches
               SET finished_at = CURRENT_TIMESTAMP,
                   table_count = %s,
                   total_rows  = %s,
                   duration_sec = %s,
                   status      = %s
             WHERE batch_id = %s
            """,
            (table_count, total_rows, round(duration_sec, 3), status, batch_id),
        )
    conn.commit()


def load_single_table(
    conn: psycopg.Connection,
    config: WarehouseConfig,
    batch_id: int,
    table_name: str,
    expected_rows: int | None,
    truncate_first: bool = True,
) -> dict[str, Any]:
    """Stream one immutable CSV into raw.<table> using PostgreSQL COPY with 4 MiB chunks."""
    csv_path = config.raw_dataset_dir / f"{table_name}.csv"
    if not csv_path.exists():
        raise FileNotFoundError(f"Source CSV not found: {csv_path}")

    source_bytes = csv_path.stat().st_size
    header_cols = _read_csv_header(csv_path)
    t0 = time.perf_counter()

    try:
        with conn.cursor() as cur:
            # Optimize bulk COPY inside transaction without touching global durability
            cur.execute("SET LOCAL synchronous_commit = off;")
            if truncate_first:
                cur.execute(
                    sql.SQL("TRUNCATE TABLE raw.{} CASCADE;").format(sql.Identifier(table_name))
                )
            # Populate _batch_id via DEFAULT during COPY — zero post-load UPDATE MVCC bloat!
            cur.execute(
                sql.SQL("ALTER TABLE raw.{} ALTER COLUMN _batch_id SET DEFAULT {};").format(
                    sql.Identifier(table_name), sql.Literal(batch_id)
                )
            )
            col_sql = sql.SQL(", ").join(sql.Identifier(c) for c in header_cols)
            copy_stmt = sql.SQL(
                "COPY raw.{} ({}) FROM STDIN WITH (FORMAT csv, HEADER true, NULL '', ENCODING 'UTF8')"
            ).format(sql.Identifier(table_name), col_sql)

            with cur.copy(copy_stmt) as copy:
                with csv_path.open("rb") as fh:
                    while True:
                        buf = fh.read(config.copy_chunk_bytes)
                        if not buf:
                            break
                        copy.write(buf)

            cur.execute(sql.SQL("SELECT COUNT(*) FROM raw.{};").format(sql.Identifier(table_name)))
            loaded_rows = int(cur.fetchone()[0])

        duration = time.perf_counter() - t0
        rps = round(loaded_rows / duration, 2) if duration > 0 else 0.0
        row_match = (expected_rows is None) or (loaded_rows == expected_rows)
        status = "SUCCESS" if row_match else "ROW_MISMATCH"
        err_msg = None if row_match else f"Expected {expected_rows:,} rows, loaded {loaded_rows:,}"

        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO audit.etl_load_table_logs
                    (batch_id, table_name, source_file, source_bytes, expected_rows, loaded_rows, duration_sec, rows_per_sec, status, error_message)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    batch_id,
                    table_name,
                    csv_path.name,
                    source_bytes,
                    expected_rows,
                    loaded_rows,
                    round(duration, 3),
                    rps,
                    status,
                    err_msg,
                ),
            )
        conn.commit()
        logger.info(
            "Loaded raw.%-24s | %10s rows | %7.2f MiB | %6.2fs | %10.0f rows/s | %s",
            table_name,
            f"{loaded_rows:,}",
            source_bytes / (1024 * 1024),
            duration,
            rps,
            status,
        )
        return {
            "batch_id": batch_id,
            "table_name": table_name,
            "source_file": csv_path.name,
            "source_bytes": source_bytes,
            "expected_rows": expected_rows,
            "loaded_rows": loaded_rows,
            "duration_sec": round(duration, 3),
            "rows_per_sec": rps,
            "status": status,
            "error_message": err_msg,
        }
    except Exception as exc:
        conn.rollback()
        duration = time.perf_counter() - t0
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO audit.etl_load_table_logs
                    (batch_id, table_name, source_file, source_bytes, expected_rows, loaded_rows, duration_sec, rows_per_sec, status, error_message)
                VALUES (%s, %s, %s, %s, %s, 0, %s, 0, 'FAILED', %s)
                """,
                (batch_id, table_name, csv_path.name, source_bytes, expected_rows, round(duration, 3), str(exc)),
            )
        conn.commit()
        logger.error("FAILED loading raw.%s: %s", table_name, exc)
        raise


def load_raw_tables(
    config: WarehouseConfig,
    tables: list[str] | None = None,
    truncate_first: bool = True,
    role: str = "admin",
) -> dict[str, Any]:
    """Load all 44 (or selected subset for partial recovery) raw CSVs via streaming COPY."""
    target_tables = list(ORDERED_TABLES) if not tables else tables
    expected_map = _expected_row_counts(config)
    config.ensure_dirs()

    overall_start = time.perf_counter()
    results: list[dict[str, Any]] = []

    with get_connection(config, role=role) as conn:
        notes = f"tables={len(target_tables)}, truncate={truncate_first}, chunk_bytes={config.copy_chunk_bytes}"
        batch_id = _start_batch(conn, notes=notes)

        # For full idempotent reload when FKs exist, truncate all 44 tables together in one atomic step
        if truncate_first and len(target_tables) == len(ORDERED_TABLES):
            with conn.cursor() as cur:
                tbl_list = sql.SQL(", ").join(
                    sql.SQL("raw.{}").format(sql.Identifier(t)) for t in reversed(target_tables)
                )
                cur.execute(sql.SQL("TRUNCATE TABLE {} CASCADE;").format(tbl_list))
            conn.commit()
            per_table_truncate = False
        else:
            per_table_truncate = truncate_first

        try:
            for idx, tname in enumerate(target_tables, 1):
                logger.info("[%2d/%2d] Starting COPY for raw.%s", idx, len(target_tables), tname)
                rec = load_single_table(
                    conn=conn,
                    config=config,
                    batch_id=batch_id,
                    table_name=tname,
                    expected_rows=expected_map.get(tname),
                    truncate_first=per_table_truncate,
                )
                results.append(rec)
            total_dur = time.perf_counter() - overall_start
            total_rows = sum(r["loaded_rows"] for r in results)
            all_ok = all(r["status"] == "SUCCESS" for r in results)
            _finish_batch(conn, batch_id, len(results), total_rows, total_dur, "SUCCESS" if all_ok else "COMPLETED_WITH_WARNINGS")
        except Exception:
            total_dur = time.perf_counter() - overall_start
            total_rows = sum(r["loaded_rows"] for r in results)
            _finish_batch(conn, batch_id, len(results), total_rows, total_dur, "FAILED")
            raise

    payload = {
        "batch_id": batch_id,
        "completed_at": datetime.now().isoformat(timespec="seconds"),
        "tables_loaded": len(results),
        "total_rows_loaded": sum(r["loaded_rows"] for r in results),
        "total_duration_sec": round(time.perf_counter() - overall_start, 3),
        "overall_rows_per_sec": round(
            sum(r["loaded_rows"] for r in results) / max(time.perf_counter() - overall_start, 0.001), 2
        ),
        "all_row_counts_matched": all(r["status"] == "SUCCESS" for r in results),
        "tables": results,
    }
    (config.phase2_reports_dir / "import_report.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    pd.DataFrame(results).to_csv(config.phase2_reports_dir / "import_report.csv", index=False)
    return payload
