# FoodPulse — Phase 2 Readiness Plan: PostgreSQL Foundation on `D:` Drive

**Status:** Planning Specification Only (PostgreSQL has **NOT** been installed or configured yet; awaiting Phase 1 Final Gate approval).  
**Environment Verified (Read-Only, 2026-12-28):** `psql`, `pg_ctl`, `initdb`, and `docker` are **not** currently installed; `C:` has **`0.31 GiB` free** (critical constraint), while `D:` has **`218.89 GiB` free**.

---

## 1. PostgreSQL Installation & Configuration Strictly on `D:` Drive

Because `C:` only has `0.31 GiB` free, **do NOT run a standard `C:` installer or Docker Desktop on `C:`** (temporary installer extraction and WSL2 virtual disks would exhaust `C:`).

### Recommended Installation Method — Portable EDB PostgreSQL 16/17 Binaries on `D:`
1. Download the official EnterpriseDB PostgreSQL Windows x86-64 **binaries archive (`.zip`)** directly to `D:\PostgreSQL\` (requires ~350 MB unpacked; zero `C:` installer temp footprint).
2. Extract binaries to:
   - `D:\PostgreSQL\17\bin\` (`initdb.exe`, `pg_ctl.exe`, `psql.exe`, `pg_dump.exe`, `pg_restore.exe`)
3. Initialize the cluster data directory strictly on `D:` (`~3–5 GB` expected after loading & indexing):
   ```powershell
   $env:PGDATA = "D:\FoodPulse\pgdata"
   D:\PostgreSQL\17\bin\initdb.exe -D D:\FoodPulse\pgdata -U postgres --encoding=UTF8 --locale=C --auth=scram-sha-256 --pwprompt
   ```
4. Configure `D:\FoodPulse\pgdata\postgresql.conf` before startup:
   - `listen_addresses = 'localhost'` (local loopback only — never expose `0.0.0.0`)
   - `port = 5432`
   - `log_directory = 'D:/FoodPulse/pg_logs'`
   - `temp_tablespaces` / `stats_temp_directory` on `D:` (keep temp sort/hash spill files off `C:`)
5. Start/stop cleanly via `pg_ctl.exe -D D:\FoodPulse\pgdata -l D:\FoodPulse\pg_logs\postgres.log start|stop` (or register an optional Windows service pointing to `D:\FoodPulse\pgdata`).
6. Add `D:\FoodPulse\pgdata/` and `D:\FoodPulse\backups/` to `.gitignore` so database files and dumps can never be committed.
7. *(Alternative if user prefers GUI installer)*: Free at least `5–10 GiB` on `C:` first, then install EDB PostgreSQL with both **Installation Directory** (`D:\PostgreSQL\17`) and **Data Directory** (`D:\FoodPulse\pgdata`) explicitly set to `D:`.

---

## 2. Database Creation, Roles & Connection Management

Create a dedicated database `foodpulse` with three isolated schemas and least-privilege roles:
- **Database:** `foodpulse` (`ENCODING 'UTF8'`, `TEMPLATE template0`)
- **Schemas:**
  - `raw` — source-faithful CSV landing tables + ingestion audit metadata (`raw.etl_load_batches`)
  - `staging` — Phase 3 typed, standardized, quality-flagged tables (`dq_*` columns, zero silent row drops)
  - `analytics` — Phase 4 conformed Star Schema preserving the **7 Essential Dimensions + 4 Essential Facts** (plus optional tables)
- **Least-Privilege Roles:**
  - `foodpulse_admin` (schema DDL owner, local use only)
  - `foodpulse_etl` (`USAGE, CREATE` on `raw`/`staging`/`analytics`; `INSERT/TRUNCATE/SELECT` on `raw`/`staging`/`analytics`)
  - `foodpulse_bi_ro` (`USAGE` on `analytics` only; `SELECT` on `analytics.*` tables/views only — used by Power BI & ad-hoc SQL so BI cannot touch PII in `raw` or mutate tables!)
- **Python Connection Management:** Install `psycopg[binary]` (psycopg 3) and `SQLAlchemy` into `D:\FoodPulse\.venv` (with `PIP_CACHE_DIR` & `TEMP` on `D:`). Centralize connection pooling and context managers in `src/foodpulse/warehouse/db.py` reading strictly from `.env`.

---

## 3. Raw Schema Design & Table Loading Scope

### Preserving the Approved Phase 0 Essential Star Schema
Phase 2 creates the `raw` foundation supporting the validated **7 Essential Dimensions + 4 Essential Facts** (from [DIMENSIONAL_MODEL_PROPOSAL.md](DIMENSIONAL_MODEL_PROPOSAL.md)):
- **7 Essential Dimensions:** `dim_date`, `dim_branch`, `dim_customer` (PII & stale `loyalty_balance` excluded), `dim_product` (`products` ⋈ `categories`), `dim_delivery_zone`, `dim_payment_method`, `dim_coupon` (stale `used_count` excluded).
- **4 Essential Facts:** `fact_order`, `fact_order_item`, `fact_payment` (with pre-aggregated `refunds`), `fact_review`.
- **Optional (Downgraded / Phase 2+):** `dim_delivery_agent` + `fact_delivery` (dispatch volume only; constant `45.0`-min duration flagged) and `fact_order_status_history` (`6.55M` rows).

### Raw Table Scope Options (Default vs. Full Archive)
- **Recommended Default Load (`--scope core`, 16 tables — `5,809,359` rows, ~`584 MiB` CSV):** `branches`, `holidays`, `categories`, `products`, `customers`, `customer_addresses`, `delivery_zones`, `users`, `delivery_personnel`, `coupons`, `orders`, `order_items`, `payments`, `refunds`, `deliveries`, `reviews` *(plus `coupon_redemptions` as 17th audit table = `6,195,886` rows)*.
- **Full-Archive Capability (`--scope all`, 44 tables — `14,486,962` rows, `1,220.30 MiB` CSV):** Supported cleanly via the same automated `COPY` loader if full OLTP archival is desired, while keeping auth/security tables (`auth_tokens`, `otp_verifications`, `password_resets`) restricted to `raw` only and **never** promoted to `analytics`.

### Load Metadata & Idempotency Contract
- Maintain `raw.etl_load_batches (batch_id BIGSERIAL PRIMARY KEY, loaded_at TIMESTAMPTZ, scope TEXT, git_commit TEXT, status TEXT)` and `raw.etl_load_audit (batch_id, table_name, source_file, source_sha256, expected_rows, loaded_rows, duration_sec, status)`.
- Append `_batch_id BIGINT`, `_source_file TEXT`, `_loaded_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP` columns to every `raw.*` table (populated cleanly after `COPY` or via staging temp table / column-list `COPY`).
- **Idempotency Rule:** Each table reload executes inside a single transaction: `TRUNCATE TABLE raw.<table>;` followed by `COPY raw.<table> (<csv_columns>) FROM STDIN WITH (FORMAT csv, HEADER true, ENCODING 'UTF8');` and metadata update—guaranteeing safe, deterministic reruns with **zero duplicate rows**.

---

## 4. CSV Import Strategy for up to `14.48M` Rows

Never use row-by-row `INSERT` or `pandas.to_sql()` default inserts for million-row tables. Use PostgreSQL native binary/CSV **`COPY` streaming via `psycopg` 3**:

```python
with conn.cursor().copy(f"COPY raw.{table} ({col_list}) FROM STDIN WITH (FORMAT csv, HEADER true)") as copy:
    with open(csv_path, "rb") as f:
        while chunk := f.read(4 * 1024 * 1024):  # 4 MiB streaming buffer
            copy.write(chunk)
```

- **Memory Footprint:** Constant `~4 MiB` RAM regardless of file size (handles `order_status_history.csv`'s `503.46 MiB` / `6.55M` rows effortlessly).
- **Expected Throughput on Local `D:` SSD:** `~100k–250k` rows/sec → **~30–60 seconds** for the 16 Core tables (`5.81M` rows) and **~2–3 minutes** for all 44 tables (`14.49M` rows).
- **Load Ordering:** Load parent reference tables first (`branches`, `categories`, `delivery_zones`, `customers`, `products`, `coupons`, `users`), then core transactional tables (`orders`, `order_items`, `payments`, `refunds`, `deliveries`, `reviews`, `coupon_redemptions`), then optional event tables (`order_status_history`).

---

## 5. Data Types, Constraints, Primary Keys & Foreign Keys

### Data Type Standards
- **Monetary fields (`subtotal`, `discount_amount`, `coupon_discount`, `delivery_fee`, `tax`, `total_amount`, `unit_price`, `amount`):** Strictly **`NUMERIC(12,2)`** (never `FLOAT` or `DOUBLE PRECISION`) to guarantee exact paisa/cent reconciliation.
- **Identifiers:** `INTEGER` / `BIGINT` matching source `SERIAL` IDs (do **not** regenerate sequence IDs in `raw`; preserve exact source `id` values).
- **Timestamps:** `TIMESTAMP WITHOUT TIME ZONE` in `raw` (preserving observed timezone-naive strings faithfully without fabricating UTC offsets); document presumed `Asia/Dhaka` local time in metadata.
- **Reserved Keyword Safety:** Quote `"group"` in `raw.settings` (or rename to `setting_group` in `staging`).
- **Categorical / Enum fields:** Store as `TEXT`/`VARCHAR` in `raw` (so future unexpected values never abort raw ingestion), then validate and cast/constrain in `staging`.

### Key & Constraint Enforcement Strategy (By Layer)
| Layer | Primary Keys | Foreign Keys | CHECK / UNIQUE Constraints | Rationale |
|---|---|---|---|---|
| **`raw`** | **Deferred / None during `COPY`** (optional PK added *after* load or verified by reconciliation SQL) | **None** | **None** | Raw preserves source faithfully; bad future rows must land in `raw` and be quarantined in `staging`, not crash bulk ingestion. |
| **`staging`** *(Phase 3)* | Enforced `PRIMARY KEY (id)` | Verified via reconciliation queries + DQ flags | `CHECK (rating BETWEEN 1 AND 5)`, `dq_invalid_channel_status`, `is_completed_order_review` | Enforces Phase 0's `44/44` PK & `60/60` FK integrity with explicit quality flags (zero silent deletions). |
| **`analytics`** *(Phase 4)* | Surrogate `PRIMARY KEY` on all 7 dims & 4 facts | Enforced `FOREIGN KEY` from every fact to conformed dims | `UNIQUE` business keys on dims; `NOT NULL` on required measures & FKs | Guarantees Power BI star-schema integrity and prevents join multiplication. |

---

## 6. Import Validation & Row-Count Reconciliation

Every Phase 2 load must automatically execute a reconciliation script (`sql/02_reconcile_raw_load.sql`) and fail loudly if **any** check fails:
1. **Exact Row-Count Parity:** `COUNT(*)` in `raw.<table>` == exact verified CSV row count from `reports/phase_0/source_inventory.csv` (`0` discrepancy on every loaded table).
2. **Exact Financial Parity (`0.00 BDT` Tolerance):** Recompute directly in PostgreSQL on `raw.orders`, `raw.order_items`, `raw.payments`, and `raw.refunds` and assert exact match to Phase 0 / Phase 1 benchmarks:
   - `raw.orders`: `1,000,000` total (`999,950` completed, `40` in-flight, `10` cancelled)
   - `SUM(subtotal - coupon_discount)` (`status='completed'`) == **`1,062,487,854.00`**
   - `SUM(total_amount)` (`status='completed'`) == **`1,147,560,246.47`** == `SUM(payments.amount) WHERE status='paid'`
   - `SUM(order_items.subtotal)` (completed orders) == **`1,088,953,920.00`**
3. **Null & Duplicate Spot Check:** Verify `0` NULL PKs and `0` duplicate PKs in `raw`.
4. **Rerun Idempotency Test:** Run the loader **twice** back-to-back and prove row counts and financial totals remain identical (no row doubling).

---

## 7. Indexing Strategy (Post-Load & Evidence-Driven)

1. **Always Build Indexes *After* Bulk `COPY`:** Creating B-tree indexes after loading `1M–6.55M` rows is `3–5×` faster and produces compact, unfragmented index pages.
2. **Avoid Source DDL's 7 Redundant Unique Indexes:** Do not duplicate `UNIQUE` constraints with separate `CREATE UNIQUE INDEX` statements (caught in Phase 0 `SCHEMA_DIFFERENCES.md`).
3. **Phase 2 Minimal `raw` Indexes:** Only primary-key lookup indexes on `raw.orders(id)`, `raw.order_items(order_id)`, `raw.payments(order_id)`, `raw.deliveries(order_id)`, `raw.reviews(order_id)` if needed for Phase 3 staging joins.
4. **Phase 4 `analytics` Workload Indexes (Guided by `EXPLAIN ANALYZE`):** Composite indexes aligned to actual BI queries (e.g., `fact_order(status, placed_date_key, branch_sk)`, `fact_order_item(product_sk, placed_date_key)`, `fact_payment(payment_status, payment_method_sk)`), keeping before/after `EXPLAIN ANALYZE` plans as evidence.

---

## 8. Backup & Recovery Strategy

- **Logical Backups on `D:`:** Store compressed custom-format backups in `D:\FoodPulse\backups\` (Git-ignored):
  ```powershell
  D:\PostgreSQL\17\bin\pg_dump.exe -U foodpulse_admin -d foodpulse -Fc -Z 6 -f D:\FoodPulse\backups\foodpulse_phase2_YYYYMMDD.dump
  ```
- **Recovery Drill Verification:** Test restoring into a scratch database (`foodpulse_restore_test`) via `pg_restore` and verify row counts match before dropping the scratch DB.
- **Deterministic Rebuild:** Because `data/raw/` is immutable and all DDL + loaders live in Git (`sql/` + `src/foodpulse/warehouse/`), the entire database can also be rebuilt deterministically from scratch in <3 minutes.

---

## 9. Environment Variables & Secret Management

- Commit **only** `.env.example` (placeholder values, zero secrets):
  ```dotenv
  PGHOST=localhost
  PGPORT=5432
  PGDATABASE=foodpulse
  PGUSER=foodpulse_etl
  PGPASSWORD=CHANGE_ME_LOCAL_ONLY
  PGDATA=D:\FoodPulse\pgdata
  FOODPULSE_RAW_DIR=D:\FoodPulse\data\raw\extracted\dataset
  ```
- Keep real local passwords exclusively in `.env` (already ignored in `.gitignore`).
- Never print `PGPASSWORD` or full DSN strings in logs, notebooks, test outputs, or Markdown reports.

---

## 10. Performance Considerations for `14.48M` Rows on Local Windows Hardware

- **Bulk Load Session Settings (`SET LOCAL` inside loader transactions):**
  - `SET synchronous_commit = off;` (safe for idempotent reloadable raw loads; speeds up WAL flush significantly)
  - `SET maintenance_work_mem = '512MB';` (accelerates post-load index builds)
  - `SET work_mem = '64MB';` (prevents unnecessary disk sorts during Phase 3/4 aggregations)
- **PostgreSQL `postgresql.conf` Baselines (assuming 8–16 GB laptop RAM):**
  - `shared_buffers = 1GB` (or 25% RAM up to 2GB on Windows)
  - `effective_cache_size = 4GB`
  - `max_wal_size = 4GB` (reduces checkpoint stalls during 14.48M-row `COPY`)
- **Post-Load Maintenance:** Run `VACUUM ANALYZE;` on every loaded table immediately after `COPY` + index creation so the PostgreSQL query planner has exact table/column statistics.
