"""Phase 0.3 — PostgreSQL DDL and DBML schema parser and structural comparator."""

from __future__ import annotations

import json
import logging
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd

from .config import AuditConfig

logger = logging.getLogger("foodpulse.profiling.schema_parser")


@dataclass(slots=True)
class ColumnSchema:
    name: str
    data_type: str
    nullable: bool = True
    default: str | None = None
    is_pk: bool = False
    is_unique: bool = False
    check_constraint: str | None = None
    fk_table: str | None = None
    fk_column: str | None = None
    on_delete: str | None = None
    note: str | None = None


@dataclass(slots=True)
class ForeignKeySpec:
    table: str
    column: str
    ref_table: str
    ref_column: str
    on_delete: str | None = None
    constraint_name: str | None = None
    source: str = "inline"


@dataclass(slots=True)
class IndexSpec:
    name: str | None
    table: str
    columns: list[str]
    is_unique: bool = False


@dataclass(slots=True)
class TableSchema:
    name: str
    columns: list[ColumnSchema] = field(default_factory=list)
    primary_key: list[str] = field(default_factory=list)
    unique_constraints: list[list[str]] = field(default_factory=list)
    check_constraints: list[str] = field(default_factory=list)
    foreign_keys: list[ForeignKeySpec] = field(default_factory=list)
    indexes: list[IndexSpec] = field(default_factory=list)


def _strip_sql_line_comment(line: str) -> str:
    in_quote = False
    out = []
    i = 0
    while i < len(line):
        ch = line[i]
        if ch == "'":
            in_quote = not in_quote
            out.append(ch)
        elif not in_quote and ch == "-" and i + 1 < len(line) and line[i + 1] == "-":
            break
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def _split_top_level_commas(block: str) -> list[str]:
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    in_quote = False
    for ch in block:
        if ch == "'":
            in_quote = not in_quote
            buf.append(ch)
        elif not in_quote:
            if ch == "(":
                depth += 1
                buf.append(ch)
            elif ch == ")":
                depth -= 1
                buf.append(ch)
            elif ch == "," and depth == 0:
                item = "".join(buf).strip()
                if item:
                    parts.append(item)
                buf = []
            else:
                buf.append(ch)
        else:
            buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return parts


def parse_postgresql_schema(sql_path: Path) -> dict[str, Any]:
    """Parse PostgreSQL DDL into structured enums, tables, keys, constraints, and indexes."""
    raw_text = sql_path.read_text(encoding="utf-8-sig")
    cleaned_lines = [_strip_sql_line_comment(ln) for ln in raw_text.splitlines()]
    text = "\n".join(cleaned_lines)

    # 1. Parse ENUM types
    enums: dict[str, list[str]] = {}
    for m in re.finditer(
        r"CREATE\s+TYPE\s+(\w+)\s+AS\s+ENUM\s*\((.*?)\)\s*;",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    ):
        enum_name = m.group(1).strip()
        vals = re.findall(r"'([^']*)'", m.group(2))
        enums[enum_name] = vals

    # 2. Parse CREATE TABLE blocks
    tables: dict[str, TableSchema] = {}
    table_pattern = re.compile(
        r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(?:\"?(\w+)\"?\.)?\"?(\w+)\"?\s*\(",
        flags=re.IGNORECASE,
    )
    pos = 0
    while True:
        m = table_pattern.search(text, pos)
        if not m:
            break
        table_name = m.group(2).strip()
        start_idx = m.end()
        depth = 1
        idx = start_idx
        in_quote = False
        while idx < len(text) and depth > 0:
            ch = text[idx]
            if ch == "'":
                in_quote = not in_quote
            elif not in_quote:
                if ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
            idx += 1
        body = text[start_idx : idx - 1]
        pos = idx

        ts = TableSchema(name=table_name)
        for item in _split_top_level_commas(body):
            item_norm = " ".join(item.split())
            upper = item_norm.upper()

            if upper.startswith("UNIQUE"):
                um = re.search(r"UNIQUE\s*\(([^)]+)\)", item_norm, flags=re.IGNORECASE)
                if um:
                    cols = [c.strip().strip('"') for c in um.group(1).split(",")]
                    ts.unique_constraints.append(cols)
                continue

            if upper.startswith("PRIMARY KEY"):
                pm = re.search(r"PRIMARY\s+KEY\s*\(([^)]+)\)", item_norm, flags=re.IGNORECASE)
                if pm:
                    ts.primary_key = [c.strip().strip('"') for c in pm.group(1).split(",")]
                continue

            if upper.startswith("CHECK"):
                ts.check_constraints.append(item_norm)
                continue

            if upper.startswith("CONSTRAINT") or upper.startswith("FOREIGN KEY"):
                fkm = re.search(
                    r"(?:CONSTRAINT\s+(\w+)\s+)?FOREIGN\s+KEY\s*\((\w+)\)\s+REFERENCES\s+(\w+)\s*\((\w+)\)(?:\s+ON\s+DELETE\s+(CASCADE|SET\s+NULL|RESTRICT|NO\s+ACTION))?",
                    item_norm,
                    flags=re.IGNORECASE,
                )
                if fkm:
                    ts.foreign_keys.append(
                        ForeignKeySpec(
                            table=table_name,
                            column=fkm.group(2),
                            ref_table=fkm.group(3),
                            ref_column=fkm.group(4),
                            on_delete=fkm.group(5).upper() if fkm.group(5) else None,
                            constraint_name=fkm.group(1),
                            source="table_constraint",
                        )
                    )
                continue

            # Column definition
            cm = re.match(
                r'^"?(\w+)"?\s+([A-Za-z_][A-Za-z0-9_]*(?:\s*\([^)]+\))?)\s*(.*)$',
                item_norm,
            )
            if not cm:
                continue
            col_name = cm.group(1)
            col_type = cm.group(2).strip()
            rest = cm.group(3).strip()

            is_pk = bool(re.search(r"\bPRIMARY\s+KEY\b", rest, flags=re.IGNORECASE))
            not_null = is_pk or bool(re.search(r"\bNOT\s+NULL\b", rest, flags=re.IGNORECASE))
            is_unique = bool(re.search(r"\bUNIQUE\b", rest, flags=re.IGNORECASE))

            default_val = None
            dm = re.search(
                r"\bDEFAULT\s+('[^']*'|[A-Za-z0-9_.\-+]+)",
                rest,
                flags=re.IGNORECASE,
            )
            if dm:
                default_val = dm.group(1)

            check_val = None
            chkm = re.search(r"\bCHECK\s*\((.*)\)", rest, flags=re.IGNORECASE)
            if chkm:
                check_val = chkm.group(1).strip()
                ts.check_constraints.append(f"{col_name}: {check_val}")

            fk_table = None
            fk_col = None
            on_delete = None
            refm = re.search(
                r"\bREFERENCES\s+(\w+)\s*\((\w+)\)(?:\s+ON\s+DELETE\s+(CASCADE|SET\s+NULL|RESTRICT|NO\s+ACTION))?",
                rest,
                flags=re.IGNORECASE,
            )
            if refm:
                fk_table = refm.group(1)
                fk_col = refm.group(2)
                on_delete = refm.group(3).upper() if refm.group(3) else None
                ts.foreign_keys.append(
                    ForeignKeySpec(
                        table=table_name,
                        column=col_name,
                        ref_table=fk_table,
                        ref_column=fk_col,
                        on_delete=on_delete,
                        source="inline",
                    )
                )

            if is_pk and col_name not in ts.primary_key:
                ts.primary_key.append(col_name)
            if is_unique:
                ts.unique_constraints.append([col_name])

            ts.columns.append(
                ColumnSchema(
                    name=col_name,
                    data_type=col_type,
                    nullable=not not_null,
                    default=default_val,
                    is_pk=is_pk,
                    is_unique=is_unique,
                    check_constraint=check_val,
                    fk_table=fk_table,
                    fk_column=fk_col,
                    on_delete=on_delete,
                )
            )
        tables[table_name] = ts

    # 3. Delayed ALTER TABLE ADD CONSTRAINT FOREIGN KEY
    for m in re.finditer(
        r"ALTER\s+TABLE\s+(\w+)\s+ADD\s+CONSTRAINT\s+(\w+)\s+FOREIGN\s+KEY\s*\((\w+)\)\s+REFERENCES\s+(\w+)\s*\((\w+)\)(?:\s+ON\s+DELETE\s+(CASCADE|SET\s+NULL|RESTRICT|NO\s+ACTION))?\s*;",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    ):
        tname, cname, col, rt, rc, od = m.groups()
        if tname in tables:
            od_norm = od.upper() if od else None
            tables[tname].foreign_keys.append(
                ForeignKeySpec(
                    table=tname,
                    column=col,
                    ref_table=rt,
                    ref_column=rc,
                    on_delete=od_norm,
                    constraint_name=cname,
                    source="alter_table",
                )
            )
            for c in tables[tname].columns:
                if c.name == col:
                    c.fk_table = rt
                    c.fk_column = rc
                    c.on_delete = od_norm

    # 4. CREATE [UNIQUE] INDEX
    for m in re.finditer(
        r"CREATE\s+(UNIQUE\s+)?INDEX\s+(\w+)\s+ON\s+(\w+)\s*\(([^)]+)\)\s*;",
        text,
        flags=re.IGNORECASE,
    ):
        is_uniq = bool(m.group(1))
        idx_name = m.group(2)
        tname = m.group(3)
        cols = [c.strip().strip('"') for c in m.group(4).split(",")]
        if tname in tables:
            tables[tname].indexes.append(
                IndexSpec(name=idx_name, table=tname, columns=cols, is_unique=is_uniq)
            )

    return {
        "source_file": sql_path.name,
        "enums": enums,
        "tables": {k: asdict(v) for k, v in tables.items()},
    }


def parse_dbml_schema(dbml_path: Path) -> dict[str, Any]:
    """Parse DBML schema definitions into structured enums, tables, keys, and indexes."""
    raw_text = dbml_path.read_text(encoding="utf-8-sig")
    # Remove single-line // comments outside quotes
    lines = []
    for ln in raw_text.splitlines():
        if "//" in ln:
            # Keep URLs if inside single quotes, otherwise strip comment
            idx = ln.find("//")
            if ln[:idx].count("'") % 2 == 0:
                ln = ln[:idx]
        lines.append(ln)
    text = "\n".join(lines)

    # 1. Enums
    enums: dict[str, list[str]] = {}
    for m in re.finditer(r"Enum\s+(\w+)\s*\{(.*?)\}", text, flags=re.DOTALL):
        ename = m.group(1).strip()
        vals = [v.strip() for v in m.group(2).splitlines() if v.strip()]
        enums[ename] = vals

    # 2. Tables
    tables: dict[str, TableSchema] = {}
    table_pattern = re.compile(r"Table\s+(\w+)\s*\{")
    pos = 0
    while True:
        m = table_pattern.search(text, pos)
        if not m:
            break
        table_name = m.group(1).strip()
        start_idx = m.end()
        depth = 1
        idx = start_idx
        while idx < len(text) and depth > 0:
            if text[idx] == "{":
                depth += 1
            elif text[idx] == "}":
                depth -= 1
            idx += 1
        body = text[start_idx : idx - 1]
        pos = idx

        ts = TableSchema(name=table_name)
        # Extract indexes block if present
        idx_block_match = re.search(r"indexes\s*\{(.*?)\}", body, flags=re.DOTALL)
        if idx_block_match:
            idx_body = idx_block_match.group(1)
            body = body[: idx_block_match.start()] + body[idx_block_match.end() :]
            for ln in idx_body.splitlines():
                ln = ln.strip()
                if not ln:
                    continue
                is_uniq = "[unique]" in ln.lower()
                cm = re.search(r"\(([^)]+)\)", ln)
                if cm:
                    cols = [c.strip() for c in cm.group(1).split(",")]
                else:
                    cols = [ln.split("[")[0].strip()]
                ts.indexes.append(IndexSpec(name=None, table=table_name, columns=cols, is_unique=is_uniq))
                if is_uniq:
                    ts.unique_constraints.append(cols)

        for ln in body.splitlines():
            ln = ln.strip()
            if not ln:
                continue
            cm = re.match(r"^(\w+)\s+([A-Za-z_][A-Za-z0-9_]*(?:\([^)]+\))?)\s*(?:\[(.*)\])?$", ln)
            if not cm:
                continue
            col_name = cm.group(1)
            col_type = cm.group(2)
            attrs = cm.group(3) or ""

            is_pk = bool(re.search(r"\bpk\b", attrs, flags=re.IGNORECASE))
            not_null = is_pk or bool(re.search(r"\bnot\s+null\b", attrs, flags=re.IGNORECASE))
            is_unique = bool(re.search(r"\bunique\b", attrs, flags=re.IGNORECASE))

            default_val = None
            dm = re.search(r"\bdefault:\s*('[^']*'|[A-Za-z0-9_.\-+]+)", attrs, flags=re.IGNORECASE)
            if dm:
                default_val = dm.group(1)

            note_val = None
            nm = re.search(r"\bnote:\s*'([^']*)'", attrs, flags=re.IGNORECASE)
            if nm:
                note_val = nm.group(1)

            fk_table = None
            fk_col = None
            rm = re.search(r"\bref:\s*[><\-]+\s*(\w+)\.(\w+)", attrs, flags=re.IGNORECASE)
            if rm:
                fk_table = rm.group(1)
                fk_col = rm.group(2)
                ts.foreign_keys.append(
                    ForeignKeySpec(
                        table=table_name,
                        column=col_name,
                        ref_table=fk_table,
                        ref_column=fk_col,
                        source="dbml_inline",
                    )
                )

            if is_pk and col_name not in ts.primary_key:
                ts.primary_key.append(col_name)
            if is_unique and [col_name] not in ts.unique_constraints:
                ts.unique_constraints.append([col_name])

            ts.columns.append(
                ColumnSchema(
                    name=col_name,
                    data_type=col_type,
                    nullable=not not_null,
                    default=default_val,
                    is_pk=is_pk,
                    is_unique=is_unique,
                    fk_table=fk_table,
                    fk_column=fk_col,
                    note=note_val,
                )
            )
        tables[table_name] = ts

    return {
        "source_file": dbml_path.name,
        "enums": enums,
        "tables": {k: asdict(v) for k, v in tables.items()},
    }


def _normalize_type(dtype: str) -> str:
    d = dtype.strip().lower()
    if d == "serial":
        return "integer"
    if d.startswith("varchar"):
        return "varchar"
    return d


def compare_schemas(sql_schema: dict[str, Any], dbml_schema: dict[str, Any], csv_headers: dict[str, list[str]] | None = None) -> dict[str, Any]:
    """Compare SQL DDL vs DBML definitions (and optionally actual CSV headers)."""
    sql_tables = set(sql_schema["tables"].keys())
    dbml_tables = set(dbml_schema["tables"].keys())

    diffs: dict[str, Any] = {
        "sql_table_count": len(sql_tables),
        "dbml_table_count": len(dbml_tables),
        "sql_enum_count": len(sql_schema["enums"]),
        "dbml_enum_count": len(dbml_schema["enums"]),
        "tables_only_in_sql": sorted(sql_tables - dbml_tables),
        "tables_only_in_dbml": sorted(dbml_tables - sql_tables),
        "enum_differences": [],
        "column_differences": [],
        "pk_differences": [],
        "fk_differences": [],
        "index_differences": [],
        "constraint_and_default_differences": [],
        "csv_vs_sql_differences": [],
    }

    # Enum diffs
    all_enums = sorted(set(sql_schema["enums"]) | set(dbml_schema["enums"]))
    for ename in all_enums:
        sv = sql_schema["enums"].get(ename)
        dv = dbml_schema["enums"].get(ename)
        if sv != dv:
            diffs["enum_differences"].append({"enum": ename, "sql_values": sv, "dbml_values": dv})

    # Per-table comparison
    for tname in sorted(sql_tables & dbml_tables):
        st = sql_schema["tables"][tname]
        dt = dbml_schema["tables"][tname]

        scols = {c["name"]: c for c in st["columns"]}
        dcols = {c["name"]: c for c in dt["columns"]}

        for c in sorted(set(scols) - set(dcols)):
            diffs["column_differences"].append({"table": tname, "column": c, "issue": "missing_in_dbml"})
        for c in sorted(set(dcols) - set(scols)):
            diffs["column_differences"].append({"table": tname, "column": c, "issue": "missing_in_sql"})

        for cname in sorted(set(scols) & set(dcols)):
            sc, dc = scols[cname], dcols[cname]
            if sc["nullable"] != dc["nullable"]:
                diffs["column_differences"].append(
                    {
                        "table": tname,
                        "column": cname,
                        "issue": "nullability_mismatch",
                        "sql": sc["nullable"],
                        "dbml": dc["nullable"],
                    }
                )
            if _normalize_type(sc["data_type"]) != _normalize_type(dc["data_type"]):
                diffs["column_differences"].append(
                    {
                        "table": tname,
                        "column": cname,
                        "issue": "semantic_type_mismatch",
                        "sql": sc["data_type"],
                        "dbml": dc["data_type"],
                    }
                )
            elif sc["data_type"].lower() != dc["data_type"].lower():
                diffs["column_differences"].append(
                    {
                        "table": tname,
                        "column": cname,
                        "issue": "syntax_or_length_difference",
                        "sql": sc["data_type"],
                        "dbml": dc["data_type"],
                    }
                )
            if (sc["default"] or "").lower() != (dc["default"] or "").lower():
                diffs["constraint_and_default_differences"].append(
                    {
                        "table": tname,
                        "column": cname,
                        "issue": "default_difference",
                        "sql": sc["default"],
                        "dbml": dc["default"],
                    }
                )
            if sc["check_constraint"] and not dc["check_constraint"]:
                diffs["constraint_and_default_differences"].append(
                    {
                        "table": tname,
                        "column": cname,
                        "issue": "check_only_in_sql",
                        "sql": sc["check_constraint"],
                        "dbml": None,
                    }
                )

        if st["primary_key"] != dt["primary_key"]:
            diffs["pk_differences"].append(
                {"table": tname, "sql_pk": st["primary_key"], "dbml_pk": dt["primary_key"]}
            )

        sfks = {(f["column"], f["ref_table"], f["ref_column"]) for f in st["foreign_keys"]}
        dfks = {(f["column"], f["ref_table"], f["ref_column"]) for f in dt["foreign_keys"]}
        for fk in sorted(sfks - dfks):
            diffs["fk_differences"].append({"table": tname, "fk": fk, "issue": "only_in_sql"})
        for fk in sorted(dfks - sfks):
            diffs["fk_differences"].append({"table": tname, "fk": fk, "issue": "only_in_dbml"})
        # Note ON DELETE actions present in SQL but absent in DBML
        for f in st["foreign_keys"]:
            if f["on_delete"]:
                diffs["constraint_and_default_differences"].append(
                    {
                        "table": tname,
                        "column": f["column"],
                        "issue": "on_delete_action_only_in_sql",
                        "sql": f"ON DELETE {f['on_delete']} -> {f['ref_table']}({f['ref_column']})",
                        "dbml": None,
                    }
                )

        sidx = {(tuple(i["columns"]), i["is_unique"]) for i in st["indexes"]}
        didx = {(tuple(i["columns"]), i["is_unique"]) for i in dt["indexes"]}
        for ix in sorted(sidx - didx):
            diffs["index_differences"].append({"table": tname, "columns": list(ix[0]), "unique": ix[1], "issue": "only_in_sql"})
        for ix in sorted(didx - sidx):
            diffs["index_differences"].append({"table": tname, "columns": list(ix[0]), "unique": ix[1], "issue": "only_in_dbml"})

    # CSV headers vs SQL
    if csv_headers is not None:
        csv_tables = set(csv_headers.keys())
        for t in sorted(csv_tables - sql_tables):
            diffs["csv_vs_sql_differences"].append({"table": t, "issue": "csv_missing_from_sql"})
        for t in sorted(sql_tables - csv_tables):
            diffs["csv_vs_sql_differences"].append({"table": t, "issue": "sql_table_missing_csv"})
        for t in sorted(csv_tables & sql_tables):
            sql_col_list = [c["name"] for c in sql_schema["tables"][t]["columns"]]
            csv_col_list = csv_headers[t]
            if sql_col_list != csv_col_list:
                diffs["csv_vs_sql_differences"].append(
                    {
                        "table": t,
                        "issue": "column_mismatch_or_order",
                        "only_in_csv": sorted(set(csv_col_list) - set(sql_col_list)),
                        "only_in_sql": sorted(set(sql_col_list) - set(csv_col_list)),
                        "order_differs": set(csv_col_list) == set(sql_col_list),
                    }
                )

    return diffs


def run_schema_analysis(config: AuditConfig, csv_headers: dict[str, list[str]] | None = None) -> dict[str, Any]:
    """Parse both SQL and DBML schemas, compare them, and export structured inventories."""
    sql_schema = parse_postgresql_schema(config.sql_schema_path)
    dbml_schema = parse_dbml_schema(config.dbml_schema_path)
    comparison = compare_schemas(sql_schema, dbml_schema, csv_headers=csv_headers)

    payload = {
        "sql_schema": sql_schema,
        "dbml_schema": dbml_schema,
        "comparison": comparison,
    }

    config.ensure_output_dirs()
    (config.reports_dir / "schema_inventory.json").write_text(
        json.dumps(payload, indent=2), encoding="utf-8"
    )

    # Flatten column-level schema inventory to CSV
    rows: list[dict[str, Any]] = []
    for tname, tdef in sql_schema["tables"].items():
        dbml_cols = {
            c["name"]: c for c in dbml_schema["tables"].get(tname, {}).get("columns", [])
        }
        idx_map: dict[str, list[str]] = {}
        for ix in tdef["indexes"]:
            for col in ix["columns"]:
                idx_map.setdefault(col, []).append(
                    f"{ix['name']}({'UNIQUE' if ix['is_unique'] else 'INDEX'})"
                )
        for col in tdef["columns"]:
            dcol = dbml_cols.get(col["name"], {})
            rows.append(
                {
                    "table_name": tname,
                    "column_name": col["name"],
                    "sql_data_type": col["data_type"],
                    "dbml_data_type": dcol.get("data_type", ""),
                    "is_enum": col["data_type"] in sql_schema["enums"],
                    "sql_nullable": col["nullable"],
                    "dbml_nullable": dcol.get("nullable", ""),
                    "sql_default": col["default"] or "",
                    "dbml_default": dcol.get("default") or "",
                    "is_pk": col["is_pk"],
                    "is_unique": col["is_unique"],
                    "check_constraint": col["check_constraint"] or "",
                    "fk_target": f"{col['fk_table']}.{col['fk_column']}" if col["fk_table"] else "",
                    "on_delete": col["on_delete"] or "",
                    "indexes": "; ".join(idx_map.get(col["name"], [])),
                    "dbml_note": dcol.get("note") or "",
                }
            )
    pd.DataFrame(rows).to_csv(config.reports_dir / "schema_inventory.csv", index=False)
    return payload
