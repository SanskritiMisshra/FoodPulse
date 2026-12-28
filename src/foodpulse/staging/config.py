"""Configuration, disk-space safety guard, and Phase 2 financial benchmarks for Phase 3."""

from __future__ import annotations

import logging
import shutil
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from foodpulse.warehouse.config import WarehouseConfig

# 17 core Phase-1 analytical source tables in strict parent -> child load order
STAGING_TABLE_ORDER: tuple[tuple[str, str], ...] = (
    ("branches", "stg_branches"),
    ("holidays", "stg_holidays"),
    ("categories", "stg_categories"),
    ("products", "stg_products"),
    ("delivery_zones", "stg_delivery_zones"),
    ("coupons", "stg_coupons"),
    ("customers", "stg_customers"),
    ("customer_addresses", "stg_customer_addresses"),
    ("users", "stg_users"),
    ("delivery_personnel", "stg_delivery_personnel"),
    ("orders", "stg_orders"),
    ("order_items", "stg_order_items"),
    ("payments", "stg_payments"),
    ("refunds", "stg_refunds"),
    ("coupon_redemptions", "stg_coupon_redemptions"),
    ("deliveries", "stg_deliveries"),
    ("reviews", "stg_reviews"),
)

# Exact Phase 0 / Phase 1 / Phase 2 verified NUMERIC financial benchmarks (BDT)
PHASE_2_FINANCIAL_BENCHMARKS: dict[str, Decimal | int] = {
    "all_orders_count": 1_000_000,
    "completed_orders_count": 999_950,
    "incomplete_in_flight_orders_count": 40,
    "cancelled_orders_count": 10,
    "completed_gross_item_value_bdt": Decimal("1141327650.00"),
    "completed_item_discounts_bdt": Decimal("52373730.00"),
    "all_item_discounts_bdt": Decimal("52376310.00"),
    "completed_order_subtotal_bdt": Decimal("1088953920.00"),
    "completed_coupon_discounts_bdt": Decimal("26466066.00"),
    "all_coupon_discounts_bdt": Decimal("26467393.50"),
    "completed_net_merchandise_revenue_bdt": Decimal("1062487854.00"),
    "completed_delivery_fees_bdt": Decimal("31948000.00"),
    "completed_net_operating_revenue_bdt": Decimal("1094435854.00"),
    "completed_vat_bdt": Decimal("53124392.47"),
    "completed_gross_billed_bdt": Decimal("1147560246.47"),
    "all_orders_gross_billed_bdt": Decimal("1147618023.60"),
    "paid_payments_bdt": Decimal("1147560246.47"),
    "pending_payments_bdt": Decimal("45124.13"),
    "refunded_payments_bdt": Decimal("12653.00"),
    "processed_refunds_bdt": Decimal("12653.00"),
}


class DiskSpaceGuardError(RuntimeError):
    """Raised when free disk space on C: or D: falls below the configured safety threshold."""


@dataclass(slots=True)
class DiskSpaceSnapshot:
    c_free_gib: float
    d_free_gib: float
    c_free_bytes: int
    d_free_bytes: int


def get_disk_space_snapshot() -> DiskSpaceSnapshot:
    c_usage = shutil.disk_usage("C:\\")
    d_usage = shutil.disk_usage("D:\\")
    return DiskSpaceSnapshot(
        c_free_gib=round(c_usage.free / (1024**3), 3),
        d_free_gib=round(d_usage.free / (1024**3), 3),
        c_free_bytes=c_usage.free,
        d_free_bytes=d_usage.free,
    )


def check_disk_space_guard(
    min_c_gib: float = 8.0,
    min_d_gib: float = 10.0,
    stage: str = "runtime",
) -> DiskSpaceSnapshot:
    """Verify safe C: and D: headroom; stop safely before performing large work if breached."""
    snap = get_disk_space_snapshot()
    if snap.c_free_gib < min_c_gib:
        raise DiskSpaceGuardError(
            f"SAFETY STOP at stage '{stage}': C: free space ({snap.c_free_gib:.3f} GiB) "
            f"dropped below required floor ({min_c_gib:.2f} GiB)."
        )
    if snap.d_free_gib < min_d_gib:
        raise DiskSpaceGuardError(
            f"SAFETY STOP at stage '{stage}': D: free space ({snap.d_free_gib:.3f} GiB) "
            f"dropped below required floor ({min_d_gib:.2f} GiB)."
        )
    return snap


@dataclass(slots=True)
class StagingConfig:
    """Execution parameters for Phase 3 staging transformations and DQ validation."""

    warehouse: WarehouseConfig = field(default_factory=WarehouseConfig.from_env)
    raw_schema: str = "raw"
    staging_schema: str = "staging"
    audit_schema: str = "audit"
    min_c_free_gib: float = 8.0
    min_d_free_gib: float = 10.0
    work_mem_mb: int = 128

    @property
    def reports_dir(self) -> Path:
        return self.warehouse.project_root / "reports" / "phase_3"

    @property
    def ddl_path(self) -> Path:
        return self.warehouse.sql_dir / "04_create_staging_schema.sql"

    def ensure_dirs(self) -> None:
        self.reports_dir.mkdir(parents=True, exist_ok=True)


def setup_staging_logging(level: int = logging.INFO) -> logging.Logger:
    logger = logging.getLogger("foodpulse.staging")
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
