# FoodPulse — PostgreSQL 17 Setup, Security & Operations Guide (Phase 2)

**Installed Version:** `PostgreSQL 17.12 on x86_64-windows` (official EnterpriseDB Windows x64 portable binaries; official SHA-256 checksum verified)  
**Install Location (Strictly on `D:` Drive):** `D:\PostgreSQL\17\pgsql\bin`  
**Cluster Data Directory (`PGDATA`):** `D:\FoodPulse\pgdata`  
**Logs & Backups (Strictly on `D:` Drive):** `D:\FoodPulse\pg_logs` · `D:\FoodPulse\backups`

---

## 1. Installation Architecture & `D:` Drive Isolation

Because system drive `C:` had minimal free disk space (`<0.35 GiB`), PostgreSQL 17.12 was installed via the official EnterpriseDB portable `.zip` archive directly onto `D:\PostgreSQL\17\` (`210+ GiB` free), avoiding any `C:` installer extraction footprint or Docker/WSL2 `C:` virtual disks.

### Reproducible Setup Commands (PowerShell)
1. **Extract Official EDB PostgreSQL 17.12 Binaries to `D:\PostgreSQL\17\`** (verified against official `.sha256`).
2. **Initialize Cluster (`PGDATA` on `D:`):**
   ```powershell
   D:\PostgreSQL\17\pgsql\bin\initdb.exe -D D:\FoodPulse\pgdata -U postgres --encoding=UTF8 --locale=C --auth=scram-sha-256 --pwprompt
   ```
3. **Configure `D:\FoodPulse\pgdata\postgresql.conf`:**
   ```ini
   listen_addresses = 'localhost'
   port = 5432
   max_connections = 50
   shared_buffers = '1GB'
   effective_cache_size = '4GB'
   work_mem = '64MB'
   maintenance_work_mem = '512MB'
   max_wal_size = '4GB'
   checkpoint_completion_target = 0.9
   logging_collector = on
   log_directory = 'D:/FoodPulse/pg_logs'
   log_filename = 'postgresql-%Y-%m-%d.log'
   log_min_duration_statement = 2000
   ```
4. **Start & Stop Helper Scripts:**
   - Start cluster: `.\scripts\pg_start.ps1`
   - Stop cluster: `.\scripts\pg_stop.ps1`
   - Check status: `D:\PostgreSQL\17\pgsql\bin\pg_ctl.exe -D D:\FoodPulse\pgdata status`

---

## 2. Database, Schemas & Least-Privilege Role Model

- **Database:** `foodpulse` (`ENCODING = 'UTF8'`, `TEMPLATE = template0`, owner = `foodpulse_admin`).
- **Four Schemas (`sql/00_create_schemas_and_audit.sql`):**
  - `raw` — Source-faithful imported tables (`44` tables, `23` ENUMs, `14,486,962` rows).
  - `staging` — Reserved for Phase 3 typed/quality-flagged transformations (empty in Phase 2).
  - `analytics` — Reserved for Phase 4 conformed Star Schema (7 essential dimensions + 4 essential facts; empty in Phase 2).
  - `audit` — Operational ingestion batch & per-table load logs (`audit.etl_load_batches`, `audit.etl_load_table_logs`).

### Least-Privilege Roles (SCRAM-SHA-256 Authentication)
| Role | Privileges | Purpose | Verified Security Control |
|---|---|---|---|
| `postgres` | Superuser | Initial cluster/role bootstrap only | Not used by ETL or BI applications |
| `foodpulse_admin` | `LOGIN CREATEDB`, owner of `foodpulse` and all 4 schemas | Schema DDL, constraint creation, `pg_dump` / `pg_restore` | Non-superuser (cannot run `WITH (FORCE)` terminate on other roles) |
| `foodpulse_etl` | `CONNECT`, `USAGE/CREATE` & DML on `raw`, `staging`, `analytics`, `audit` | Python ETL / `COPY` loaders | Cannot drop database or alter cluster roles |
| `foodpulse_bi_ro` | `CONNECT`, `USAGE` + `SELECT` on **`analytics` ONLY** | Power BI & read-only SQL analytics | **Verified blocked (`InsufficientPrivilege`) from `raw.customers` PII** |

---

## 3. Environment Variables & Secret Hygiene

- Template committed to Git: [.env.example](../.env.example) (placeholders only).
- Real local passwords stored **exclusively** in local `.env` (cryptographically generated; ignored by [.gitignore](../.gitignore) alongside `pgdata/`, `pg_logs/`, `backups/`, `*.dump`).
- Python driver: `psycopg 3.3.11` (`psycopg[binary]`) installed in `D:\FoodPulse\.venv`.
- Connection configuration (`src/foodpulse/warehouse/config.py`) masks all passwords in `repr()` and log summaries (`postgresql://foodpulse_admin:***@localhost:5432/foodpulse`).

---

## 4. Backup & Recovery Commands (`D:\FoodPulse\backups\`)

### Create Compressed Custom-Format Backup (`-Fc`)
```powershell
# Set PGPASSWORD from local .env in-session (never pass password on CLI)
D:\PostgreSQL\17\pgsql\bin\pg_dump.exe -h localhost -p 5432 -U foodpulse_admin -d foodpulse -Fc -Z 6 -f D:\FoodPulse\backups\foodpulse_phase2.dump
```
### Restore Into a Clean Database (`pg_restore`)
```powershell
D:\PostgreSQL\17\pgsql\bin\psql.exe -h localhost -p 5432 -U foodpulse_admin -d postgres -c "CREATE DATABASE foodpulse_restore OWNER foodpulse_admin;"
D:\PostgreSQL\17\pgsql\bin\pg_restore.exe -h localhost -p 5432 -U foodpulse_admin -d foodpulse_restore -j 4 --no-owner D:\FoodPulse\backups\foodpulse_phase2.dump
```
### Verified Backup & Restore Drill Result (`reports/phase_2/backup_restore_report.json`)
- **Backup File:** `D:\FoodPulse\backups\foodpulse_phase2_20261228_030737.dump` (`180.18 MiB`, created in `95.56s` — `15.2×` compression vs `2,744 MB` indexed DB!).
- **Restore Test (`foodpulse_restore_test`):** Restored in `120.4s` (`-j 4`), independently verified **`44` tables**, **`14,486,962` exact rows**, **`127` validated constraints**, **`999,950` completed orders**, **`1,062,487,854.00` BDT Net Merchandise Revenue**, and **`1,147,560,246.47` BDT Gross Billed**, then cleanly dropped `foodpulse_restore_test`.
