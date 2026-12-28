"""Phase 0.2 — Source inventory and streaming CSV file validation."""

from __future__ import annotations

import csv
import json
import logging
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import chardet
import pandas as pd

from .config import AuditConfig

logger = logging.getLogger("foodpulse.profiling.file_inspector")

# Allow very large text/JSON fields inside CSVs without tripping csv's 128 KB default.
csv.field_size_limit(min(sys.maxsize, 100 * 1024 * 1024))


@dataclass(slots=True)
class FileInventoryRecord:
    filename: str
    relative_path: str
    file_format: str
    table_name: str
    size_bytes: int
    size_mib: float
    row_count: int | None
    column_count: int | None
    encoding: str
    utf8_valid: bool
    delimiter: str | None
    header: str
    readability: str
    empty_file: bool
    malformed_row_count: int
    inconsistent_column_rows: int
    status: str
    notes: str


def detect_encoding(file_path: Path, sample_bytes: int = 65_536) -> tuple[str, bool]:
    """Detect file encoding on a bounded head sample and verify UTF-8 strictness."""
    with file_path.open("rb") as fh:
        sample = fh.read(sample_bytes)
    if not sample:
        return "empty", True

    utf8_valid = True
    try:
        # Trim up to 3 trailing bytes in case sample sliced mid-multibyte char
        sample.decode("utf-8")
    except UnicodeDecodeError:
        try:
            sample[:-3].decode("utf-8")
        except UnicodeDecodeError:
            utf8_valid = False

    if sample.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig", utf8_valid

    if utf8_valid:
        try:
            sample.decode("ascii")
            return "utf-8 (ascii-subset)", True
        except UnicodeDecodeError:
            return "utf-8", True

    detected = chardet.detect(sample)
    enc = detected.get("encoding") or "unknown"
    conf = detected.get("confidence") or 0.0
    return f"{enc} (conf={conf:.2f})", False


def detect_delimiter(file_path: Path, encoding: str = "utf-8") -> str:
    """Inspect the header and first lines to identify the CSV delimiter."""
    read_enc = "utf-8-sig" if encoding.startswith("utf-8") else "latin-1"
    with file_path.open("r", encoding=read_enc, errors="replace", newline="") as fh:
        sample_lines = []
        for _ in range(10):
            line = fh.readline()
            if not line:
                break
            sample_lines.append(line)
    sample_text = "".join(sample_lines)
    if not sample_text.strip():
        return ","
    try:
        dialect = csv.Sniffer().sniff(sample_text, delimiters=",;\t|")
        return dialect.delimiter
    except csv.Error:
        header = sample_lines[0] if sample_lines else ""
        candidates = {",": header.count(","), ";": header.count(";"), "\t": header.count("\t"), "|": header.count("|")}
        best = max(candidates, key=candidates.get)
        return best if candidates[best] > 0 else ","


def inspect_csv_file(file_path: Path, base_dir: Path) -> FileInventoryRecord:
    """Stream-validate a single CSV file without loading it all into RAM."""
    size_bytes = file_path.stat().st_size
    size_mib = round(size_bytes / (1024 * 1024), 4)
    rel_path = file_path.relative_to(base_dir).as_posix()
    table_name = file_path.stem

    encoding, utf8_valid = detect_encoding(file_path)
    if size_bytes == 0:
        return FileInventoryRecord(
            filename=file_path.name,
            relative_path=rel_path,
            file_format=".csv",
            table_name=table_name,
            size_bytes=0,
            size_mib=0.0,
            row_count=0,
            column_count=0,
            encoding=encoding,
            utf8_valid=utf8_valid,
            delimiter=None,
            header="",
            readability="unreadable_empty",
            empty_file=True,
            malformed_row_count=0,
            inconsistent_column_rows=0,
            status="FAIL",
            notes="File is 0 bytes.",
        )

    delimiter = detect_delimiter(file_path, encoding)
    read_enc = "utf-8-sig" if encoding.startswith("utf-8") else encoding.split(" ")[0]

    header_cols: list[str] = []
    row_count = 0
    inconsistent_cols = 0
    malformed_rows = 0
    notes: list[str] = []
    readability = "readable"

    try:
        with file_path.open("r", encoding=read_enc, errors="strict", newline="") as fh:
            reader = csv.reader(fh, delimiter=delimiter)
            try:
                header_cols = next(reader)
            except StopIteration:
                readability = "empty_no_header"
                notes.append("No header line found.")
            expected_len = len(header_cols)
            for row in reader:
                row_count += 1
                if len(row) != expected_len:
                    inconsistent_cols += 1
    except UnicodeDecodeError as exc:
        utf8_valid = False
        notes.append(f"Strict decode failed ({exc}); retried with replacement.")
        header_cols = []
        row_count = 0
        inconsistent_cols = 0
        with file_path.open("r", encoding=read_enc, errors="replace", newline="") as fh:
            reader = csv.reader(fh, delimiter=delimiter)
            try:
                header_cols = next(reader)
            except StopIteration:
                pass
            expected_len = len(header_cols)
            for row in reader:
                row_count += 1
                if len(row) != expected_len:
                    inconsistent_cols += 1
        readability = "readable_with_encoding_warnings"
    except csv.Error as exc:
        malformed_rows += 1
        readability = "malformed_csv"
        notes.append(f"csv.Error: {exc}")
    except OSError as exc:
        readability = "unreadable_io_error"
        notes.append(f"OSError: {exc}")

    if delimiter != ",":
        notes.append(f"Unexpected delimiter detected: {repr(delimiter)}")

    empty_file = row_count == 0
    if empty_file:
        notes.append("CSV has header but 0 data rows.")

    if readability.startswith("unreadable") or readability == "malformed_csv":
        status = "FAIL"
    elif malformed_rows > 0 or inconsistent_cols > 0 or not utf8_valid or empty_file or delimiter != ",":
        status = "WARNING"
    else:
        status = "PASS"

    return FileInventoryRecord(
        filename=file_path.name,
        relative_path=rel_path,
        file_format=".csv",
        table_name=table_name,
        size_bytes=size_bytes,
        size_mib=size_mib,
        row_count=row_count,
        column_count=len(header_cols),
        encoding=encoding,
        utf8_valid=utf8_valid,
        delimiter=delimiter,
        header="|".join(header_cols),
        readability=readability,
        empty_file=empty_file,
        malformed_row_count=malformed_rows,
        inconsistent_column_rows=inconsistent_cols,
        status=status,
        notes="; ".join(notes),
    )


def inspect_non_csv_file(file_path: Path, base_dir: Path) -> FileInventoryRecord:
    """Inspect non-CSV dataset assets such as .sql and .dbml schema files."""
    size_bytes = file_path.stat().st_size
    size_mib = round(size_bytes / (1024 * 1024), 4)
    rel_path = file_path.relative_to(base_dir).as_posix()
    encoding, utf8_valid = detect_encoding(file_path)
    line_count = 0
    readability = "readable"
    notes = "Schema/documentation asset"
    try:
        with file_path.open("r", encoding="utf-8-sig", errors="strict") as fh:
            for _ in fh:
                line_count += 1
    except Exception as exc:
        readability = f"error: {exc}"
        notes = str(exc)

    status = "PASS" if size_bytes > 0 and readability == "readable" else "FAIL"
    return FileInventoryRecord(
        filename=file_path.name,
        relative_path=rel_path,
        file_format=file_path.suffix.lower() or "(none)",
        table_name="",
        size_bytes=size_bytes,
        size_mib=size_mib,
        row_count=line_count,
        column_count=None,
        encoding=encoding,
        utf8_valid=utf8_valid,
        delimiter=None,
        header="",
        readability=readability,
        empty_file=size_bytes == 0,
        malformed_row_count=0,
        inconsistent_column_rows=0,
        status=status,
        notes=notes,
    )


def run_source_inventory(config: AuditConfig) -> dict[str, Any]:
    """Discover and validate all files in the extracted dataset directory."""
    if not config.raw_dataset_dir.exists():
        raise FileNotFoundError(f"Raw dataset directory not found: {config.raw_dataset_dir}")

    all_files = sorted(p for p in config.raw_dataset_dir.rglob("*") if p.is_file())
    name_counts = Counter(p.name for p in all_files)
    duplicate_filenames = sorted(name for name, cnt in name_counts.items() if cnt > 1)

    records: list[FileInventoryRecord] = []
    for fpath in all_files:
        logger.info("Inspecting file: %s", fpath.name)
        if fpath.suffix.lower() == ".csv":
            rec = inspect_csv_file(fpath, config.raw_dataset_dir)
        else:
            rec = inspect_non_csv_file(fpath, config.raw_dataset_dir)
        records.append(rec)

    df = pd.DataFrame([asdict(r) for r in records])
    config.ensure_output_dirs()
    out_csv = config.reports_dir / "source_inventory.csv"
    df.to_csv(out_csv, index=False)

    csv_records = [r for r in records if r.file_format == ".csv"]
    total_csv_rows = sum(r.row_count or 0 for r in csv_records)
    total_size_bytes = sum(r.size_bytes for r in records)
    summary = {
        "dataset_dir": str(config.raw_dataset_dir),
        "total_files_discovered": len(records),
        "csv_file_count": len(csv_records),
        "non_csv_file_count": len(records) - len(csv_records),
        "matches_download_report_count": len(records) == config.expected_total_files,
        "duplicate_filenames": duplicate_filenames,
        "total_csv_records": total_csv_rows,
        "total_size_bytes": total_size_bytes,
        "total_size_mib": round(total_size_bytes / (1024 * 1024), 2),
        "total_size_gb_decimal": round(total_size_bytes / 1_000_000_000, 3),
        "pass_count": sum(1 for r in records if r.status == "PASS"),
        "warning_count": sum(1 for r in records if r.status == "WARNING"),
        "fail_count": sum(1 for r in records if r.status == "FAIL"),
        "records": [asdict(r) for r in records],
    }

    (config.exports_dir / "source_inventory_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    return summary
