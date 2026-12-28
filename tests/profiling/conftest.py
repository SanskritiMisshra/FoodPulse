"""Shared temporary fixtures for non-destructive Phase 0 profiling tests."""

from __future__ import annotations

from pathlib import Path
import pytest

from foodpulse.profiling.config import AuditConfig


SAMPLE_SQL = """
CREATE TYPE order_status AS ENUM ('pending', 'completed', 'cancelled');

CREATE TABLE customers (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(255) UNIQUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE orders (
    id SERIAL PRIMARY KEY,
    order_number VARCHAR(50) UNIQUE NOT NULL,
    customer_id INTEGER REFERENCES customers(id) ON DELETE SET NULL,
    status order_status DEFAULT 'pending',
    subtotal DECIMAL(10,2) NOT NULL,
    total_amount DECIMAL(10,2) NOT NULL,
    placed_at TIMESTAMP
);

CREATE INDEX idx_orders_customer ON orders (customer_id);
"""

SAMPLE_DBML = """
Enum order_status {
  pending
  completed
  cancelled
}

Table customers {
  id integer [pk, increment]
  name varchar [not null]
  email varchar [unique]
  created_at timestamp
}

Table orders {
  id integer [pk, increment]
  order_number varchar [unique, not null]
  customer_id integer [ref: > customers.id]
  status order_status [default: 'pending']
  subtotal decimal(10,2) [not null]
  total_amount decimal(10,2) [not null]
  placed_at timestamp

  indexes {
    (customer_id)
  }
}
"""


@pytest.fixture()
def sample_audit_env(tmp_path: Path) -> AuditConfig:
    """Create a self-contained mini dataset and schema in a temporary directory."""
    ds = tmp_path / "dataset"
    ds.mkdir(parents=True)
    reports = tmp_path / "reports"
    docs = tmp_path / "docs"

    (ds / "sample_schema.sql").write_text(SAMPLE_SQL, encoding="utf-8")
    (ds / "sample_schema.dbml").write_text(SAMPLE_DBML, encoding="utf-8")

    (ds / "customers.csv").write_text(
        "id,name,email,created_at\n"
        "1,Alice Smith,alice@example.com,2026-01-01 10:00:00\n"
        "2,Bob Jones,bob@example.com,2026-01-02 11:00:00\n"
        "3,Charlie Brown,,2026-01-03 12:00:00\n",
        encoding="utf-8",
    )
    (ds / "orders.csv").write_text(
        "id,order_number,customer_id,status,subtotal,total_amount,placed_at\n"
        "10,ORD-001,1,completed,100.00,110.00,2026-01-05 12:30:00\n"
        "11,ORD-002,2,cancelled,50.00,55.00,2026-01-06 14:15:00\n"
        "12,ORD-003,,completed,75.00,75.00,2026-02-01 09:00:00\n"
        "13,ORD-004,999,completed,20.00,20.00,2026-02-02 18:45:00\n",
        encoding="utf-8",
    )

    return AuditConfig(
        project_root=tmp_path,
        raw_dataset_dir=ds,
        sql_schema_path=ds / "sample_schema.sql",
        dbml_schema_path=ds / "sample_schema.dbml",
        reports_dir=reports,
        docs_dir=docs,
        chunk_size=2,
        expected_total_files=4,
        expected_csv_files=2,
    )
