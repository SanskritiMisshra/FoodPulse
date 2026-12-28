"""Phase 0.6 — Foreign key, orphan record, cardinality, and polymorphic reference validation."""

from __future__ import annotations

import gc
import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd

from .config import AuditConfig

logger = logging.getLogger("foodpulse.profiling.relationship_validator")


def _load_key_set(csv_path: Path, col: str, chunk_size: int) -> set[str]:
    """Load non-empty distinct key values for a single parent column."""
    keys: set[str] = set()
    for chunk in pd.read_csv(
        csv_path,
        usecols=[col],
        chunksize=chunk_size,
        dtype=str,
        keep_default_na=False,
        low_memory=False,
    ):
        s = chunk[col]
        vals = s[s != ""].unique().tolist()
        keys.update(vals)
    return keys


def validate_foreign_key(
    parent_keys: set[str],
    parent_table: str,
    parent_col: str,
    child_csv: Path,
    child_table: str,
    child_col: str,
    on_delete: str | None,
    chunk_size: int,
    relationship_type: str = "declared_fk",
) -> dict[str, Any]:
    """Validate every non-null child FK value against the parent key set."""
    child_total = 0
    child_null = 0
    matched_rows = 0
    orphan_rows = 0
    matched_parent_keys: set[str] = set()
    distinct_child_fk: set[str] = set()
    max_children_per_parent = 0
    parent_child_counts: dict[str, int] = {}

    for chunk in pd.read_csv(
        child_csv,
        usecols=[child_col],
        chunksize=chunk_size,
        dtype=str,
        keep_default_na=False,
        low_memory=False,
    ):
        child_total += len(chunk)
        s = chunk[child_col]
        is_null = s == ""
        child_null += int(is_null.sum())
        non_null = s[~is_null]
        if len(non_null) == 0:
            continue

        vc = non_null.value_counts()
        for val, cnt in vc.items():
            cnt_i = int(cnt)
            distinct_child_fk.add(val)
            if val in parent_keys:
                matched_rows += cnt_i
                matched_parent_keys.add(val)
                prev = parent_child_counts.get(val, 0) + cnt_i
                parent_child_counts[val] = prev
                if prev > max_children_per_parent:
                    max_children_per_parent = prev
            else:
                orphan_rows += cnt_i

    child_non_null = child_total - child_null
    integrity_pct = round((matched_rows / child_non_null * 100.0), 4) if child_non_null > 0 else 100.0
    parent_total = len(parent_keys)
    parent_matched = len(matched_parent_keys)
    parent_without_children = parent_total - parent_matched

    if child_non_null == 0:
        observed_cardinality = "empty_or_all_null"
    elif max_children_per_parent <= 1:
        observed_cardinality = "1:1 (or 1:0..1)"
    else:
        observed_cardinality = f"1:N (max={max_children_per_parent})"

    result = "PASS" if orphan_rows == 0 else "FAIL"
    del matched_parent_keys, distinct_child_fk, parent_child_counts
    return {
        "relationship_type": relationship_type,
        "parent_table": parent_table,
        "parent_key": parent_col,
        "child_table": child_table,
        "child_key": child_col,
        "on_delete": on_delete or "",
        "parent_total_keys": parent_total,
        "parent_matched_keys": parent_matched,
        "parent_without_children": parent_without_children,
        "child_total_rows": child_total,
        "child_non_null_rows": child_non_null,
        "child_null_rows": child_null,
        "matched_rows": matched_rows,
        "orphan_rows": orphan_rows,
        "referential_integrity_pct": integrity_pct,
        "observed_cardinality": observed_cardinality,
        "max_children_per_parent": max_children_per_parent,
        "result": result,
    }


def _validate_polymorphic_links(
    config: AuditConfig,
    parent_cache: dict[tuple[str, str], set[str]],
) -> list[dict[str, Any]]:
    """Evaluate documented polymorphic references without enforcing them as hard FKs."""
    specs = [
        ("auth_tokens", "tokenable_type", "tokenable_id", {"customer": ("customers", "id"), "user": ("users", "id")}),
        ("ticket_messages", "sender_type", "sender_id", {"customer": ("customers", "id"), "staff": ("users", "id")}),
        (
            "notifications",
            "recipient_type",
            "recipient_id",
            {"customer": ("customers", "id"), "staff": ("users", "id"), "delivery": ("users", "id")},
        ),
        (
            "stock_movements",
            "reference_type",
            "reference_id",
            {"purchase": ("purchase_orders", "id"), "purchase_order": ("purchase_orders", "id"), "order": ("orders", "id")},
        ),
    ]
    rows: list[dict[str, Any]] = []
    for child_table, type_col, id_col, mapping in specs:
        csv_path = config.raw_dataset_dir / f"{child_table}.csv"
        if not csv_path.exists():
            continue
        type_totals: dict[str, int] = {}
        type_matched: dict[str, int] = {}
        type_orphans: dict[str, int] = {}
        for chunk in pd.read_csv(
            csv_path,
            usecols=[type_col, id_col],
            chunksize=config.chunk_size,
            dtype=str,
            keep_default_na=False,
            low_memory=False,
        ):
            for tval, grp in chunk.groupby(type_col):
                ids = grp[id_col]
                non_null = ids[ids != ""]
                type_totals[tval] = type_totals.get(tval, 0) + len(non_null)
                if tval in mapping:
                    ptable, pcol = mapping[tval]
                    if (ptable, pcol) not in parent_cache:
                        parent_cache[(ptable, pcol)] = _load_key_set(
                            config.raw_dataset_dir / f"{ptable}.csv", pcol, config.chunk_size
                        )
                    pkeys = parent_cache[(ptable, pcol)]
                    matched = int(non_null.isin(pkeys).sum())
                    type_matched[tval] = type_matched.get(tval, 0) + matched
                    type_orphans[tval] = type_orphans.get(tval, 0) + (len(non_null) - matched)

        for tval, tot in sorted(type_totals.items()):
            if tval in mapping:
                ptable, pcol = mapping[tval]
                m = type_matched.get(tval, 0)
                o = type_orphans.get(tval, 0)
                pct = round(m / tot * 100.0, 4) if tot > 0 else 100.0
                rows.append(
                    {
                        "relationship_type": f"polymorphic_inferred ({type_col}={tval})",
                        "parent_table": ptable,
                        "parent_key": pcol,
                        "child_table": child_table,
                        "child_key": id_col,
                        "on_delete": "",
                        "parent_total_keys": len(parent_cache.get((ptable, pcol), set())),
                        "parent_matched_keys": None,
                        "parent_without_children": None,
                        "child_total_rows": tot,
                        "child_non_null_rows": tot,
                        "child_null_rows": 0,
                        "matched_rows": m,
                        "orphan_rows": o,
                        "referential_integrity_pct": pct,
                        "observed_cardinality": "polymorphic",
                        "max_children_per_parent": None,
                        "result": "PASS" if o == 0 else "WARNING",
                    }
                )
    return rows


def run_relationship_validation(
    config: AuditConfig,
    schema_payload: dict[str, Any],
) -> list[dict[str, Any]]:
    """Validate all declared foreign keys and documented polymorphic links against CSV data."""
    sql_tables = schema_payload["sql_schema"]["tables"]

    # Collect all declared FKs grouped by parent so we load each parent key set once
    all_fks: list[dict[str, Any]] = []
    for tname, tdef in sorted(sql_tables.items()):
        for fk in tdef.get("foreign_keys", []):
            all_fks.append(fk)

    parent_cache: dict[tuple[str, str], set[str]] = {}
    results: list[dict[str, Any]] = []

    for fk in all_fks:
        ptable, pcol = fk["ref_table"], fk["ref_column"]
        ctable, ccol = fk["table"], fk["column"]
        pcsv = config.raw_dataset_dir / f"{ptable}.csv"
        ccsv = config.raw_dataset_dir / f"{ctable}.csv"
        if not pcsv.exists() or not ccsv.exists():
            logger.warning("Skipping FK %s.%s -> %s.%s (CSV missing)", ctable, ccol, ptable, pcol)
            continue

        if (ptable, pcol) not in parent_cache:
            logger.info("Loading parent key set: %s.%s", ptable, pcol)
            parent_cache[(ptable, pcol)] = _load_key_set(pcsv, pcol, config.chunk_size)

        logger.info("Validating FK: %s.%s -> %s.%s", ctable, ccol, ptable, pcol)
        res = validate_foreign_key(
            parent_keys=parent_cache[(ptable, pcol)],
            parent_table=ptable,
            parent_col=pcol,
            child_csv=ccsv,
            child_table=ctable,
            child_col=ccol,
            on_delete=fk.get("on_delete"),
            chunk_size=config.chunk_size,
            relationship_type=f"declared_fk ({fk.get('source', 'inline')})",
        )
        results.append(res)

    # Also evaluate polymorphic links
    poly_results = _validate_polymorphic_links(config, parent_cache)
    results.extend(poly_results)

    parent_cache.clear()
    gc.collect()

    config.ensure_output_dirs()
    pd.DataFrame(results).to_csv(config.reports_dir / "relationship_validation.csv", index=False)
    (config.exports_dir / "relationship_validation.json").write_text(
        json.dumps(results, indent=2), encoding="utf-8"
    )
    return results
