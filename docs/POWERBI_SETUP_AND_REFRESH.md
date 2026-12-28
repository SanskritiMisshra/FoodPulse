# FoodPulse — Power BI Connection, Setup & Refresh Guide

## 1. Prerequisites
- **Power BI Desktop x64:** v2.161.851.0 (installed at `D:\Program Files\Microsoft Power BI Desktop\bin\PBIDesktop.exe`; includes bundled `Npgsql.dll v4.0.17.0` — no separate driver install required).
- **PostgreSQL 17:** Running locally on `localhost:5432`, cluster `D:\FoodPulse\pgdata`, database `foodpulse`.
- **Least-Privilege BI Role:** `foodpulse_bi_ro` (read-only `SELECT` on the `22` objects in `analytics.*`; zero access to `raw`, `staging`, or `audit`; zero write privileges). Password is stored locally in Git-ignored `D:\FoodPulse\.env` (`PG_BI_PASSWORD`) and never committed to source control.

---

## 2. Opening the Report
1. Verify PostgreSQL 17 is running (`pg_ctl -D D:\FoodPulse\pgdata status`).
2. Open the Power BI Project directly:
   ```powershell
   & "D:\Program Files\Microsoft Power BI Desktop\bin\PBIDesktop.exe" "D:\FoodPulse\powerbi\FoodPulse.pbip"
   ```
3. All `5,247,403` refreshed fact rows and `5,476` dimension rows load immediately from the local compressed VertiPaq cache (`D:\FoodPulse\powerbi\FoodPulse.SemanticModel\.pbi\cache.abf`, `105.77 MiB`).

---

## 3. First-Time Authentication & Manual Refresh
1. Click **Home → Refresh**.
2. On first connection from a new Windows profile, select **Database** credentials:
   - **Server:** `localhost:5432`
   - **Database:** `foodpulse`
   - **User name:** `foodpulse_bi_ro`
   - **Password:** value of `PG_BI_PASSWORD` from local `D:\FoodPulse\.env`
3. If prompted *"We were unable to connect to the data source using an encrypted connection"* (local PostgreSQL runs with `ssl = off` on loopback `127.0.0.1`), click **OK** to proceed unencrypted on localhost.
4. Wait ~45–60 seconds for full Import Mode reload (`0` errors expected), then press **Ctrl+S** to persist the refreshed `cache.abf`.

---

## 4. Note on PBIP (PBIR v2.0 + TMDL v4.0) vs. Legacy `.pbix`
- Power BI Desktop v2.161 automatically uses the **PBIR v2.0 enhanced report format** (`definition.pbir` v4.0 / `version.json` 2.0.0) and **TMDL v4.0** for version-controlled Power BI Projects (`FoodPulse.pbip`), storing the compressed VertiPaq data cache in `FoodPulse.SemanticModel\.pbi\cache.abf`.
- In Power BI Desktop v2.161, saving a PBIR v2.0 project saves the `.pbip` folder structure cleanly for Git diffs and automated testing (`tests/bi/test_phase5_bi.py`). If single-file `.pbix` distribution is later desired for external sharing, publish the PBIP to Power BI Service / Fabric and download as `.pbix`, or disable the PBIR enhanced preview feature before saving.

---

## 5. Re-Running Independent Live DAX Validation
With `FoodPulse.pbip` open in Power BI Desktop:
```powershell
$env:PYTHONPATH = "d:\FoodPulse\src"
& "D:\FoodPulse\.venv\Scripts\python.exe" -m foodpulse.bi.validate_powerbi_dax
```
This script discovers the active local `msmdsrv.exe` port, executes all live DAX `EVALUATE` batches via Microsoft's bundled `Microsoft.PowerBI.AdomdClient.dll`, and reconciles `330` checks against PostgreSQL (`foodpulse_bi_ro`).
