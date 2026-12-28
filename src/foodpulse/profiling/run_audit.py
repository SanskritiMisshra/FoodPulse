"""Phase 0.12 — Reproducible CLI entry point for the complete FoodPulse Phase 0 audit."""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import logging
import platform
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from .business_feasibility import (
    build_kpi_feasibility_matrix,
    evaluate_data_quality,
    run_cross_table_diagnostics,
)
from .column_profiler import run_column_profiling
from .config import AuditConfig, setup_logging
from .file_inspector import run_source_inventory
from .key_validator import run_key_validation
from .relationship_validator import run_relationship_validation
from .report_generator import (
    generate_proposed_warehouse_diagram,
    generate_source_erd,
    generate_source_to_target_mapping,
    generate_temporal_visualizations,
)
from .schema_parser import run_schema_analysis

logger = logging.getLogger("foodpulse.profiling.run_audit")

ALL_STEPS = ("inventory", "schema", "profile", "keys", "relationships", "quality", "visuals")


def _installed_package_versions() -> dict[str, str]:
    pkgs = [
        "pandas", "numpy", "scipy", "matplotlib", "seaborn",
        "openpyxl", "python-dateutil", "tabulate", "tqdm", "chardet", "pytest",
    ]
    versions: dict[str, str] = {}
    for p in pkgs:
        try:
            versions[p] = importlib.metadata.version(p)
        except importlib.metadata.PackageNotFoundError:
            versions[p] = "not-installed"
    return versions


def run_audit(
    config: AuditConfig,
    steps: tuple[str, ...] = ALL_STEPS,
) -> dict[str, Any]:
    """Execute the selected Phase 0 audit steps and record full reproducibility metadata."""
    config.ensure_output_dirs()
    started_at = datetime.now()
    status_by_step: dict[str, str] = {}
    errors: list[str] = []

    inventory_summary: dict[str, Any] | None = None
    schema_payload: dict[str, Any] | None = None
    profile_payload: dict[str, Any] | None = None
    key_results: list[dict[str, Any]] | None = None
    rel_results: list[dict[str, Any]] | None = None
    deep_diag: dict[str, Any] | None = None
    dq_payload: dict[str, Any] | None = None

    def _load_json_if_exists(path: Path) -> Any:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
        return None

    # Step 1: Inventory
    if "inventory" in steps:
        try:
            logger.info("=== STEP 1: SOURCE INVENTORY ===")
            inventory_summary = run_source_inventory(config)
            status_by_step["inventory"] = "SUCCESS"
        except Exception as exc:
            status_by_step["inventory"] = f"FAILED: {exc}"
            errors.append(f"inventory: {exc}")
            raise
    else:
        inventory_summary = _load_json_if_exists(config.exports_dir / "source_inventory_summary.json")

    csv_headers: dict[str, list[str]] | None = None
    if inventory_summary:
        csv_headers = {
            r["table_name"]: (r["header"].split("|") if r["header"] else [])
            for r in inventory_summary.get("records", [])
            if r["file_format"] == ".csv"
        }

    # Step 2: Schema
    if "schema" in steps:
        try:
            logger.info("=== STEP 2: SQL & DBML SCHEMA PARSING ===")
            schema_payload = run_schema_analysis(config, csv_headers=csv_headers)
            status_by_step["schema"] = "SUCCESS"
        except Exception as exc:
            status_by_step["schema"] = f"FAILED: {exc}"
            errors.append(f"schema: {exc}")
            raise
    else:
        schema_payload = _load_json_if_exists(config.reports_dir / "schema_inventory.json")

    # Step 3: Column Profiling
    if "profile" in steps:
        try:
            logger.info("=== STEP 3: COLUMN PROFILING & TEMPORAL COVERAGE ===")
            profile_payload = run_column_profiling(config, schema_payload, audit_timestamp=started_at)
            status_by_step["profile"] = "SUCCESS"
        except Exception as exc:
            status_by_step["profile"] = f"FAILED: {exc}"
            errors.append(f"profile: {exc}")
            raise
    else:
        cp = _load_json_if_exists(config.reports_dir / "column_profiles.json")
        if cp is not None:
            mc_path = config.reports_dir / "monthly_record_coverage.csv"
            dc_path = config.exports_dir / "daily_orders_coverage.csv"
            daily = {}
            if dc_path.exists():
                ddf = pd.read_csv(dc_path)
                daily = dict(zip(ddf["order_date"], ddf["order_count"]))
            profile_payload = {
                "profiles": cp,
                "monthly_coverage": pd.read_csv(mc_path).to_dict(orient="records") if mc_path.exists() else [],
                "daily_orders": daily,
            }

    # Step 4: Key & Duplicate Validation
    if "keys" in steps:
        try:
            logger.info("=== STEP 4: PRIMARY KEY & UNIQUE CONSTRAINT VALIDATION ===")
            key_results = run_key_validation(config, schema_payload)
            status_by_step["keys"] = "SUCCESS"
        except Exception as exc:
            status_by_step["keys"] = f"FAILED: {exc}"
            errors.append(f"keys: {exc}")
            raise
    else:
        key_results = _load_json_if_exists(config.exports_dir / "key_validation.json")

    # Step 5: Relationship Validation
    if "relationships" in steps:
        try:
            logger.info("=== STEP 5: FOREIGN KEY & RELATIONSHIP VALIDATION ===")
            rel_results = run_relationship_validation(config, schema_payload)
            status_by_step["relationships"] = "SUCCESS"
        except Exception as exc:
            status_by_step["relationships"] = f"FAILED: {exc}"
            errors.append(f"relationships: {exc}")
            raise
    else:
        rel_results = _load_json_if_exists(config.exports_dir / "relationship_validation.json")

    # Step 6: Cross-table Diagnostics, Data Quality & KPI Feasibility
    if "quality" in steps:
        try:
            logger.info("=== STEP 6: CROSS-TABLE DIAGNOSTICS, DATA QUALITY & KPI FEASIBILITY ===")
            deep_diag = run_cross_table_diagnostics(config)
            dq_payload = evaluate_data_quality(
                config=config,
                inventory_summary=inventory_summary,
                schema_payload=schema_payload,
                column_profiles=profile_payload["profiles"],
                key_results=key_results,
                rel_results=rel_results,
                deep_diag=deep_diag,
            )
            build_kpi_feasibility_matrix(config, deep_diag)
            generate_source_to_target_mapping(config)
            status_by_step["quality"] = "SUCCESS"
        except Exception as exc:
            status_by_step["quality"] = f"FAILED: {exc}"
            errors.append(f"quality: {exc}")
            raise

    # Step 7: Visual Diagrams & Charts
    if "visuals" in steps:
        try:
            logger.info("=== STEP 7: GENERATING VISUAL ERD, WAREHOUSE DIAGRAM & TEMPORAL CHARTS ===")
            row_counts = {
                r["table_name"]: r["row_count"]
                for r in (inventory_summary or {}).get("records", [])
                if r["file_format"] == ".csv" and r["row_count"] is not None
            }
            generate_source_erd(config, schema_payload, row_counts=row_counts)
            generate_proposed_warehouse_diagram(config)
            monthly_df = pd.read_csv(config.reports_dir / "monthly_record_coverage.csv")
            generate_temporal_visualizations(
                config=config,
                monthly_df=monthly_df,
                daily_orders=(profile_payload or {}).get("daily_orders", {}),
                column_profiles=(profile_payload or {}).get("profiles", []),
            )
            status_by_step["visuals"] = "SUCCESS"
        except Exception as exc:
            status_by_step["visuals"] = f"FAILED: {exc}"
            errors.append(f"visuals: {exc}")
            raise

    finished_at = datetime.now()
    metadata = {
        "audit_started_at": started_at.isoformat(timespec="seconds"),
        "audit_finished_at": finished_at.isoformat(timespec="seconds"),
        "duration_seconds": round((finished_at - started_at).total_seconds(), 2),
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "package_versions": _installed_package_versions(),
        "parameters": {
            "raw_dataset_dir": str(config.raw_dataset_dir),
            "reports_dir": str(config.reports_dir),
            "chunk_size": config.chunk_size,
            "steps_requested": list(steps),
        },
        "input_files": [
            {"filename": r["filename"], "size_bytes": r["size_bytes"], "row_count": r["row_count"]}
            for r in (inventory_summary or {}).get("records", [])
        ],
        "step_status": status_by_step,
        "errors": errors,
    }
    (config.exports_dir / "audit_run_metadata.json").write_text(
        json.dumps(metadata, indent=2), encoding="utf-8"
    )
    logger.info("Audit finished in %.2fs", metadata["duration_seconds"])
    return metadata


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the FoodPulse Phase 0 dataset audit.")
    parser.add_argument(
        "--steps",
        default=",".join(ALL_STEPS),
        help=f"Comma-separated subset of steps to run ({','.join(ALL_STEPS)})",
    )
    parser.add_argument("--chunk-size", type=int, default=200_000, help="CSV chunk size for streaming scans.")
    parser.add_argument("--data-dir", type=Path, default=None, help="Override extracted dataset directory.")
    parser.add_argument("--output-dir", type=Path, default=None, help="Override phase_0 reports directory.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    setup_logging()
    args = parse_args(argv)
    steps = tuple(s.strip() for s in args.steps.split(",") if s.strip())
    unknown = [s for s in steps if s not in ALL_STEPS]
    if unknown:
        raise ValueError(f"Unknown audit steps: {unknown}. Valid steps: {ALL_STEPS}")

    cfg = AuditConfig(
        raw_dataset_dir=args.data_dir,
        reports_dir=args.output_dir,
        chunk_size=args.chunk_size,
    )
    run_audit(cfg, steps=steps)
    return 0


if __name__ == "__main__":
    sys.exit(main())
