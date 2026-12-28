"""Deterministic generator for PostgreSQL raw schema DDL & post-load constraints/indexes."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .config import WarehouseConfig

RESERVED_IDENTIFIERS = {"group", "order", "user", "table", "default"}


def _quote_ident(name: str) -> str:
    return f'"{name}"' if name.lower() in RESERVED_IDENTIFIERS else name


def _map_raw_sql_type(source_type: str, enums: dict[str, list[str]]) -> str:
    """Map source DDL types to exact, bulk-load-safe PostgreSQL raw types."""
    t = source_type.strip()
    upper = t.upper()
    # Preserve immutable source IDs as INTEGER (not SERIAL) to avoid sequence mutation during COPY
    if upper == "SERIAL":
        return "INTEGER"
    # Canonicalize DECIMAL(p,s) -> NUMERIC(p,s) for exact financial/decimal storage
    m_dec = re.match(r"^DECIMAL\s*(\([^)]+\))$", t, flags=re.IGNORECASE)
    if m_dec:
        return f"NUMERIC{m_dec.group(1)}"
    # Scope custom ENUM types inside raw schema
    if t in enums:
        return f"raw.{t}"
    return t


def generate_raw_ddl_files(config: WarehouseConfig) -> tuple[Path, Path, dict[str, Any]]:
    """Generate sql/01_create_raw_schema.sql and sql/02_add_raw_constraints_and_indexes.sql."""
    schema_path = config.phase0_reports_dir / "schema_inventory.json"
    schema_data = json.loads(schema_path.read_text(encoding="utf-8"))
    sql_schema = schema_data["sql_schema"]
    enums: dict[str, list[str]] = sql_schema["enums"]
    tables: dict[str, dict[str, Any]] = sql_schema["tables"]

    # ------------------------------------------------------------------
    # 1. sql/01_create_raw_schema.sql (enums + 44 raw tables WITHOUT PK/FK/indexes)
    # ------------------------------------------------------------------
    ddl_lines = [
        "-- ============================================================================",
        "-- FoodPulse Phase 2: Raw Schema DDL (23 ENUMs + 44 Source Tables)",
        "-- Generated deterministically from audited Phase 0 schema_inventory.json",
        "-- ============================================================================",
        "-- Deliberate Raw-Layer Improvements Over Source DDL:",
        "--   1. Scoped under schema `raw` (not `juice_corner`).",
        "--   2. `SERIAL` mapped to `INTEGER` to preserve immutable source IDs verbatim.",
        "--   3. `DECIMAL(p,s)` standardized to PostgreSQL `NUMERIC(p,s)` (zero FLOAT).",
        "--   4. Reserved identifier `settings.\"group\"` explicitly double-quoted.",
        "--   5. Lineage columns (_batch_id, _source_file, _loaded_at) appended with defaults.",
        "--   6. PKs, FKs, UNIQUEs, CHECKs & indexes deferred to 02_add_raw_constraints_and_indexes.sql",
        "--      so bulk COPY ingests 14.49M rows at peak throughput.",
        "",
        "CREATE SCHEMA IF NOT EXISTS raw;",
        "",
        "-- ---------- 23 CUSTOM ENUM TYPES ----------",
    ]

    for ename, vals in enums.items():
        val_list = ", ".join(f"'{v}'" for v in vals)
        ddl_lines.append(
            f"DO $$ BEGIN CREATE TYPE raw.{ename} AS ENUM ({val_list}); "
            f"EXCEPTION WHEN duplicate_object THEN NULL; END $$;"
        )

    ddl_lines.append("")
    ddl_lines.append("-- ---------- 44 RAW SOURCE TABLES ----------")

    for tname, tdef in tables.items():
        ddl_lines.append(f"DROP TABLE IF EXISTS raw.{tname} CASCADE;")
        ddl_lines.append(f"CREATE TABLE raw.{tname} (")
        col_defs: list[str] = []
        for col in tdef["columns"]:
            cname = _quote_ident(col["name"])
            pg_type = _map_raw_sql_type(col["data_type"], enums)
            nn = " NOT NULL" if not col["nullable"] else ""
            col_defs.append(f"    {cname:<24} {pg_type}{nn}")
        # Append ingestion lineage metadata columns
        col_defs.append(f"    {'_batch_id':<24} BIGINT")
        col_defs.append(f"    {'_source_file':<24} TEXT NOT NULL DEFAULT '{tname}.csv'")
        col_defs.append(f"    {'_loaded_at':<24} TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP")
        ddl_lines.append(",\n".join(col_defs))
        ddl_lines.append(");")
        ddl_lines.append("")

    ddl_lines.append("GRANT SELECT, INSERT, UPDATE, DELETE, TRUNCATE ON ALL TABLES IN SCHEMA raw TO foodpulse_etl;")

    # ------------------------------------------------------------------
    # 2. sql/02_add_raw_constraints_and_indexes.sql (post-load PK, UNIQUE, CHECK, FK & indexes)
    # ------------------------------------------------------------------
    con_lines = [
        "-- ============================================================================",
        "-- FoodPulse Phase 2: Post-Load Constraints & Targeted Indexes for `raw` Schema",
        "-- Executed AFTER bulk COPY for 3-5x faster ingestion and unfragmented indexes.",
        "-- ============================================================================",
        "SET maintenance_work_mem = '512MB';",
        "",
        "-- ---------- 1. PRIMARY KEYS (44 Tables) ----------",
    ]
    for tname, tdef in tables.items():
        pk_cols = ", ".join(_quote_ident(c) for c in tdef["primary_key"])
        con_lines.append(f"ALTER TABLE raw.{tname} ADD CONSTRAINT pk_{tname} PRIMARY KEY ({pk_cols});")

    con_lines.append("")
    con_lines.append("-- ---------- 2. UNIQUE CONSTRAINTS (Deduplicated — No Redundant Unique Indexes) ----------")
    declared_unique_sets: set[tuple[str, tuple[str, ...]]] = set()
    uniq_count = 0
    for tname, tdef in tables.items():
        for ucols in tdef["unique_constraints"]:
            key = (tname, tuple(ucols))
            if key in declared_unique_sets:
                continue
            declared_unique_sets.add(key)
            uniq_count += 1
            cols_sql = ", ".join(_quote_ident(c) for c in ucols)
            cname = f"uq_{tname}_{'_'.join(ucols)}"
            con_lines.append(f"ALTER TABLE raw.{tname} ADD CONSTRAINT {cname} UNIQUE ({cols_sql});")

    con_lines.append("")
    con_lines.append("-- ---------- 3. CHECK CONSTRAINTS ----------")
    con_lines.append(
        "ALTER TABLE raw.reviews ADD CONSTRAINT chk_reviews_rating CHECK (rating >= 1 AND rating <= 5);"
    )

    con_lines.append("")
    con_lines.append("-- ---------- 4. FOREIGN KEY CONSTRAINTS (All 60 Validated Relationships) ----------")
    fk_count = 0
    for tname, tdef in tables.items():
        for fk in tdef["foreign_keys"]:
            fk_count += 1
            col = _quote_ident(fk["column"])
            ref_t = fk["ref_table"]
            ref_c = _quote_ident(fk["ref_column"])
            od = f" ON DELETE {fk['on_delete']}" if fk.get("on_delete") else ""
            cname = f"fk_{tname}_{fk['column']}_{ref_t}"
            con_lines.append(
                f"ALTER TABLE raw.{tname} ADD CONSTRAINT {cname} "
                f"FOREIGN KEY ({col}) REFERENCES raw.{ref_t} ({ref_c}){od};"
            )

    con_lines.append("")
    con_lines.append("-- ---------- 5. TARGETED NON-REDUNDANT POST-LOAD INDEXES ----------")
    con_lines.append("-- Deliberate optimization: 7 redundant source unique indexes omitted (covered by UNIQUE constraints above);")
    con_lines.append("-- missing DBML index on auth_tokens(tokenable_type, tokenable_id) added; analytical composite indexes added.")
    idx_count = 0
    created_idx_keys: set[tuple[str, tuple[str, ...]]] = set()
    for tname, tdef in tables.items():
        for ix in tdef["indexes"]:
            cols_t = tuple(ix["columns"])
            # Skip unique indexes that duplicate an inline UNIQUE constraint
            if ix["is_unique"] and (tname, cols_t) in declared_unique_sets:
                continue
            if (tname, cols_t) in created_idx_keys:
                continue
            created_idx_keys.add((tname, cols_t))
            idx_count += 1
            cols_sql = ", ".join(_quote_ident(c) for c in cols_t)
            uniq_kw = "UNIQUE " if ix["is_unique"] else ""
            con_lines.append(f"CREATE {uniq_kw}INDEX {ix['name']} ON raw.{tname} ({cols_sql});")

    # Add missing DBML index + key analytical workload indexes
    extra_indexes = [
        ("idx_auth_tokens_tokenable", "auth_tokens", ("tokenable_type", "tokenable_id")),
        ("idx_orders_branch_type_status", "orders", ("branch_id", "order_type", "status")),
        ("idx_orders_coupon_id", "orders", ("coupon_id",)),
        ("idx_payments_status_method", "payments", ("status", "method")),
        ("idx_reviews_order_id", "reviews", ("order_id",)),
    ]
    for iname, tname, cols_t in extra_indexes:
        if (tname, cols_t) not in created_idx_keys:
            created_idx_keys.add((tname, cols_t))
            idx_count += 1
            cols_sql = ", ".join(_quote_ident(c) for c in cols_t)
            con_lines.append(f"CREATE INDEX {iname} ON raw.{tname} ({cols_sql});")

    con_lines.append("")
    con_lines.append("-- ---------- 6. ANALYZE ALL LOADED TABLES FOR PLANNER STATISTICS ----------")
    for tname in tables.keys():
        con_lines.append(f"ANALYZE raw.{tname};")

    config.ensure_dirs()
    f1 = config.sql_dir / "01_create_raw_schema.sql"
    f2 = config.sql_dir / "02_add_raw_constraints_and_indexes.sql"
    f1.write_text("\n".join(ddl_lines) + "\n", encoding="utf-8")
    f2.write_text("\n".join(con_lines) + "\n", encoding="utf-8")

    summary = {
        "enums": len(enums),
        "tables": len(tables),
        "unique_constraints": uniq_count,
        "foreign_keys": fk_count,
        "non_redundant_indexes": idx_count,
    }
    return f1, f2, summary
