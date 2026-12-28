"""Tests for Phase 0.4 column profiling, null calculation, PII masking, duplicates, PKs, and chunking."""

from __future__ import annotations

from pathlib import Path

from foodpulse.profiling.column_profiler import run_column_profiling
from foodpulse.profiling.config import AuditConfig
from foodpulse.profiling.key_validator import run_key_validation, validate_table_keys
from foodpulse.profiling.schema_parser import run_schema_analysis


def test_null_calculation_pii_masking_and_chunked_profiling(sample_audit_env: AuditConfig) -> None:
    # Chunk size is 2 in fixture, forcing multi-chunk streaming even on small files
    assert sample_audit_env.chunk_size == 2
    schema_payload = run_schema_analysis(sample_audit_env)
    prof_out = run_column_profiling(sample_audit_env, schema_payload)

    assert prof_out["total_tables_profiled"] == 2
    assert (sample_audit_env.reports_dir / "column_profiles.json").exists()
    assert (sample_audit_env.reports_dir / "column_profiles.csv").exists()
    assert (sample_audit_env.reports_dir / "monthly_record_coverage.csv").exists()

    by_key = {(p["table_name"], p["column_name"]): p for p in prof_out["profiles"]}
    email_prof = by_key[("customers", "email")]
    assert email_prof["null_count"] == 1
    assert email_prof["non_null_count"] == 2
    assert round(email_prof["null_pct"], 2) == 33.33
    assert email_prof["is_pii_sensitive"] is True
    # Raw email address must NOT leak in top_values
    assert all("alice@example.com" not in item["value"] for item in email_prof["top_values"])

    total_prof = by_key[("orders", "total_amount")]
    assert total_prof["num_min"] == 20.0
    assert total_prof["num_max"] == 110.0
    assert total_prof["num_negative_count"] == 0


def test_primary_key_and_duplicate_detection(tmp_path: Path) -> None:
    csv_path = tmp_path / "items.csv"
    csv_path.write_text(
        "id,code,qty\n"
        "1,A,5\n"
        "1,A,5\n"
        "2,B,3\n"
        ",C,1\n",
        encoding="utf-8",
    )
    table_schema = {
        "primary_key": ["id"],
        "unique_constraints": [["code"]],
        "indexes": [],
    }
    res = validate_table_keys(csv_path, "items", table_schema, chunk_size=2)
    assert res["pk_validation"]["result"] == "FAIL"
    assert res["pk_validation"]["null_key_rows"] == 1
    assert res["pk_validation"]["duplicate_rows"] == 1
    assert res["full_row_duplicate_count"] == 1


def test_key_validation_passes_on_clean_fixture(sample_audit_env: AuditConfig) -> None:
    schema_payload = run_schema_analysis(sample_audit_env)
    results = run_key_validation(sample_audit_env, schema_payload)
    assert len(results) == 2
    assert all(r["pk_validation"]["result"] == "PASS" for r in results)
    assert all(r["full_row_duplicate_count"] == 0 for r in results)


def test_memory_efficient_chunked_processing_on_larger_sample(tmp_path: Path) -> None:
    # Generate 2,500 rows and process with tiny chunk_size=250 to verify multi-chunk exactness
    csv_path = tmp_path / "events.csv"
    lines = ["id,amount"] + [f"{i},{i * 1.5:.2f}" for i in range(1, 2501)]
    csv_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    table_schema = {"primary_key": ["id"], "unique_constraints": [], "indexes": []}
    res = validate_table_keys(csv_path, "events", table_schema, chunk_size=250)
    assert res["pk_validation"]["total_rows"] == 2500
    assert res["pk_validation"]["distinct_keys"] == 2500
    assert res["pk_validation"]["result"] == "PASS"
    assert res["full_row_duplicate_count"] == 0


def test_boolean_email_verified_not_flagged_as_invalid_email(tmp_path: Path) -> None:
    from datetime import datetime
    from foodpulse.profiling.column_profiler import profile_table_csv

    csv_path = tmp_path / "customers.csv"
    csv_path.write_text("id,email,email_verified\n1,a@b.com,True\n2,bad_email,False\n", encoding="utf-8")
    table_schema = {
        "columns": [
            {"name": "id", "data_type": "SERIAL", "nullable": False, "is_pk": True},
            {"name": "email", "data_type": "VARCHAR(255)", "nullable": True, "is_pk": False},
            {"name": "email_verified", "data_type": "BOOLEAN", "nullable": True, "is_pk": False},
        ]
    }
    cfg = AuditConfig(project_root=tmp_path, raw_dataset_dir=tmp_path, reports_dir=tmp_path / "r", docs_dir=tmp_path / "d")
    profs, _, _ = profile_table_csv(csv_path, "customers", table_schema, {}, cfg, datetime.now())
    by_col = {p["column_name"]: p for p in profs}
    assert by_col["email"]["email_invalid_count"] == 1
    assert by_col["email_verified"]["email_invalid_count"] is None


def test_partial_rerun_cli_entry_point(sample_audit_env: AuditConfig) -> None:
    from foodpulse.profiling.run_audit import run_audit

    meta = run_audit(sample_audit_env, steps=("inventory", "schema"))
    assert meta["step_status"] == {"inventory": "SUCCESS", "schema": "SUCCESS"}
    assert meta["errors"] == []
    assert (sample_audit_env.exports_dir / "audit_run_metadata.json").exists()

