"""Configuration, path resolution, and Phase 0 reconciliation benchmarks for Phase 1 EDA."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from pathlib import Path


def _default_project_root() -> Path:
    env_root = os.environ.get("FOODPULSE_ROOT")
    if env_root:
        return Path(env_root).resolve()
    return Path(__file__).resolve().parents[3]


# Phase 0 verified reconciliation benchmarks (from FINANCIAL_METRIC_RECONCILIATION.md)
PHASE_0_BENCHMARKS: dict[str, float | int] = {
    "total_orders": 1_000_000,
    "completed_orders": 999_950,
    "cancelled_orders": 10,
    "in_flight_orders": 40,
    "order_items_rows": 2_498_660,
    "completed_gross_item_value_bdt": 1_141_327_650.00,
    "completed_item_discounts_bdt": 52_373_730.00,
    "completed_order_subtotal_bdt": 1_088_953_920.00,
    "completed_coupon_discounts_bdt": 26_466_066.00,
    "completed_net_merchandise_revenue_bdt": 1_062_487_854.00,
    "completed_delivery_fees_bdt": 31_948_000.00,
    "completed_net_operating_revenue_bdt": 1_094_435_854.00,
    "completed_vat_tax_bdt": 53_124_392.47,
    "completed_gross_billed_bdt": 1_147_560_246.47,
    "all_orders_gross_billed_bdt": 1_147_618_023.60,
    "processed_refunds_bdt": 12_653.00,
    "total_customers": 5_000,
    "total_reviews": 748_743,
}

COMPLETE_ORDER_MONTHS: frozenset[str] = frozenset({"2026-02", "2026-03", "2026-04", "2026-05"})


@dataclass(slots=True)
class Phase1Config:
    """Centralized, non-hardcoded paths and execution parameters for Phase 1."""

    project_root: Path = field(default_factory=_default_project_root)
    raw_dataset_dir: Path | None = None
    phase0_reports_dir: Path | None = None
    reports_dir: Path | None = None
    excel_path: Path | None = None
    docs_dir: Path | None = None
    chunk_size: int = 250_000
    verify_phase0_benchmarks: bool = True

    def __post_init__(self) -> None:
        self.project_root = Path(self.project_root).resolve()
        self.raw_dataset_dir = (
            Path(self.raw_dataset_dir).resolve()
            if self.raw_dataset_dir
            else self.project_root / "data" / "raw" / "extracted" / "dataset"
        )
        self.phase0_reports_dir = (
            Path(self.phase0_reports_dir).resolve()
            if self.phase0_reports_dir
            else self.project_root / "reports" / "phase_0"
        )
        self.reports_dir = (
            Path(self.reports_dir).resolve()
            if self.reports_dir
            else self.project_root / "reports" / "phase_1"
        )
        self.excel_path = (
            Path(self.excel_path).resolve()
            if self.excel_path
            else self.project_root / "excel" / "FoodPulse_Data_Profiling.xlsx"
        )
        self.docs_dir = (
            Path(self.docs_dir).resolve()
            if self.docs_dir
            else self.project_root / "docs"
        )

    @property
    def extracts_dir(self) -> Path:
        return self.reports_dir / "extracts"

    @property
    def figures_dir(self) -> Path:
        return self.reports_dir / "figures"

    def ensure_output_dirs(self) -> None:
        for path in (
            self.reports_dir,
            self.extracts_dir,
            self.figures_dir,
            self.excel_path.parent,
            self.docs_dir,
        ):
            path.mkdir(parents=True, exist_ok=True)


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    logger = logging.getLogger("foodpulse.eda")
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter(
                fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S",
            )
        )
        logger.addHandler(handler)
    logger.setLevel(level)
    return logger
