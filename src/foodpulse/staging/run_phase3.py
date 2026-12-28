"""Reproducible CLI entry point for FoodPulse Phase 3 (raw -> staging -> validation)."""

from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from .config import StagingConfig, check_disk_space_guard, setup_staging_logging
from .dq_validator import StagingValidationReport, validate_staging_layer
from .pipeline import BatchRunResult, StagingPipeline


def _write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def export_phase3_artifacts(
    config: StagingConfig,
    batch_result: BatchRunResult,
    validation_report: StagingValidationReport,
) -> dict[str, str]:
    """Write machine-readable Phase 3 CSV/JSON evidence under reports/phase_3/."""
    config.ensure_dirs()
    out_dir = config.reports_dir

    reconcil_csv = out_dir / "staging_row_reconciliation.csv"
    dq_csv = out_dir / "staging_dq_results.csv"
    fin_csv = out_dir / "staging_financial_reconciliation.csv"
    rej_csv = out_dir / "staging_rejected_summary.csv"
    summary_json = out_dir / "phase_3_summary.json"

    _write_csv(reconcil_csv, validation_report.row_reconciliation)
    _write_csv(dq_csv, [asdict(c) for c in validation_report.dq_checks])
    _write_csv(fin_csv, [asdict(f) for f in validation_report.financial_checks])
    _write_csv(rej_csv, validation_report.rejection_summary)

    payload = {
        "executed_at_utc": datetime.now(timezone.utc).isoformat(),
        "batch": asdict(batch_result),
        "validation": {
            "batch_id": validation_report.batch_id,
            "all_hard_gates_passed": validation_report.all_hard_gates_passed,
            "raw_table_count": validation_report.raw_table_count,
            "raw_total_rows": validation_report.raw_total_rows,
            "raw_immutable_ok": validation_report.raw_immutable_ok,
            "bi_role_blocked_from_staging": validation_report.bi_role_blocked_from_staging,
            "staging_pii_columns_found": validation_report.staging_pii_columns_found,
            "c_free_gib": validation_report.c_free_gib,
            "d_free_gib": validation_report.d_free_gib,
            "hard_gate_count": sum(1 for c in validation_report.dq_checks if c.rule_type == "HARD_GATE"),
            "hard_gates_passed": sum(
                1 for c in validation_report.dq_checks if c.rule_type == "HARD_GATE" and c.status == "PASS"
            ),
            "documented_anomalies_flagged": sum(
                1 for c in validation_report.dq_checks if c.rule_type == "DOCUMENTED_ANOMALY"
            ),
            "financial_checks_passed": sum(1 for f in validation_report.financial_checks if f.passed),
            "financial_checks_total": len(validation_report.financial_checks),
            "rejection_summary": validation_report.rejection_summary,
        },
    }
    summary_json.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    return {
        "reconciliation_csv": str(reconcil_csv),
        "dq_results_csv": str(dq_csv),
        "financial_csv": str(fin_csv),
        "rejected_summary_csv": str(rej_csv),
        "summary_json": str(summary_json),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="FoodPulse Phase 3: raw -> staging -> validation")
    parser.add_argument("--apply-ddl", action="store_true", help="Apply sql/04_create_staging_schema.sql first")
    parser.add_argument("--tables", nargs="*", default=None, help="Optional subset of source table names to stage")
    parser.add_argument("--resume-batch", type=int, default=None, help="Resume a partially failed staging batch_id")
    parser.add_argument("--skip-validation", action="store_true", help="Skip DQ & financial validation step")
    parser.add_argument("--notes", type=str, default="Phase 3 full staging run", help="Batch audit notes")
    args = parser.parse_args(argv)

    logger = setup_staging_logging()
    cfg = StagingConfig()

    disk = check_disk_space_guard(
        min_c_gib=cfg.min_c_free_gib,
        min_d_gib=cfg.min_d_free_gib,
        stage="cli_start",
    )
    logger.info("Disk guard OK: C:=%.3f GiB free, D:=%.3f GiB free", disk.c_free_gib, disk.d_free_gib)

    pipeline = StagingPipeline(cfg)
    if args.apply_ddl:
        pipeline.apply_ddl(role="admin")

    batch_res = pipeline.run(
        tables=args.tables,
        resume_batch_id=args.resume_batch,
        role="etl",
        notes=args.notes,
    )
    logger.info(
        "Batch %d %s | %d/%d tables | raw=%s | staged=%s | hard_rej=%d | soft_flag=%s | %.2fs",
        batch_res.batch_id,
        batch_res.status,
        batch_res.tables_completed,
        batch_res.tables_planned,
        f"{batch_res.total_raw_rows:,}",
        f"{batch_res.total_staged_rows:,}",
        batch_res.total_hard_rejected,
        f"{batch_res.total_soft_flagged:,}",
        batch_res.duration_sec,
    )

    if not args.skip_validation:
        val_rep = validate_staging_layer(batch_id=batch_res.batch_id, config=cfg, persist_to_audit=True)
        artifacts = export_phase3_artifacts(cfg, batch_res, val_rep)
        logger.info(
            "Validation complete | all_hard_gates_passed=%s | fin=%d/%d | raw_immutable=%s | bi_blocked=%s | C:=%.3f GiB",
            val_rep.all_hard_gates_passed,
            sum(1 for f in val_rep.financial_checks if f.passed),
            len(val_rep.financial_checks),
            val_rep.raw_immutable_ok,
            val_rep.bi_role_blocked_from_staging,
            val_rep.c_free_gib,
        )
        logger.info("Exported Phase 3 reports: %s", artifacts["summary_json"])
        if not val_rep.all_hard_gates_passed:
            return 2

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
