"""Secure environment-driven configuration for PostgreSQL warehouse operations."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


def _default_project_root() -> Path:
    env_root = os.environ.get("FOODPULSE_ROOT")
    if env_root:
        return Path(env_root).resolve()
    return Path(__file__).resolve().parents[3]


@dataclass(slots=True)
class WarehouseConfig:
    """Loads PostgreSQL connection settings from .env without ever logging credentials."""

    project_root: Path = field(default_factory=_default_project_root)
    host: str = "localhost"
    port: int = 5432
    database: str = "foodpulse"
    user: str = "foodpulse_etl"
    password: str = field(default="", repr=False)
    admin_user: str = "foodpulse_admin"
    admin_password: str = field(default="", repr=False)
    bi_user: str = "foodpulse_bi_ro"
    bi_password: str = field(default="", repr=False)
    pg_bin_dir: Path = field(default_factory=lambda: Path(r"D:\PostgreSQL\17\pgsql\bin"))
    pg_data_dir: Path = field(default_factory=lambda: Path(r"D:\FoodPulse\pgdata"))
    backup_dir: Path = field(default_factory=lambda: Path(r"D:\FoodPulse\backups"))
    raw_dataset_dir: Path = field(default_factory=lambda: Path(r"D:\FoodPulse\data\raw\extracted\dataset"))
    copy_chunk_bytes: int = 4 * 1024 * 1024  # 4 MiB streaming buffer

    @classmethod
    def from_env(cls, env_path: Path | None = None, project_root: Path | None = None) -> "WarehouseConfig":
        root = Path(project_root).resolve() if project_root else _default_project_root()
        target_env = env_path if env_path else root / ".env"
        if target_env.exists():
            load_dotenv(target_env, override=False)

        return cls(
            project_root=root,
            host=os.environ.get("PGHOST", "localhost"),
            port=int(os.environ.get("PGPORT", "5432")),
            database=os.environ.get("PGDATABASE", "foodpulse"),
            user=os.environ.get("PGUSER", "foodpulse_etl"),
            password=os.environ.get("PGPASSWORD", ""),
            admin_user=os.environ.get("PG_ADMIN_USER", "foodpulse_admin"),
            admin_password=os.environ.get("PG_ADMIN_PASSWORD", ""),
            bi_user=os.environ.get("PG_BI_USER", "foodpulse_bi_ro"),
            bi_password=os.environ.get("PG_BI_PASSWORD", ""),
            pg_bin_dir=Path(os.environ.get("PGBIN", r"D:\PostgreSQL\17\pgsql\bin")),
            pg_data_dir=Path(os.environ.get("PGDATA", r"D:\FoodPulse\pgdata")),
            backup_dir=Path(os.environ.get("PGBACKUP_DIR", r"D:\FoodPulse\backups")),
            raw_dataset_dir=Path(
                os.environ.get("FOODPULSE_RAW_DIR", str(root / "data" / "raw" / "extracted" / "dataset"))
            ),
        )

    @property
    def sql_dir(self) -> Path:
        return self.project_root / "sql"

    @property
    def phase0_reports_dir(self) -> Path:
        return self.project_root / "reports" / "phase_0"

    @property
    def phase2_reports_dir(self) -> Path:
        return self.project_root / "reports" / "phase_2"

    def ensure_dirs(self) -> None:
        self.sql_dir.mkdir(parents=True, exist_ok=True)
        self.phase2_reports_dir.mkdir(parents=True, exist_ok=True)
        self.backup_dir.mkdir(parents=True, exist_ok=True)

    def safe_connection_summary(self, role: str = "etl") -> str:
        """Return a credential-free connection summary safe for logs and reports."""
        u = self.admin_user if role == "admin" else (self.bi_user if role == "bi" else self.user)
        return f"postgresql://{u}:***@{self.host}:{self.port}/{self.database}"


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    logger = logging.getLogger("foodpulse.warehouse")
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
