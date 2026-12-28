"""Configuration, path resolution, PII detection rules, and logging setup."""

from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Pattern


def _default_project_root() -> Path:
    env_root = os.environ.get("FOODPULSE_ROOT")
    if env_root:
        return Path(env_root).resolve()
    # src/foodpulse/profiling/config.py -> parents[3] is project root
    return Path(__file__).resolve().parents[3]


PII_COLUMN_PATTERNS: tuple[Pattern[str], ...] = (
    re.compile(r"(^|_)email($|_)", re.IGNORECASE),
    re.compile(r"(^|_)phone($|_)", re.IGNORECASE),
    re.compile(r"password", re.IGNORECASE),
    re.compile(r"token_hash|auth_token|otp_code", re.IGNORECASE),
    re.compile(r"(^|_)address($|_)|address_line|address_snapshot", re.IGNORECASE),
    re.compile(r"recipient_name|recipient_phone|contact_person", re.IGNORECASE),
    re.compile(r"ip_address|user_agent|license_number|vehicle_number", re.IGNORECASE),
)

PII_TABLE_NAME_COLUMNS: dict[str, set[str]] = {
    "customers": {"name", "referral_code"},
    "users": {"name"},
    "customer_addresses": {"recipient_name", "recipient_phone", "address_line", "landmark"},
    "orders": {"recipient_name", "recipient_phone", "address_snapshot"},
    "suppliers": {"contact_person", "phone", "email", "address"},
}


@dataclass(slots=True)
class AuditConfig:
    """Centralized, non-hardcoded configuration for Phase 0 audit execution."""

    project_root: Path = field(default_factory=_default_project_root)
    raw_dataset_dir: Path | None = None
    archive_path: Path | None = None
    sql_schema_path: Path | None = None
    dbml_schema_path: Path | None = None
    reports_dir: Path | None = None
    docs_dir: Path | None = None
    chunk_size: int = 200_000
    top_n_values: int = 10
    max_exact_text_distinct: int = 1_500_000
    expected_total_files: int = 46
    expected_csv_files: int = 44

    def __post_init__(self) -> None:
        self.project_root = Path(self.project_root).resolve()
        if self.raw_dataset_dir is None:
            self.raw_dataset_dir = self.project_root / "data" / "raw" / "extracted" / "dataset"
        else:
            self.raw_dataset_dir = Path(self.raw_dataset_dir).resolve()

        if self.archive_path is None:
            self.archive_path = self.project_root / "data" / "raw" / "restaurant-food-delivery-database.zip"
        else:
            self.archive_path = Path(self.archive_path).resolve()

        if self.sql_schema_path is None:
            self.sql_schema_path = self.raw_dataset_dir / "create_juice_corner_schema_postgreSQL.sql"
        else:
            self.sql_schema_path = Path(self.sql_schema_path).resolve()

        if self.dbml_schema_path is None:
            self.dbml_schema_path = self.raw_dataset_dir / "juice_corner_schema.dbml"
        else:
            self.dbml_schema_path = Path(self.dbml_schema_path).resolve()

        if self.reports_dir is None:
            self.reports_dir = self.project_root / "reports" / "phase_0"
        else:
            self.reports_dir = Path(self.reports_dir).resolve()

        if self.docs_dir is None:
            self.docs_dir = self.project_root / "docs"
        else:
            self.docs_dir = Path(self.docs_dir).resolve()

    @property
    def tables_dir(self) -> Path:
        return self.reports_dir / "tables"

    @property
    def figures_dir(self) -> Path:
        return self.reports_dir / "figures"

    @property
    def exports_dir(self) -> Path:
        return self.reports_dir / "exports"

    def ensure_output_dirs(self) -> None:
        """Create output directories only (never modifies raw source data)."""
        for path in (
            self.reports_dir,
            self.tables_dir,
            self.figures_dir,
            self.exports_dir,
            self.docs_dir,
        ):
            path.mkdir(parents=True, exist_ok=True)


def is_sensitive_column(table_name: str, column_name: str) -> bool:
    """Return True if the column is likely to hold PII or security-sensitive data."""
    if column_name in PII_TABLE_NAME_COLUMNS.get(table_name, set()):
        return True
    return any(pattern.search(column_name) for pattern in PII_COLUMN_PATTERNS)


def mask_value(value: str | None) -> str | None:
    """Return a non-reversible masked representation for sensitive examples."""
    if value is None:
        return None
    s = str(value)
    if s == "":
        return ""
    if "@" in s:
        _, _, domain = s.partition("@")
        return f"***@{domain[:12]}"
    if len(s) <= 4:
        return "***"
    return f"{s[:2]}***(len={len(s)})"


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    """Configure structured console logging for audit runs."""
    logger = logging.getLogger("foodpulse.profiling")
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    logger.setLevel(level)
    return logger
