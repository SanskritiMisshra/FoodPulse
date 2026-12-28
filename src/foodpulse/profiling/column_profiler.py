"""Phase 0.4 & 0.10 — Chunked CSV column profiling and temporal coverage extraction."""

from __future__ import annotations

import gc
import json
import logging
import re
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .config import AuditConfig, is_sensitive_column, mask_value

logger = logging.getLogger("foodpulse.profiling.column_profiler")

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
TZ_RE = re.compile(r"(?:Z|[+-]\d{2}:?\d{2})$", re.IGNORECASE)


def _classify_schema_kind(sql_type: str, enums: dict[str, list[str]]) -> str:
    t = sql_type.strip().upper()
    if sql_type in enums:
        return "enum"
    if any(k in t for k in ("SERIAL", "INT", "DECIMAL", "NUMERIC", "REAL", "DOUBLE", "FLOAT")):
        return "numeric"
    if t.startswith("TIMESTAMP"):
        return "timestamp"
    if t == "DATE":
        return "date"
    if t == "TIME":
        return "time"
    if t == "BOOLEAN":
        return "boolean"
    if "JSON" in t:
        return "json"
    return "text"


def _infer_logical_type(sql_kind: str, sql_type: str, distinct_count: int, non_null_count: int) -> str:
    if sql_kind == "enum":
        return "categorical (enum)"
    if sql_kind == "numeric":
        t = sql_type.upper()
        return "integer" if any(k in t for k in ("INT", "SERIAL")) else "decimal/float"
    if sql_kind in ("timestamp", "date", "time", "boolean", "json"):
        return sql_kind
    if non_null_count > 0 and distinct_count <= 30:
        return "categorical (low-cardinality text)"
    return "text"


def profile_table_csv(
    csv_path: Path,
    table_name: str,
    table_schema: dict[str, Any] | None,
    enums: dict[str, list[str]],
    config: AuditConfig,
    audit_timestamp: datetime,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, int]]:
    """Profile every column of a single CSV file using bounded-memory chunked scans."""
    col_schema_map: dict[str, dict[str, Any]] = {}
    if table_schema:
        col_schema_map = {c["name"]: c for c in table_schema.get("columns", [])}

    # Read header only first
    header_df = pd.read_csv(csv_path, nrows=0, dtype=str, keep_default_na=False)
    columns = list(header_df.columns)

    # Initialize per-column accumulators
    state: dict[str, dict[str, Any]] = {}
    for col in columns:
        sc = col_schema_map.get(col, {})
        sql_type = sc.get("data_type", "UNKNOWN")
        kind = _classify_schema_kind(sql_type, enums)
        sensitive = is_sensitive_column(table_name, col)
        state[col] = {
            "sql_type": sql_type,
            "kind": kind,
            "nullable_schema": sc.get("nullable", True),
            "is_pk": sc.get("is_pk", False),
            "sensitive": sensitive,
            "row_count": 0,
            "null_count": 0,
            "empty_string_count": 0,
            "whitespace_only_count": 0,
            "leading_trailing_ws_count": 0,
            "value_counts": Counter(),
            "value_counts_capped": False,
            "distinct_hashes": set(),
            "distinct_exact_capped": False,
            "numeric_chunks": [],
            "numeric_invalid_count": 0,
            "ts_min": None,
            "ts_max": None,
            "ts_invalid_count": 0,
            "ts_future_count": 0,
            "ts_tz_aware_count": 0,
            "ts_dates_set": set(),
            "monthly_counts": Counter(),
            "daily_counts": Counter(),
            "len_min": None,
            "len_max": None,
            "len_sum": 0,
            "len_count": 0,
            "min_str": None,
            "max_str": None,
            "email_invalid_count": 0,
            "coord_invalid_count": 0,
            "enum_unexpected": Counter(),
            "bool_unexpected": Counter(),
        }

    audit_ts = pd.Timestamp(audit_timestamp)
    track_daily = table_name == "orders"

    for chunk in pd.read_csv(
        csv_path,
        chunksize=config.chunk_size,
        dtype=str,
        keep_default_na=False,
        low_memory=False,
    ):
        n_rows = len(chunk)
        for col in columns:
            st = state[col]
            s = chunk[col]
            st["row_count"] += n_rows

            is_empty = s == ""
            empty_cnt = int(is_empty.sum())
            st["empty_string_count"] += empty_cnt
            st["null_count"] += empty_cnt

            non_empty = s[~is_empty]
            if len(non_empty) == 0:
                continue

            stripped = non_empty.str.strip()
            ws_only = int((stripped == "").sum())
            st["whitespace_only_count"] += ws_only
            st["leading_trailing_ws_count"] += int((non_empty != stripped).sum())

            # String lengths & lexical min/max
            lens = non_empty.str.len()
            lmin, lmax, lsum = int(lens.min()), int(lens.max()), int(lens.sum())
            st["len_min"] = lmin if st["len_min"] is None else min(st["len_min"], lmin)
            st["len_max"] = lmax if st["len_max"] is None else max(st["len_max"], lmax)
            st["len_sum"] += lsum
            st["len_count"] += len(non_empty)

            cmin, cmax = str(non_empty.min()), str(non_empty.max())
            st["min_str"] = cmin if st["min_str"] is None else min(st["min_str"], cmin)
            st["max_str"] = cmax if st["max_str"] is None else max(st["max_str"], cmax)

            # Frequency / distinct tracking
            if not st["value_counts_capped"]:
                vc = non_empty.value_counts()
                st["value_counts"].update(vc.to_dict())
                if len(st["value_counts"]) > 50_000:
                    # Switch to lightweight 64-bit hashes for exact distinct count without keeping 5M strings
                    st["value_counts_capped"] = True
                    st["distinct_hashes"].update(
                        pd.util.hash_array(np.array(list(st["value_counts"].keys()), dtype=object)).tolist()
                    )
                    # Keep only top 200 most common values to preserve mode info while freeing RAM
                    st["value_counts"] = Counter(dict(st["value_counts"].most_common(200)))
            else:
                if len(st["distinct_hashes"]) <= config.max_exact_text_distinct:
                    hashed = pd.util.hash_pandas_object(non_empty, index=False).to_numpy()
                    st["distinct_hashes"].update(np.unique(hashed).tolist())
                    if len(st["distinct_hashes"]) > config.max_exact_text_distinct:
                        st["distinct_exact_capped"] = True

            kind = st["kind"]
            if kind == "numeric":
                num = pd.to_numeric(non_empty, errors="coerce")
                inv = int(num.isna().sum())
                st["numeric_invalid_count"] += inv
                valid_num = num.dropna().to_numpy(dtype=np.float64)
                if valid_num.size > 0:
                    st["numeric_chunks"].append(valid_num)
                    if "latitude" in col.lower():
                        st["coord_invalid_count"] += int(((valid_num < -90) | (valid_num > 90)).sum())
                    elif "longitude" in col.lower():
                        st["coord_invalid_count"] += int(((valid_num < -180) | (valid_num > 180)).sum())

            elif kind in ("timestamp", "date"):
                st["ts_tz_aware_count"] += int(non_empty.str.contains(TZ_RE, regex=True).sum())
                parsed = pd.to_datetime(non_empty, format="mixed", errors="coerce")
                inv = int(parsed.isna().sum())
                st["ts_invalid_count"] += inv
                valid_ts = parsed.dropna()
                if len(valid_ts) > 0:
                    # Strip timezone for comparison if mixed
                    if getattr(valid_ts.dt, "tz", None) is not None:
                        valid_ts_naive = valid_ts.dt.tz_convert(None)
                    else:
                        valid_ts_naive = valid_ts
                    tmin, tmax = valid_ts_naive.min(), valid_ts_naive.max()
                    st["ts_min"] = tmin if st["ts_min"] is None else min(st["ts_min"], tmin)
                    st["ts_max"] = tmax if st["ts_max"] is None else max(st["ts_max"], tmax)
                    st["ts_future_count"] += int((valid_ts_naive > audit_ts).sum())
                    dates_str = valid_ts_naive.dt.strftime("%Y-%m-%d")
                    st["ts_dates_set"].update(dates_str.unique().tolist())
                    ym = valid_ts_naive.dt.strftime("%Y-%m").value_counts()
                    st["monthly_counts"].update(ym.to_dict())
                    if track_daily and col in ("placed_at", "created_at"):
                        dc = dates_str.value_counts()
                        st["daily_counts"].update(dc.to_dict())

            elif kind == "enum":
                allowed = set(enums.get(st["sql_type"], []))
                vc_enum = non_empty.value_counts()
                for val, cnt in vc_enum.items():
                    if val not in allowed:
                        st["enum_unexpected"][val] += int(cnt)

            elif kind == "boolean":
                allowed_bool = {"true", "false", "t", "f", "1", "0", "yes", "no"}
                vc_b = non_empty.str.lower().value_counts()
                for val, cnt in vc_b.items():
                    if val not in allowed_bool:
                        st["bool_unexpected"][val] += int(cnt)

            if st["kind"] == "text" and "email" in col.lower():
                invalid_emails = ~non_empty.str.match(EMAIL_RE)
                st["email_invalid_count"] += int(invalid_emails.sum())

    # Finalize column profiles
    profiles: list[dict[str, Any]] = []
    monthly_rows: list[dict[str, Any]] = []
    daily_orders: dict[str, int] = {}

    for col in columns:
        st = state[col]
        row_count = st["row_count"]
        null_count = st["null_count"]
        non_null_count = row_count - null_count
        null_pct = round((null_count / row_count * 100.0), 4) if row_count > 0 else 0.0

        if st["value_counts_capped"]:
            distinct_count = len(st["distinct_hashes"])
            distinct_is_approx = st["distinct_exact_capped"]
        else:
            distinct_count = len(st["value_counts"])
            distinct_is_approx = False
        distinct_pct = round((distinct_count / non_null_count * 100.0), 4) if non_null_count > 0 else 0.0

        sensitive = st["sensitive"]
        top_items = st["value_counts"].most_common(config.top_n_values)
        top_values = [
            {"value": mask_value(k) if sensitive else k, "count": int(v)}
            for k, v in top_items
        ]

        # Numeric summary
        num_stats: dict[str, Any] = {
            "num_min": None,
            "num_max": None,
            "num_mean": None,
            "num_median": None,
            "num_std": None,
            "num_p25": None,
            "num_p50": None,
            "num_p75": None,
            "num_negative_count": None,
            "num_zero_count": None,
            "num_outlier_iqr_count": None,
            "num_invalid_count": st["numeric_invalid_count"] if st["kind"] == "numeric" else None,
        }
        if st["kind"] == "numeric" and st["numeric_chunks"]:
            arr = np.concatenate(st["numeric_chunks"])
            st["numeric_chunks"].clear()
            q25, q50, q75 = np.percentile(arr, [25, 50, 75])
            iqr = q75 - q25
            lo, hi = q25 - 1.5 * iqr, q75 + 1.5 * iqr
            num_stats.update(
                {
                    "num_min": float(np.min(arr)),
                    "num_max": float(np.max(arr)),
                    "num_mean": round(float(np.mean(arr)), 4),
                    "num_median": float(q50),
                    "num_std": round(float(np.std(arr, ddof=1)), 4) if arr.size > 1 else 0.0,
                    "num_p25": float(q25),
                    "num_p50": float(q50),
                    "num_p75": float(q75),
                    "num_negative_count": int(np.sum(arr < 0)),
                    "num_zero_count": int(np.sum(arr == 0)),
                    "num_outlier_iqr_count": int(np.sum((arr < lo) | (arr > hi))) if iqr > 0 else 0,
                }
            )
            del arr

        # Timestamp summary
        ts_stats: dict[str, Any] = {
            "ts_min": None,
            "ts_max": None,
            "ts_earliest_date": None,
            "ts_latest_date": None,
            "ts_distinct_dates": None,
            "ts_coverage_days": None,
            "ts_invalid_count": None,
            "ts_future_count": None,
            "ts_tz_aware_count": None,
        }
        if st["kind"] in ("timestamp", "date"):
            ts_stats["ts_invalid_count"] = st["ts_invalid_count"]
            ts_stats["ts_future_count"] = st["ts_future_count"]
            ts_stats["ts_tz_aware_count"] = st["ts_tz_aware_count"]
            ts_stats["ts_distinct_dates"] = len(st["ts_dates_set"])
            if st["ts_min"] is not None and st["ts_max"] is not None:
                ts_stats["ts_min"] = st["ts_min"].isoformat(sep=" ")
                ts_stats["ts_max"] = st["ts_max"].isoformat(sep=" ")
                ts_stats["ts_earliest_date"] = st["ts_min"].strftime("%Y-%m-%d")
                ts_stats["ts_latest_date"] = st["ts_max"].strftime("%Y-%m-%d")
                ts_stats["ts_coverage_days"] = int((st["ts_max"] - st["ts_min"]).days) + 1
            for ym, cnt in sorted(st["monthly_counts"].items()):
                monthly_rows.append(
                    {
                        "table_name": table_name,
                        "column_name": col,
                        "year_month": ym,
                        "record_count": int(cnt),
                    }
                )
            if track_daily and col == "placed_at":
                daily_orders = {k: int(v) for k, v in sorted(st["daily_counts"].items())}

        # Categorical & text checks
        case_inconsistent = False
        rare_categories: list[str] = []
        if not st["value_counts_capped"] and 1 < distinct_count <= 100 and not sensitive:
            raw_keys = list(st["value_counts"].keys())
            lower_keys = {k.lower() for k in raw_keys}
            case_inconsistent = len(lower_keys) < len(raw_keys)
            if non_null_count > 0:
                rare_categories = [
                    k for k, v in st["value_counts"].items() if (v / non_null_count) < 0.01
                ][:10]

        avg_len = round(st["len_sum"] / st["len_count"], 2) if st["len_count"] > 0 else None
        min_val_out = (
            str(num_stats["num_min"])
            if num_stats["num_min"] is not None
            else (ts_stats["ts_min"] if ts_stats["ts_min"] is not None else (mask_value(st["min_str"]) if sensitive else st["min_str"]))
        )
        max_val_out = (
            str(num_stats["num_max"])
            if num_stats["num_max"] is not None
            else (ts_stats["ts_max"] if ts_stats["ts_max"] is not None else (mask_value(st["max_str"]) if sensitive else st["max_str"]))
        )

        profile = {
            "table_name": table_name,
            "column_name": col,
            "schema_data_type": st["sql_type"],
            "inferred_logical_type": _infer_logical_type(st["kind"], st["sql_type"], distinct_count, non_null_count),
            "schema_nullable": st["nullable_schema"],
            "is_pk": st["is_pk"],
            "is_pii_sensitive": sensitive,
            "row_count": row_count,
            "non_null_count": non_null_count,
            "null_count": null_count,
            "null_pct": null_pct,
            "empty_string_count": st["empty_string_count"],
            "whitespace_only_count": st["whitespace_only_count"],
            "leading_trailing_ws_count": st["leading_trailing_ws_count"],
            "distinct_count": distinct_count,
            "distinct_is_capped_approx": distinct_is_approx,
            "distinct_pct": distinct_pct,
            "min_value": min_val_out,
            "max_value": max_val_out,
            "text_min_len": st["len_min"],
            "text_max_len": st["len_max"],
            "text_avg_len": avg_len,
            "case_inconsistent": case_inconsistent,
            "rare_categories": rare_categories,
            "enum_unexpected_values": dict(st["enum_unexpected"]),
            "bool_unexpected_values": dict(st["bool_unexpected"]),
            "email_invalid_count": st["email_invalid_count"] if (st["kind"] == "text" and "email" in col.lower()) else None,
            "coord_invalid_count": st["coord_invalid_count"] if ("latitude" in col.lower() or "longitude" in col.lower()) else None,
            "top_values": top_values,
            **num_stats,
            **ts_stats,
        }
        profiles.append(profile)

    gc.collect()
    return profiles, monthly_rows, daily_orders


def run_column_profiling(
    config: AuditConfig,
    schema_payload: dict[str, Any],
    audit_timestamp: datetime | None = None,
) -> dict[str, Any]:
    """Profile every column across all CSV files in the dataset directory."""
    if audit_timestamp is None:
        audit_timestamp = datetime.now()

    sql_tables = schema_payload["sql_schema"]["tables"]
    enums = schema_payload["sql_schema"]["enums"]
    csv_files = sorted(config.raw_dataset_dir.glob("*.csv"))

    all_profiles: list[dict[str, Any]] = []
    all_monthly: list[dict[str, Any]] = []
    daily_orders: dict[str, int] = {}

    for csv_path in csv_files:
        tname = csv_path.stem
        logger.info("Profiling columns for table: %s", tname)
        t_profiles, t_monthly, t_daily = profile_table_csv(
            csv_path=csv_path,
            table_name=tname,
            table_schema=sql_tables.get(tname),
            enums=enums,
            config=config,
            audit_timestamp=audit_timestamp,
        )
        all_profiles.extend(t_profiles)
        all_monthly.extend(t_monthly)
        if t_daily:
            daily_orders = t_daily

    config.ensure_output_dirs()
    (config.reports_dir / "column_profiles.json").write_text(
        json.dumps(all_profiles, indent=2), encoding="utf-8"
    )

    # Flatten nested JSON fields for CSV output
    flat_rows = []
    for p in all_profiles:
        row = dict(p)
        row["top_values"] = json.dumps(row["top_values"], ensure_ascii=False)
        row["rare_categories"] = json.dumps(row["rare_categories"], ensure_ascii=False)
        row["enum_unexpected_values"] = json.dumps(row["enum_unexpected_values"], ensure_ascii=False)
        row["bool_unexpected_values"] = json.dumps(row["bool_unexpected_values"], ensure_ascii=False)
        flat_rows.append(row)

    pd.DataFrame(flat_rows).to_csv(config.reports_dir / "column_profiles.csv", index=False)
    pd.DataFrame(all_monthly).to_csv(config.reports_dir / "monthly_record_coverage.csv", index=False)
    if daily_orders:
        pd.DataFrame(
            [{"order_date": k, "order_count": v} for k, v in sorted(daily_orders.items())]
        ).to_csv(config.exports_dir / "daily_orders_coverage.csv", index=False)

    return {
        "total_tables_profiled": len(csv_files),
        "total_columns_profiled": len(all_profiles),
        "monthly_coverage_rows": len(all_monthly),
        "profiles": all_profiles,
        "monthly_coverage": all_monthly,
        "daily_orders": daily_orders,
    }
