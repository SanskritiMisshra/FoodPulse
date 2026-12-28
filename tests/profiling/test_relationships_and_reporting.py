"""Tests for Phase 0.6 foreign-key validation and Phase 0.11/0.12 report & diagram generation."""

from __future__ import annotations

import pandas as pd

from foodpulse.profiling.column_profiler import run_column_profiling
from foodpulse.profiling.config import AuditConfig
from foodpulse.profiling.relationship_validator import run_relationship_validation
from foodpulse.profiling.report_generator import (
    generate_proposed_warehouse_diagram,
    generate_source_erd,
    generate_source_to_target_mapping,
    generate_temporal_visualizations,
)
from foodpulse.profiling.schema_parser import run_schema_analysis


def test_foreign_key_orphan_detection(sample_audit_env: AuditConfig) -> None:
    schema_payload = run_schema_analysis(sample_audit_env)
    rel_results = run_relationship_validation(sample_audit_env, schema_payload)

    assert len(rel_results) == 1
    fk = rel_results[0]
    assert fk["parent_table"] == "customers"
    assert fk["child_table"] == "orders"
    assert fk["child_total_rows"] == 4
    assert fk["child_null_rows"] == 1
    assert fk["matched_rows"] == 2
    assert fk["orphan_rows"] == 1  # customer_id=999
    assert fk["result"] == "FAIL"
    assert (sample_audit_env.reports_dir / "relationship_validation.csv").exists()


def test_report_and_visual_generation(sample_audit_env: AuditConfig) -> None:
    schema_payload = run_schema_analysis(sample_audit_env)
    prof_out = run_column_profiling(sample_audit_env, schema_payload)

    erd_path = generate_source_erd(sample_audit_env, schema_payload, row_counts={"customers": 3, "orders": 4})
    wh_path = generate_proposed_warehouse_diagram(sample_audit_env)
    s2t = generate_source_to_target_mapping(sample_audit_env)

    monthly_df = pd.read_csv(sample_audit_env.reports_dir / "monthly_record_coverage.csv")
    charts = generate_temporal_visualizations(
        sample_audit_env,
        monthly_df=monthly_df,
        daily_orders=prof_out["daily_orders"],
        column_profiles=prof_out["profiles"],
    )

    assert erd_path.exists() and erd_path.stat().st_size > 1000
    assert wh_path.exists() and wh_path.stat().st_size > 1000
    assert len(s2t) > 5
    assert (sample_audit_env.reports_dir / "source_to_target_mapping.csv").exists()
    assert len(charts) >= 2
    assert all(p.exists() for p in charts)
