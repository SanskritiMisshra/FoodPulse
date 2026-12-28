# FoodPulse — GitHub Public Release Checklist

**Target Repository:** `https://github.com/SanskritiMisshra/FoodPulse`  
**Audit Date:** `2026-12-28`  
**Pre-Push Verdict:** **APPROVED FOR GITHUB PUBLICATION (WITH DOCUMENTED NON-BLOCKING PORTABILITY & LICENSE NOTES)**

---

## 1. Mandatory Pre-Push Safety Checklist

- [x] **Zero real secrets in candidate tree:** Exact `.env` password scan = `0` hits; Kaggle/GitHub/AWS/private-key scan = `0` hits ([PHASE_6_SECURITY_REPORT.md](file:///d:/FoodPulse/docs/PHASE_6_SECURITY_REPORT.md)).
- [x] **Zero customer PII in candidate tree:** Verified across `docs/`, `reports/`, `excel/`, `notebooks/`, `src/`, `powerbi/`, and `tests/`.
- [x] **`.env` excluded, `.env.example` included:** Verified in [.gitignore](file:///d:/FoodPulse/.gitignore) and [.env.example](file:///d:/FoodPulse/.env.example).
- [x] **Raw datasets & archives excluded:** `data/raw/`, `data/interim/`, `data/processed/`, `*.zip` (`1,390.17 MiB`) ignored.
- [x] **PostgreSQL cluster, logs & dumps excluded:** `pgdata/`, `pg_logs/`, `backups/`, `*.dump`, `*.log` (`8,091.73 MiB`) ignored.
- [x] **Power BI local caches excluded while source `.pbip` preserved:** `**/.pbi/` (`105.77 MiB` `cache.abf`) and `reports/phase_5/backups/` ignored; `FoodPulse.pbip`, TMDL v4.0 (`15` tables, `55` measures), and PBIR v2.0 (`6` pages + `2` drill-through + `6` bookmarks) preserved cleanly.
- [x] **No oversized files (`>= 2 MiB`):** `0` candidate files `>= 2 MiB`; entire repository payload `~9.7 MiB` across `~522` files.
- [x] **README release readiness:** Contains architecture diagram, tech stack, verified executive KPIs, all `6` genuine Power BI Desktop screenshots, dataset attribution & simulated-data disclosures, `.pbip` deliverable disclosure, SQL order (`01`–`10`), setup steps, and test commands.
- [x] **Python dependencies complete:** `pyproject.toml` updated with `psycopg[binary]`, `python-dotenv`, `jupyter`, and `ipykernel`.
- [x] **Automated tests passing:** Full `pytest -v tests` suite verified (`30 / 30` passing).

---

## 2. Non-Blocking Post-Release Recommendations
1. **License Selection:** Add a `LICENSE` file (recommended: **MIT License** for original FoodPulse code/docs, explicitly keeping the external Kaggle dataset separate under its own listing terms) once you choose your preferred license.
2. **Kaggle Token Hygiene:** Rotate/revoke any Kaggle API token previously shared in chat via Kaggle Account Settings (zero copies exist in this repository).
3. **Cross-Machine Path Parameterization (Optional Future Enhancement):** Parameterize `D:\FoodPulse` / `D:\Temp` defaults in `src/foodpulse/bi/` and `scripts/pg_*.ps1` via environment variables if deploying on non-`D:` Windows drives.
