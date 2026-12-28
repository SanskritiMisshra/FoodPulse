"""Phase 6.1 Pre-Release Repository Inventory, Secret, PII & Reproducibility Scanner.

NEVER prints secret values or raw PII strings. Reports strictly file paths, line numbers,
and redacted categories so security audits remain safe and reproducible.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

ROOT = Path(r"D:\FoodPulse")

IGNORE_DIRS = {
    ".git",
    ".venv",
    "venv",
    ".pytest_cache",
    "__pycache__",
    "pgdata",
    "pg_logs",
    "backups",
    ".pbi",
    ".ipynb_checkpoints",
}

IGNORE_REL_PREFIXES = (
    "data/raw",
    "data/interim",
    "data/processed",
    "reports/phase_5/backups",
)

TEXT_EXTS = {
    ".py", ".sql", ".md", ".txt", ".json", ".tmdl", ".pbip", ".pbir", ".pbism",
    ".toml", ".yml", ".yaml", ".csv", ".ps1", ".sh", ".ipynb", ".example",
    ".gitignore", ".platform",
}

PATTERNS = {
    "kaggle_token": re.compile(r"KGAT_[A-Za-z0-9]{10,}"),
    "pg_conn_uri_with_pw": re.compile(r"postgres(?:ql)?://[^:\s]+:[^@\s]+@", re.IGNORECASE),
    "hardcoded_pw_assign": re.compile(
        r"(?:PGPASSWORD|PG_BI_PASSWORD|PG_ADMIN_PASSWORD|PG_ETL_PASSWORD|PASSWORD)\s*=\s*['\"]?[A-Za-z0-9!@#$%^*_-]{6,}",
        re.IGNORECASE,
    ),
    "private_key_header": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    "aws_key": re.compile(r"AKIA[0-9A-Z]{16}"),
    "gh_token": re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"),
    "email_addr": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    "bd_phone": re.compile(r"(?:\+880|01[3-9])\d{8}"),
    "hardcoded_local_path": re.compile(
        r"[A-Za-z]:\\(?:FoodPulse|PostgreSQL|Program Files|Temp|Users\\sansk)",
        re.IGNORECASE,
    ),
}


def load_env_secrets_in_memory() -> dict[str, str]:
    """Read local .env secret values into memory ONLY for exact-match leak detection."""
    secrets: dict[str, str] = {}
    env_file = ROOT / ".env"
    if not env_file.exists():
        return secrets
    for line in env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        v = v.strip().strip('"').strip("'")
        if len(v) >= 6 and any(tok in k.upper() for tok in ("PASS", "SECRET", "TOKEN", "KEY")):
            secrets[k.strip()] = v
    return secrets


def run_scan() -> dict:
    secret_literals = load_env_secrets_in_memory()
    inventory: dict[str, dict[str, int]] = {}
    excluded_inventory: dict[str, dict[str, int]] = {}
    large_files: list[dict] = []
    secret_hits: list[dict] = []
    pii_hits: list[dict] = []
    path_hits: dict[str, int] = {}
    total_files = 0
    total_bytes = 0

    # Measure excluded top-level heavy directories first
    for ex_rel in ("data/raw", "pgdata", "pg_logs", "backups", ".venv", ".pytest_cache", "powerbi/FoodPulse.SemanticModel/.pbi", "reports/phase_5/backups"):
        ep = ROOT / ex_rel
        if ep.exists():
            fcount, bsum = 0, 0
            for dp, _dn, fns in os.walk(ep):
                for fn in fns:
                    fcount += 1
                    try:
                        bsum += (Path(dp) / fn).stat().st_size
                    except OSError:
                        pass
            excluded_inventory[ex_rel] = {"files": fcount, "bytes": bsum}

    for dirpath, dirnames, filenames in os.walk(ROOT):
        p_dir = Path(dirpath)
        rel_dir = p_dir.relative_to(ROOT).as_posix()
        dirnames[:] = [
            d
            for d in dirnames
            if d not in IGNORE_DIRS
            and not any((f"{rel_dir}/{d}".lstrip("./")).startswith(pref) for pref in IGNORE_REL_PREFIXES)
        ]
        for fn in filenames:
            fp = p_dir / fn
            rel = fp.relative_to(ROOT).as_posix()
            if rel == ".env" or fn.startswith("~$") or fn.endswith((".abf", ".dump", ".log", ".pyc")):
                continue
            if any(rel.startswith(pref) for pref in IGNORE_REL_PREFIXES):
                continue
            sz = fp.stat().st_size
            total_files += 1
            total_bytes += sz
            top = rel.split("/")[0] if "/" in rel else "(root)"
            inventory.setdefault(top, {"files": 0, "bytes": 0})
            inventory[top]["files"] += 1
            inventory[top]["bytes"] += sz
            if sz >= 2 * 1024 * 1024:
                large_files.append({"path": rel, "size_mib": round(sz / (1024 * 1024), 2)})

            if fp.suffix.lower() in TEXT_EXTS or fp.name in (".gitignore", ".env.example", ".platform"):
                try:
                    lines = fp.read_text(encoding="utf-8", errors="ignore").splitlines()
                except Exception:
                    continue
                for lineno, line in enumerate(lines, start=1):
                    for sk, sv in secret_literals.items():
                        if sv in line:
                            secret_hits.append({"path": rel, "line": lineno, "type": f"EXACT_ENV_SECRET:{sk}"})
                    for pname, rx in PATTERNS.items():
                        m = rx.findall(line)
                        if not m:
                            continue
                        if pname in ("kaggle_token", "pg_conn_uri_with_pw", "hardcoded_pw_assign", "private_key_header", "aws_key", "gh_token"):
                            if rel == ".env.example" and pname == "hardcoded_pw_assign":
                                continue
                            if rel == "scripts/phase6_security_audit.py":
                                continue
                            secret_hits.append({"path": rel, "line": lineno, "type": pname, "count": len(m)})
                        elif pname in ("email_addr", "bd_phone"):
                            # Classify domain/pattern without echoing actual PII
                            domains = sorted({val.split("@")[-1].lower() if "@" in val else "bd_phone_pattern" for val in m})
                            pii_hits.append({"path": rel, "line": lineno, "type": pname, "count": len(m), "domains_or_kind": domains})
                        elif pname == "hardcoded_local_path":
                            path_hits[rel] = path_hits.get(rel, 0) + len(m)

    result = {
        "candidate_total_files": total_files,
        "candidate_total_mib": round(total_bytes / (1024 * 1024), 2),
        "candidate_by_folder": {k: {"files": v["files"], "mib": round(v["bytes"] / (1024 * 1024), 2)} for k, v in sorted(inventory.items())},
        "excluded_heavy_dirs": {k: {"files": v["files"], "mib": round(v["bytes"] / (1024 * 1024), 2)} for k, v in sorted(excluded_inventory.items())},
        "large_candidate_files_ge_2mib": sorted(large_files, key=lambda x: -x["size_mib"]),
        "secret_hits": secret_hits,
        "pii_hits": pii_hits,
        "hardcoded_local_path_file_count": len(path_hits),
        "hardcoded_local_path_files": dict(sorted(path_hits.items())),
    }
    return result


if __name__ == "__main__":
    res = run_scan()
    print(json.dumps(res, indent=2))
