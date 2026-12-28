"""Reproducible CLI entry point for Phase 2 PostgreSQL schema setup, bulk COPY, indexing, validation, and backup."""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path
from typing import Any

from .backup import run_backup_and_restore_test
from .benchmark import collect_storage_metrics, run_query_benchmarks
from .config import WarehouseConfig, setup_logging
from .db import get_connection
from .ddl_generator import generate_raw_ddl_files
from .loader import load_raw_tables
from .validator import run_database_validation

logger = logging.getLogger("foodpulse.warehouse.run_phase2")
ALL_STEPS = ("ddl", "load", "bench_pre", "constraints", "bench_post", "validate", "backup")


def _execute_sql_file(config: WarehouseConfig, sql_path: Path, role: str = "admin") -> float:
    t0 = time.perf_counter()
    sql_text = sql_path.read_text(encoding="utf-8")
    with get_connection(config, role=role, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute(sql_text)
    dur = round(time.perf_counter() - t0, 3)
    logger.info("Executed %s in %.2fs", sql_path.name, dur)
    return dur


def run_phase2(
    config: WarehouseConfig,
    steps: tuple[str, ...] = ALL_STEPS,
    tables: list[str] | None = None,
) -> dict[str, Any]:
    config.ensure_dirs()
    out: dict[str, Any] = {"steps": list(steps), "connection": config.safe_connection_summary("admin")}

    if "ddl" in steps:
        f1, f2, ddl_summary = generate_raw_ddl_files(config)
        _execute_sql_file(config, config.sql_dir / "00_create_schemas_and_audit.sql", role="admin")
        _execute_sql_file(config, f1, role="admin")
        out["ddl_summary"] = ddl_summary

    if "load" in steps:
        out["import"] = load_raw_tables(config, tables=tables, truncate_first=True, role="admin")

    perf_path = config.phase2_reports_dir / "performance_benchmark.json"
    perf: dict[str, Any] = json.loads(perf_path.read_text(encoding="utf-8")) if perf_path.exists() else {}

    if "bench_pre" in steps:
        perf["pre_index_benchmarks"] = run_query_benchmarks(config, stage_label="pre_index")
        perf["pre_index_storage"] = collect_storage_metrics(config)
        perf_path.write_text(json.dumps(perf, indent=2), encoding="utf-8")

    if "constraints" in steps:
        con_dur = _execute_sql_file(config, config.sql_dir / "02_add_raw_constraints_and_indexes.sql", role="admin")
        perf["constraints_and_indexes_duration_sec"] = con_dur
        perf_path.write_text(json.dumps(perf, indent=2), encoding="utf-8")

    if "bench_post" in steps:
        perf["post_index_benchmarks"] = run_query_benchmarks(config, stage_label="post_index")
        perf["post_index_storage"] = collect_storage_metrics(config)
        perf_path.write_text(json.dumps(perf, indent=2), encoding="utf-8")

    if "validate" in steps:
        out["validation"] = run_database_validation(config)

    if "backup" in steps:
        out["backup"] = run_backup_and_restore_test(config)

    return out


def main(argv: list[str] | None = None) -> int:
    setup_logging()
    parser = argparse.ArgumentParser(description="Run FoodPulse Phase 2 PostgreSQL Foundation pipeline.")
    parser.add_argument("--steps", default=",".join(ALL_STEPS), help=f"Comma-separated steps: {','.join(ALL_STEPS)}")
    parser.add_argument("--tables", default="", help="Optional comma-separated table subset for partial recovery.")
    args = parser.parse_args(argv)
    steps = tuple(s.strip() for s in args.steps.split(",") if s.strip())
    tables = [t.strip() for t in args.tables.split(",") if t.strip()] or None
    cfg = WarehouseConfig.from_env()
    res = run_phase2(cfg, steps=steps, tables=tables)
    logger.info("Phase 2 completed successfully: %s", json.dumps({k: v for k, v in res.items() if k not in ("import", "validation")}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
