# FoodPulse — Phase 6.1 Reproducibility Audit Report

**Audit Date:** `2026-12-28`  
**Objective:** Verify whether a new developer cloning the repository on a clean machine can reproduce the entire FoodPulse pipeline (Phases 0–5) from scratch without guessing hidden steps.

---

## 1. End-to-End Reproduction Path Assessment

| Stage | Reproducible? | Entry Point / Artifacts | Verified Status & Findings |
|---|---|---|---|
| **1. Python Environment** | **Yes** | `pyproject.toml` (`pip install -e ".[dev]"`) | **Remediated in Phase 6.1:** Added previously missing runtime/dev dependencies (`psycopg[binary]`, `python-dotenv`, `jupyter`, `ipykernel`), fixed `readme = "README.md"`, and fixed UTF-8 em-dash encoding. |
| **2. Kaggle Dataset Acquisition** | **Yes** | `README.md`, `docs/DATA_DOWNLOAD_REPORT.md` | Official Kaggle slug `thesohanur/restaurant-and-food-delivery-relational-database` and target path `data/raw/extracted/dataset/` clearly documented. |
| **3. PostgreSQL 17 Configuration** | **Yes (with Windows path note)** | `.env.example`, `docs/POSTGRESQL_SETUP.md`, `scripts/pg_start.ps1` | Clear role separation (`foodpulse_admin`, `foodpulse_etl`, `foodpulse_bi_ro`) and schema setup (`raw`, `staging`, `analytics`, `audit`). |
| **4. Raw Schema & Bulk COPY (Phase 2)** | **Yes** | `sql/01`–`03`, `python -m foodpulse.warehouse.run_phase2` | Streaming `COPY` of 44 tables (`14,486,962` rows) with exact `NUMERIC` typing and post-load reconciliation. |
| **5. Staging & DQ Quarantine (Phase 3)** | **Yes** | `sql/04`–`05`, `python -m foodpulse.staging.run_phase3` | Idempotent `raw → staging → validation` (`6,195,886` rows, `45` soft-quarantined, `0` hard rejects). |
| **6. Star Schema & BI Views (Phase 4)** | **Yes** | `sql/06`–`10`, `python -m foodpulse.warehouse.run_phase4` | Idempotent load of 9 conformed dims + 4 essential facts (`5,247,403` rows) + 9 BI views + W-02/W-03 hardening. |
| **7. Power BI Project (Phase 5)** | **Yes (Windows Desktop)** | `powerbi/FoodPulse.pbip`, `docs/POWERBI_SETUP_AND_REFRESH.md` | Opens cleanly in Power BI Desktop x64 (`v2.161+`) and refreshes from `localhost:5432` / `foodpulse` via `foodpulse_bi_ro`. |
| **8. Automated Test Suite** | **Yes** | `pytest -v tests` (`30` tests across Phases 0–5) | Runs cleanly (`30/30` passed) once local PostgreSQL and `.env` are configured; unit tests (`tests/profiling/`, `tests/bi/` static checks) run standalone. |

---

## 2. Documented Portability & Hardcoded Local Path Audit (Non-Blocking Warnings)

Our automated scanner detected `24` files containing Windows `D:\FoodPulse` / `D:\PostgreSQL` / `D:\Temp` references:
- **Historical Audit & Gate Reports (`13` files in `docs/`):** Intentionally record exact paths where audits were executed (e.g., `docs/ENVIRONMENT_RELOCATION_LOG.md`, `docs/PHASE_2_FINAL_GATE.md`). Preserved unchanged per historical-report immutability rules.
- **Configuration & Helper Scripts (`11` files):**
  - `.env.example`, `scripts/pg_start.ps1`, `scripts/pg_stop.ps1`, `src/foodpulse/warehouse/config.py`: Use `D:\FoodPulse` / `D:\PostgreSQL\17\pgsql\bin` as Windows defaults, overridable via `.env` environment variables (`PGDATA`, `PGBIN`, `FOODPULSE_RAW_DIR`, `PGHOST`, `PGPORT`, `PGDATABASE`).
  - `src/foodpulse/bi/` (`build_pbip.py`, `build_premium_report.py`, `validate_powerbi_dax.py`, `pbi_window_tools.ps1`) & `tests/bi/test_phase5_bi.py`: Target Windows Power BI Desktop x64 (`D:\Program Files\Microsoft Power BI Desktop\bin\Microsoft.PowerBI.AdomdClient.dll`, `D:\FoodPulse`, `D:\Temp`) because Power BI Desktop is Windows-only. A future developer cloning into another directory can update those default `Path(...)` constants or pass arguments directly.
- **No Machine-Locked Secrets:** Every database connection reads credentials exclusively from `.env` / OS environment variables.

---

## 3. Reproducibility Verdict
**APPROVED WITH DOCUMENTED PORTABILITY WARNINGS:** All pipeline stages (Phases 0–5) are end-to-end reproducible from source code, ordered SQL (`01`–`10`), `.env.example`, `pyproject.toml`, and `powerbi/FoodPulse.pbip`. Windows-specific default paths in Phase 5 BI helpers and local PostgreSQL scripts are clearly documented for cross-machine adopters.
