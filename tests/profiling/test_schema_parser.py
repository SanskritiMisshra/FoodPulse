"""Tests for Phase 0.3 SQL DDL and DBML schema parsing and comparison."""

from __future__ import annotations

from foodpulse.profiling.config import AuditConfig
from foodpulse.profiling.schema_parser import (
    compare_schemas,
    parse_dbml_schema,
    parse_postgresql_schema,
    run_schema_analysis,
)


def test_sql_and_dbml_parsing_and_comparison(sample_audit_env: AuditConfig) -> None:
    sql_schema = parse_postgresql_schema(sample_audit_env.sql_schema_path)
    dbml_schema = parse_dbml_schema(sample_audit_env.dbml_schema_path)

    assert set(sql_schema["tables"].keys()) == {"customers", "orders"}
    assert set(dbml_schema["tables"].keys()) == {"customers", "orders"}
    assert sql_schema["enums"]["order_status"] == ["pending", "completed", "cancelled"]
    assert dbml_schema["enums"]["order_status"] == ["pending", "completed", "cancelled"]

    orders_fks = sql_schema["tables"]["orders"]["foreign_keys"]
    assert len(orders_fks) == 1
    assert orders_fks[0]["ref_table"] == "customers"
    assert orders_fks[0]["on_delete"] == "SET NULL"

    diff = compare_schemas(sql_schema, dbml_schema)
    assert diff["tables_only_in_sql"] == []
    assert diff["tables_only_in_dbml"] == []
    assert diff["pk_differences"] == []
    assert diff["fk_differences"] == []

    payload = run_schema_analysis(sample_audit_env)
    assert (sample_audit_env.reports_dir / "schema_inventory.json").exists()
    assert (sample_audit_env.reports_dir / "schema_inventory.csv").exists()
    assert payload["comparison"]["sql_table_count"] == 2
