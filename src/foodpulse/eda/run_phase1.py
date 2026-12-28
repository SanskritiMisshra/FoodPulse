"""Reproducible CLI entry point for Phase 1 Exploratory Data Analysis & Excel Business Analysis."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any

from .charts import generate_phase1_charts
from .config import Phase1Config, setup_logging
from .excel_builder import build_phase1_excel_workbook
from .extracts import build_phase1_extracts

logger = logging.getLogger("foodpulse.eda.run_phase1")
ALL_STEPS = ("extracts", "charts", "excel")


def run_phase1(config: Phase1Config, steps: tuple[str, ...] = ALL_STEPS) -> dict[str, Any]:
    """Execute Phase 1 EDA extracts, business charts, and Excel validation workbook."""
    config.ensure_output_dirs()
    metrics: dict[str, Any] | None = None
    chart_paths: list[str] = []
    excel_path: str | None = None

    if "extracts" in steps:
        metrics = build_phase1_extracts(config)
    else:
        mpath = config.reports_dir / "phase_1_reconciliation_metrics.json"
        if mpath.exists():
            metrics = json.loads(mpath.read_text(encoding="utf-8"))

    if "charts" in steps:
        chart_paths = [str(p) for p in generate_phase1_charts(config, metrics=metrics)]

    if "excel" in steps:
        excel_path = str(build_phase1_excel_workbook(config, metrics=metrics))

    return {
        "steps_run": list(steps),
        "metrics_path": str(config.reports_dir / "phase_1_reconciliation_metrics.json"),
        "charts_generated": chart_paths,
        "excel_workbook": excel_path,
        "completed_orders": metrics.get("completed_orders") if metrics else None,
        "completed_net_merchandise_revenue_bdt": metrics.get("completed_net_merchandise_revenue_bdt") if metrics else None,
        "completed_gross_billed_bdt": metrics.get("completed_gross_billed_bdt") if metrics else None,
    }


def main(argv: list[str] | None = None) -> int:
    setup_logging()
    parser = argparse.ArgumentParser(description="Run FoodPulse Phase 1 EDA and Excel workbook builder.")
    parser.add_argument("--steps", default=",".join(ALL_STEPS), help="Comma-separated steps (extracts,charts,excel).")
    parser.add_argument("--chunk-size", type=int, default=250_000)
    args = parser.parse_args(argv)
    steps = tuple(s.strip() for s in args.steps.split(",") if s.strip())
    cfg = Phase1Config(chunk_size=args.chunk_size)
    out = run_phase1(cfg, steps=steps)
    logger.info("Phase 1 pipeline completed: %s", json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
