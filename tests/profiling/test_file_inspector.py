"""Tests for Phase 0.2 CSV discovery, row counting, empty files, and malformed CSV handling."""

from __future__ import annotations

from pathlib import Path

from foodpulse.profiling.config import AuditConfig
from foodpulse.profiling.file_inspector import inspect_csv_file, run_source_inventory


def test_csv_discovery_row_counting_and_column_detection(sample_audit_env: AuditConfig) -> None:
    summary = run_source_inventory(sample_audit_env)
    assert summary["total_files_discovered"] == 4
    assert summary["csv_file_count"] == 2
    assert summary["total_csv_records"] == 7
    assert (sample_audit_env.reports_dir / "source_inventory.csv").exists()

    by_table = {r["table_name"]: r for r in summary["records"] if r["file_format"] == ".csv"}
    assert by_table["customers"]["row_count"] == 3
    assert by_table["customers"]["column_count"] == 4
    assert by_table["customers"]["header"] == "id|name|email|created_at"
    assert by_table["orders"]["row_count"] == 4
    assert by_table["orders"]["status"] == "PASS"


def test_empty_file_detection(tmp_path: Path) -> None:
    zero_byte = tmp_path / "empty_zero.csv"
    zero_byte.write_bytes(b"")
    rec_zero = inspect_csv_file(zero_byte, tmp_path)
    assert rec_zero.empty_file is True
    assert rec_zero.status == "FAIL"

    header_only = tmp_path / "header_only.csv"
    header_only.write_text("id,name\n", encoding="utf-8")
    rec_hdr = inspect_csv_file(header_only, tmp_path)
    assert rec_hdr.empty_file is True
    assert rec_hdr.row_count == 0
    assert rec_hdr.column_count == 2
    assert rec_hdr.status == "WARNING"


def test_malformed_csv_inconsistent_columns(tmp_path: Path) -> None:
    bad_csv = tmp_path / "bad_cols.csv"
    bad_csv.write_text(
        "id,name,val\n"
        "1,ok,10\n"
        "2,extra,20,unexpected_extra_col\n"
        "3,short\n",
        encoding="utf-8",
    )
    rec = inspect_csv_file(bad_csv, tmp_path)
    assert rec.row_count == 3
    assert rec.inconsistent_column_rows == 2
    assert rec.status == "WARNING"
