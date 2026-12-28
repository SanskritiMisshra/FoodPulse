# FoodPulse — Phase 6.1 Repository Inventory & Release Audit

**Audit Date:** `2026-12-28`  
**Workspace Audited:** `D:\FoodPulse`  
**Audit Scanner:** [phase6_security_audit.py](file:///d:/FoodPulse/scripts/phase6_security_audit.py)  
**Git Status at Audit Start:** Uninitialized (zero pre-existing commit history; zero leaked historical commits).

---

## 1. Candidate Public Release Inventory (Post-`.gitignore` Exclusion)

| Top-Level Folder | File Count | Total Size (MiB) | Contents & Release Eligibility |
|---|---:|---:|---|
| `(root)` | 5 | 0.04 | `.gitignore`, `.env.example`, `pyproject.toml`, `README.md`, `PROJECT.md` — **Include** |
| `docs/` | 59 *(incl. Phase 6 docs)* | ~0.55 | Complete Phase 0–6 technical audits, design specs, DAX dictionary, and gates — **Include** |
| `src/` | 40 | 0.67 | Modular Python packages (`profiling`, `eda`, `warehouse`, `staging`, `bi`) — **Include** |
| `sql/` | 11 | 0.15 | Ordered PostgreSQL DDL/ETL scripts (`01` through `10`) — **Include** |
| `scripts/` | 3 | 0.01 | Local PostgreSQL start/stop helpers & Phase 6 security scanner — **Include** |
| `tests/` | 11 | 0.08 | `30` automated `pytest` tests across Phases 0–5 — **Include** |
| `powerbi/` | 311 | 1.62 | Git-friendly `FoodPulse.pbip`, TMDL v4.0 semantic model (`15` tables, `55` DAX measures, `21` relationships), PBIR v2.0 report (`6` pages + `2` hidden drill-through + `6` bookmarks + `FoodPulseTheme.json`) — **Include (`.pbi/` caches excluded)** |
| `reports/` | 80 | 6.10 | Phase 0–5 machine-readable CSV/JSON reconciliation artifacts, EDA figures, ERDs, and `6` genuine Power BI Desktop screenshots — **Include (`reports/phase_5/backups/` excluded)** |
| `excel/` | 1 | 0.47 | Aggregated PII-free Phase 1 workbook (`FoodPulse_Data_Profiling.xlsx`, 9 summary sheets) — **Include** |
| `notebooks/` | 1 | 0.02 | Reproducible Phase 1 EDA notebook (`01_business_eda.ipynb`) — **Include** |
| **Total Candidate Release** | **~522** | **~9.71 MiB** | **Largest single candidate file `< 2.0 MiB` (`0` files `>= 2 MiB`; well below GitHub's `100 MiB` hard limit)** |

---

## 2. Excluded Heavy, Private, and Local-Only Assets (~9.98 GiB Excluded)

| Excluded Path | File Count | Size (MiB) | Exclusion Rule in `.gitignore` | Reason |
|---|---:|---:|---|---|
| `pgdata/` | 1,936 | 7,911.24 | `pgdata/` | Local PostgreSQL 17 cluster binary data |
| `data/raw/` | 47 | 1,390.17 | `data/raw/`, `*.zip` | Immutable Kaggle ZIP archive & 44 raw CSVs (contains simulated PII & 14.48M rows) |
| `.venv/` | 14,201 | 390.66 | `.venv/` | Local Python 3.14 virtual environment |
| `backups/` | 1 | 180.18 | `backups/`, `*.dump` | Local PostgreSQL `-Fc` dump (`foodpulse_phase2.dump`) |
| `powerbi/FoodPulse.SemanticModel/.pbi/` | 3 | 105.77 | `**/.pbi/`, `*.abf` | Local VertiPaq `cache.abf` (`105.77 MiB`, exceeds GitHub 100 MiB limit!) & local settings |
| `reports/phase_5/backups/` | 112 | 0.36 | `reports/phase_5/backups/` | Local pre-redesign report backup |
| `pg_logs/` | 2 | 0.31 | `pg_logs/`, `*.log` | Local PostgreSQL server logs |
| `.env` | 1 | 0.0006 | `.env`, `.env.*`, `!.env.example` | Live local PostgreSQL credentials |
| `.pytest_cache/` & `__pycache__/` | 5+ | < 0.1 | `.pytest_cache/`, `__pycache__/` | Regenerable Python/test caches |
| `~$FoodPulse_Data_Profiling.xlsx` | 0–1 | < 0.01 | `~$*` | Active Microsoft Excel lock file |

---

## 3. Power BI Packaging Verification (`.pbip` vs. `.pbix`)
- **Preserved in Git:** `powerbi/FoodPulse.pbip`, `powerbi/FoodPulse.SemanticModel/definition/**` (15 `.tmdl` tables, `model.tmdl`, `relationships.tmdl`, `database.tmdl`, `en-US.tmdl`, `definition.pbism`, `.platform`, `diagramLayout.json`), and `powerbi/FoodPulse.Report/definition/**` (`report.json`, `version.json`, `pages/**`, `bookmarks/**`, `FoodPulseTheme.json`, `definition.pbir`, `.platform`).
- **Excluded from Git:** `**/.pbi/` (`cache.abf`, `localSettings.json`, `editorSettings.json`).
- **Reopen Integrity:** Opening `powerbi/FoodPulse.pbip` after excluding `.pbi/` loads the complete semantic model and 6-page PBIR v2.0 report cleanly; clicking **Home → Refresh** with `foodpulse_bi_ro` repopulates all `5,247,403` fact rows and regenerates `.pbi/cache.abf` locally in ~45–60s.
- **Explicit Deliverable Status:** Documented in `README.md` and `PHASE_5_FINAL_GATE.md` that the verified version-controlled Power BI deliverable is **`powerbi/FoodPulse.pbip`**, not a legacy binary `.pbix`.

---

## 4. License Compatibility Recommendation
- **Original Code & Documentation (FoodPulse Python, SQL, TMDL/PBIR, Docs):** Recommend adding an **MIT License** (or **Apache-2.0**) in a dedicated `LICENSE` file **only after explicit repository owner approval** — compatible with all Python dependencies (`pandas`/`numpy`/`scipy` BSD-3, `psycopg` LGPL-3, `matplotlib` PSF/BSD, `openpyxl` MIT, `pytest` MIT) and PostgreSQL (`PostgreSQL License`).
- **External Source Dataset (`thesohanur/restaurant-and-food-delivery-relational-database`):** Excluded from this repository (`data/raw/` ignored). Retain explicit Kaggle attribution and mark the external dataset's own license as governed by its Kaggle listing (marked unverified in `docs/DATA_DOWNLOAD_REPORT.md` — never re-license the third-party dataset under FoodPulse's code license).
- *No `LICENSE` file was invented or added automatically during Phase 6.1.*
