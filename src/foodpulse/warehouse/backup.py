"""Phase 2 Step 7: Custom-format pg_dump backup and verified restore drill on D: drive."""

from __future__ import annotations

import json
import logging
import os
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from psycopg import sql

from .config import WarehouseConfig
from .db import get_connection

logger = logging.getLogger("foodpulse.warehouse.backup")


def run_backup_and_restore_test(
    config: WarehouseConfig,
    test_db_name: str = "foodpulse_restore_test",
) -> dict[str, Any]:
    """Create a compressed pg_dump (-Fc) on D: and verify full restore into a scratch DB."""
    config.ensure_dirs()
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dump_path = config.backup_dir / f"foodpulse_phase2_{stamp}.dump"

    pg_dump = config.pg_bin_dir / "pg_dump.exe"
    pg_restore = config.pg_bin_dir / "pg_restore.exe"
    if not pg_dump.exists() or not pg_restore.exists():
        raise FileNotFoundError(f"pg_dump/pg_restore not found under {config.pg_bin_dir}")

    # Pass password strictly via child process environment (never CLI args or logs)
    env = os.environ.copy()
    env["PGPASSWORD"] = config.admin_password

    # 1. Run pg_dump -Fc -Z 6
    logger.info("Creating custom-format compressed backup at %s", dump_path)
    t0 = time.perf_counter()
    dump_cmd = [
        str(pg_dump),
        "-h", config.host,
        "-p", str(config.port),
        "-U", config.admin_user,
        "-d", config.database,
        "-Fc",
        "-Z", "6",
        "-f", str(dump_path),
    ]
    res_dump = subprocess.run(dump_cmd, env=env, capture_output=True, text=True, check=False)
    if res_dump.returncode != 0:
        raise RuntimeError(f"pg_dump failed (code {res_dump.returncode}): {res_dump.stderr.strip()}")
    dump_dur = round(time.perf_counter() - t0, 2)
    dump_bytes = dump_path.stat().st_size
    logger.info("Backup created: %.2f MiB in %.2fs", dump_bytes / (1024 * 1024), dump_dur)

    # 2. Create clean scratch test database for restore verification
    with get_connection(config, role="admin", dbname="postgres", autocommit=True) as admin_conn:
        with admin_conn.cursor() as cur:
            cur.execute(
                sql.SQL("DROP DATABASE IF EXISTS {};").format(sql.Identifier(test_db_name))
            )
            cur.execute(
                sql.SQL("CREATE DATABASE {} OWNER {};").format(
                    sql.Identifier(test_db_name), sql.Identifier(config.admin_user)
                )
            )

    # 3. Restore via pg_restore -j 4
    logger.info("Testing restore into scratch database '%s'...", test_db_name)
    t1 = time.perf_counter()
    restore_cmd = [
        str(pg_restore),
        "-h", config.host,
        "-p", str(config.port),
        "-U", config.admin_user,
        "-d", test_db_name,
        "-j", "4",
        "--no-owner",
        str(dump_path),
    ]
    res_rest = subprocess.run(restore_cmd, env=env, capture_output=True, text=True, check=False)
    restore_dur = round(time.perf_counter() - t1, 2)
    if res_rest.returncode != 0:
        raise RuntimeError(f"pg_restore failed (code {res_rest.returncode}): {res_rest.stderr.strip()}")

    # 4. Independently verify table count, total row count (14,486,962), and Net Merchandise Revenue in restored DB
    with get_connection(config, role="admin", dbname=test_db_name) as test_conn:
        with test_conn.cursor() as cur:
            cur.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_schema='raw' AND table_type='BASE TABLE' ORDER BY table_name"
            )
            restored_tables = [r[0] for r in cur.fetchall()]
            restored_total_rows = 0
            for t in restored_tables:
                cur.execute(sql.SQL("SELECT COUNT(*) FROM raw.{};").format(sql.Identifier(t)))
                restored_total_rows += int(cur.fetchone()[0])
            cur.execute(
                "SELECT COUNT(*), SUM(subtotal - coupon_discount), SUM(total_amount) FROM raw.orders WHERE status = 'completed'"
            )
            r_ord, r_net_merch, r_billed = cur.fetchone()

    # 5. Drop temporary scratch database to keep D: clean
    with get_connection(config, role="admin", dbname="postgres", autocommit=True) as admin_conn:
        with admin_conn.cursor() as cur:
            cur.execute(
                sql.SQL("DROP DATABASE IF EXISTS {};").format(sql.Identifier(test_db_name))
            )

    verified = (
        len(restored_tables) == 44
        and restored_total_rows == 14_486_962
        and int(r_ord) == 999_950
        and str(r_net_merch) == "1062487854.00"
        and str(r_billed) == "1147560246.47"
    )
    report = {
        "backup_file": str(dump_path),
        "backup_size_bytes": dump_bytes,
        "backup_size_mib": round(dump_bytes / (1024 * 1024), 2),
        "backup_duration_sec": dump_dur,
        "restore_test_db": test_db_name,
        "restore_duration_sec": restore_dur,
        "restored_table_count": len(restored_tables),
        "restored_total_rows": restored_total_rows,
        "restored_completed_orders": int(r_ord),
        "restored_net_merchandise_revenue_bdt": str(r_net_merch),
        "restored_gross_billed_bdt": str(r_billed),
        "scratch_db_cleaned_up": True,
        "restore_verification_passed": verified,
    }
    (config.phase2_reports_dir / "backup_restore_report.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    if not verified:
        raise AssertionError(f"Restore verification failed: {report}")
    logger.info("Backup & restore test PASSED (44 tables, 14,486,962 rows, exact financials verified).")
    return report
