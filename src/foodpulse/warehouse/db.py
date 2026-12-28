"""PostgreSQL connection management via psycopg 3 with secret-safe error handling."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

import psycopg

from .config import WarehouseConfig


def _credentials_for_role(config: WarehouseConfig, role: str) -> tuple[str, str]:
    if role == "admin":
        return config.admin_user, config.admin_password
    if role == "bi":
        return config.bi_user, config.bi_password
    if role == "etl":
        return config.user, config.password
    raise ValueError(f"Unsupported role '{role}'. Expected 'admin', 'etl', or 'bi'.")


@contextmanager
def get_connection(
    config: WarehouseConfig,
    role: str = "etl",
    dbname: str | None = None,
    autocommit: bool = False,
) -> Iterator[psycopg.Connection]:
    """Open and cleanly close a psycopg 3 connection using environment credentials."""
    user, password = _credentials_for_role(config, role)
    if not password:
        raise RuntimeError(
            f"Password for PostgreSQL role '{role}' is not set. Configure local .env from .env.example."
        )
    conn = psycopg.connect(
        host=config.host,
        port=config.port,
        dbname=dbname or config.database,
        user=user,
        password=password,
        autocommit=autocommit,
    )
    try:
        yield conn
    finally:
        conn.close()
