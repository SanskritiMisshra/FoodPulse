"""Reproducible CLI entry point for FoodPulse Phase 4 (`staging -> analytics`)."""

from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from foodpulse.warehouse.analytics_builder import AnalyticsBuildResult, AnalyticsBuilder
from foodpulse.warehouse.analytics_validator import AnalyticsValidationReport, validate_analytics_layer
from foodpulse.warehouse.config import WarehouseConfig, setup_logging


def _write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def export_phase4_reports(
    config: WarehouseConfig,
    build_res: AnalyticsBuildResult,
    val_rep: AnalyticsValidationReport,
) -> dict[str, str]:
    out_dir = config.project_root / "reports" / "phase_4"
    out_dir.mkdir(parents=True, exist_ok=True)

    row_csv = out_dir / "analytics_row_reconciliation.csv"
    fin_csv = out_dir / "analytics_financial_reconciliation.csv"
    val_csv = out_dir / "analytics_validation_results.csv"
    summary_json = out_dir / "phase_4_summary.json"

    _write_csv(row_csv, val_rep.row_reconciliation)
    _write_csv(fin_csv, val_rep.financial_reconciliation)
    _write_csv(val_csv, [asdict(c) for c in val_rep.checks])

    payload = {
        "executed_at_utc": datetime.now(timezone.utc).isoformat(),
        "build": asdict(build_res),
        "validation": {
            "batch_id": val_rep.batch_id,
            "all_passed": val_rep.all_passed,
            "checks_passed": sum(1 for c in val_rep.checks if c.passed),
            "checks_total": len(val_rep.checks),
            "financial_passed": sum(1 for f in val_rep.financial_reconciliation if f["passed"]),
            "financial_total": len(val_rep.financial_reconciliation),
            "bi_accessible_objects": val_rep.bi_accessible_objects,
            "bi_total_analytics_objects": val_rep.bi_total_analytics_objects,
            "bi_blocked_non_analytics": val_rep.bi_blocked_non_analytics,
            "raw_immutable_ok": val_rep.raw_immutable_ok,
            "staging_immutable_ok": val_rep.staging_immutable_ok,
            "c_free_gib": val_rep.c_free_gib,
            "d_free_gib": val_rep.d_free_gib,
        },
    }
    summary_json.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    return {
        "row_reconciliation_csv": str(row_csv),
        "financial_reconciliation_csv": str(fin_csv),
        "validation_results_csv": str(val_csv),
        "summary_json": str(summary_json),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="FoodPulse Phase 4: staging -> analytics Star Schema")
    parser.add_argument("--skip-ddl", action="store_true", help="Skip 06_create_analytics_schema.sql")
    parser.add_argument("--notes", type=str, default="Phase 4 full analytics build", help="Batch audit notes")
    args = parser.parse_args(argv)

    logger = setup_logging()
    cfg = WarehouseConfig.from_env()
    builder = AnalyticsBuilder(cfg)

    build_res = builder.build(apply_ddl=not args.skip_ddl, notes=args.notes)
    logger.info(
        "Analytics Batch %d %s | dims=%d (%s rows) | facts=%d (%s rows) | views=%d | %.2fs",
        build_res.batch_id,
        build_res.status,
        build_res.dimensions_loaded,
        f"{build_res.total_dimension_rows:,}",
        build_res.facts_loaded,
        f"{build_res.total_fact_rows:,}",
        build_res.views_created,
        build_res.duration_sec,
    )

    val_rep = validate_analytics_layer(batch_id=build_res.batch_id, config=cfg, persist_to_audit=True)
    artifacts = export_phase4_reports(cfg, build_res, val_rep)
    logger.info(
        "Validation all_passed=%s | checks=%d/%d | fin=%d/%d | bi=%d/%d | C:=%.3f GiB",
        val_rep.all_passed,
        sum(1 for c in val_rep.checks if c.passed),
        len(val_rep.checks),
        sum(1 for f in val_rep.financial_reconciliation if f["passed"]),
        len(val_rep.financial_reconciliation),
        val_rep.bi_accessible_objects,
        val_rep.bi_total_analytics_objects,
        val_rep.c_free_gib,
    )
    logger.info("Exported Phase 4 reports: %s", artifacts["summary_json"])
    return 0 if val_rep.all_passed else 2


if __name__ == "__main__":
    raise SystemExit(main())
