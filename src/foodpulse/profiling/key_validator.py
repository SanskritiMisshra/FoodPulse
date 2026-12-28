"""Phase 0.6 — Primary key, unique constraint, composite key, and full-row duplicate validation."""

from __future__ import annotations

import gc
import json
import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .config import AuditConfig

logger = logging.getLogger("foodpulse.profiling.key_validator")


def _validate_column_set_uniqueness(
    csv_path: Path,
    cols: list[str],
    chunk_size: int,
) -> dict[str, Any]:
    """Stream-check nullability and uniqueness for a single or composite key."""
    total_rows = 0
    null_key_rows = 0
    seen_hashes: set[int] = set()
    duplicate_rows = 0

    for chunk in pd.read_csv(
        csv_path,
        usecols=cols,
        chunksize=chunk_size,
        dtype=str,
        keep_default_na=False,
        low_memory=False,
    ):
        total_rows += len(chunk)
        # Key is considered null if ANY key column is empty string
        null_mask = np.zeros(len(chunk), dtype=bool)
        for c in cols:
            null_mask |= (chunk[c].to_numpy() == "")
        null_key_rows += int(null_mask.sum())

        valid_chunk = chunk.loc[~null_mask, cols]
        if len(valid_chunk) == 0:
            continue

        if len(cols) == 1:
            hashed = pd.util.hash_pandas_object(valid_chunk[cols[0]], index=False).to_numpy()
        else:
            hashed = pd.util.hash_pandas_object(valid_chunk, index=False).to_numpy()

        # Fast duplicate counting within and across chunks
        uniq_in_chunk, counts = np.unique(hashed, return_counts=True)
        duplicate_rows += int(np.sum(counts - 1))
        for h in uniq_in_chunk.tolist():
            if h in seen_hashes:
                duplicate_rows += 1
            else:
                seen_hashes.add(h)

    non_null_rows = total_rows - null_key_rows
    distinct_keys = len(seen_hashes)
    uniqueness_pct = round((distinct_keys / non_null_rows * 100.0), 4) if non_null_rows > 0 else 100.0

    del seen_hashes
    gc.collect()
    return {
        "columns": cols,
        "total_rows": total_rows,
        "non_null_rows": non_null_rows,
        "null_key_rows": null_key_rows,
        "distinct_keys": distinct_keys,
        "duplicate_rows": duplicate_rows,
        "uniqueness_pct": uniqueness_pct,
    }


def _count_exact_full_row_duplicates(csv_path: Path, chunk_size: int) -> int:
    """Detect exact full-row duplicates using streaming 64-bit row hashing."""
    seen: set[int] = set()
    dup_rows = 0
    for chunk in pd.read_csv(
        csv_path,
        chunksize=chunk_size,
        dtype=str,
        keep_default_na=False,
        low_memory=False,
    ):
        hashed = pd.util.hash_pandas_object(chunk, index=False).to_numpy()
        uniq, counts = np.unique(hashed, return_counts=True)
        dup_rows += int(np.sum(counts - 1))
        for h in uniq.tolist():
            if h in seen:
                dup_rows += 1
            else:
                seen.add(h)
    del seen
    gc.collect()
    return dup_rows


def validate_table_keys(
    csv_path: Path,
    table_name: str,
    table_schema: dict[str, Any],
    chunk_size: int,
) -> dict[str, Any]:
    """Validate declared PK, declared UNIQUE constraints, unique indexes, and full-row duplicates."""
    pk_cols: list[str] = table_schema.get("primary_key", [])
    pk_result = None
    if pk_cols:
        pk_stats = _validate_column_set_uniqueness(csv_path, pk_cols, chunk_size)
        pk_pass = pk_stats["null_key_rows"] == 0 and pk_stats["duplicate_rows"] == 0
        pk_result = {**pk_stats, "result": "PASS" if pk_pass else "FAIL"}

    # Deduplicate list of unique constraints + unique indexes
    unique_sets: list[tuple[str, ...]] = []
    for uc in table_schema.get("unique_constraints", []):
        tup = tuple(uc)
        if tup not in unique_sets and list(tup) != pk_cols:
            unique_sets.append(tup)
    for ix in table_schema.get("indexes", []):
        if ix.get("is_unique"):
            tup = tuple(ix["columns"])
            if tup not in unique_sets and list(tup) != pk_cols:
                unique_sets.append(tup)

    unique_results = []
    for ucols in unique_sets:
        ustats = _validate_column_set_uniqueness(csv_path, list(ucols), chunk_size)
        # In PostgreSQL, UNIQUE allows multiple NULLs, so only duplicate non-nulls violate UNIQUE
        upass = ustats["duplicate_rows"] == 0
        unique_results.append({**ustats, "result": "PASS" if upass else "FAIL"})

    full_row_dups = _count_exact_full_row_duplicates(csv_path, chunk_size)

    return {
        "table_name": table_name,
        "declared_pk": pk_cols,
        "pk_validation": pk_result,
        "unique_validations": unique_results,
        "full_row_duplicate_count": full_row_dups,
    }


def run_key_validation(config: AuditConfig, schema_payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Run key and duplicate validation across all 44 tables."""
    sql_tables = schema_payload["sql_schema"]["tables"]
    results: list[dict[str, Any]] = []

    for tname in sorted(sql_tables.keys()):
        csv_path = config.raw_dataset_dir / f"{tname}.csv"
        if not csv_path.exists():
            logger.warning("CSV missing for schema table: %s", tname)
            continue
        logger.info("Validating keys & duplicates for table: %s", tname)
        res = validate_table_keys(csv_path, tname, sql_tables[tname], config.chunk_size)
        results.append(res)

    config.ensure_output_dirs()
    (config.exports_dir / "key_validation.json").write_text(
        json.dumps(results, indent=2), encoding="utf-8"
    )

    flat_rows = []
    for r in results:
        pk = r["pk_validation"] or {}
        u_fails = sum(1 for u in r["unique_validations"] if u["result"] != "PASS")
        flat_rows.append(
            {
                "table_name": r["table_name"],
                "declared_pk": ",".join(r["declared_pk"]),
                "total_rows": pk.get("total_rows", 0),
                "pk_null_rows": pk.get("null_key_rows", 0),
                "pk_duplicate_rows": pk.get("duplicate_rows", 0),
                "pk_uniqueness_pct": pk.get("uniqueness_pct", 0.0),
                "pk_result": pk.get("result", "NO_PK"),
                "unique_constraints_checked": len(r["unique_validations"]),
                "unique_constraints_failed": u_fails,
                "full_row_duplicate_count": r["full_row_duplicate_count"],
            }
        )
    pd.DataFrame(flat_rows).to_csv(config.tables_dir / "key_validation_summary.csv", index=False)
    return results
