# FoodPulse — PostgreSQL Bulk Import Report (Phase 2)

**Loader Module:** `src/foodpulse/warehouse/loader.py` (`python -m foodpulse.warehouse.run_phase2`)  
**Machine-Readable Log:** [import_report.csv](../reports/phase_2/import_report.csv) · Database Audit Tables: `audit.etl_load_batches`, `audit.etl_load_table_logs`

---

## 1. Ingestion Architecture & Execution Summary

- **Method:** Streaming `psycopg` 3 `cursor.copy()` (`COPY raw.<table> (<csv_cols>) FROM STDIN WITH (FORMAT csv, HEADER true, NULL '', ENCODING 'UTF8')`) using a constant **4 MiB** read buffer (zero full-CSV RAM loading).
- **Transaction & WAL Optimization:** `SET LOCAL synchronous_commit = off` inside each table load transaction + `_batch_id` populated via column `DEFAULT` during `COPY` (eliminating post-load `UPDATE` bloat).
- **Batch 1 (Full 44-Table Load):**
  - **Tables Loaded:** **`44 / 44`** (`100%` `SUCCESS`)
  - **Total Rows Loaded:** **`14,486,962`** (exact match to source CSVs; `0` rejected/dropped rows)
  - **Total Source CSV Volume:** `1,220.26 MiB` (`1.280 GB` decimal)
  - **Total Wall-Clock Import Duration:** **`114.233 seconds`** (`1 min 54 sec`)
  - **Aggregate Ingestion Throughput:** **`126,819 rows/sec`**
- **Batch 2 (Idempotent Rerun Verification):**
  - Re-ran single-table load on `raw.settings` (`--steps load --tables settings`): completed in **`0.184s`**, exact **`10` rows** (`0` duplicates, proving clean idempotency).

---

## 2. Per-Table Import Performance (Top 15 Largest Tables — Batch 1)

| # | Table (`raw.*`) | Source CSV (MiB) | Expected Rows | Loaded Rows | Duration (s) | Throughput (rows/s) | Status |
|---:|---|---:|---:|---:|---:|---:|---|
| 1 | `order_status_history` | 503.46 | 6,550,136 | 6,550,136 | 42.346 | 154,682 | **SUCCESS** |
| 2 | `order_items` | 111.87 | 2,498,660 | 2,498,660 | 11.234 | 222,415 | **SUCCESS** |
| 3 | `delivery_tracking` | 86.78 | 1,650,735 | 1,650,735 | 10.996 | 150,115 | **SUCCESS** |
| 4 | `orders` | 255.72 | 1,000,000 | 1,000,000 | 23.224 | 43,058 | **SUCCESS** |
| 5 | `payments` | 89.72 | 1,000,000 | 1,000,000 | 10.138 | 98,640 | **SUCCESS** |
| 6 | `reviews` | 55.03 | 748,743 | 748,743 | 4.694 | 159,521 | **SUCCESS** |
| 7 | `deliveries` | 86.31 | 550,245 | 550,245 | 7.211 | 76,305 | **SUCCESS** |
| 8 | `coupon_redemptions` | 17.58 | 386,527 | 386,527 | 2.319 | 166,695 | **SUCCESS** |
| 9 | `notifications` | 8.07 | 50,030 | 50,030 | 0.539 | 92,784 | **SUCCESS** |
| 10 | `activity_logs` | 2.10 | 15,010 | 15,010 | 0.155 | 96,599 | **SUCCESS** |
| 11 | `favorites` | 0.32 | 10,000 | 10,000 | 0.059 | 170,339 | **SUCCESS** |
| 12 | `customer_addresses` | 1.15 | 6,627 | 6,627 | 0.079 | 83,496 | **SUCCESS** |
| 13 | `ticket_messages` | 0.51 | 5,218 | 5,218 | 0.046 | 113,222 | **SUCCESS** |
| 14 | `customers` | 0.91 | 5,000 | 5,000 | 0.068 | 73,529 | **SUCCESS** |
| 15 | `loyalty_transactions` | 0.30 | 5,000 | 5,000 | 0.042 | 120,108 | **SUCCESS** |
| — | *Remaining 29 tables* | *0.43* | *5,031* | *5,031* | *~1.08* | — | **SUCCESS** |
| **Total** | **All 44 Tables** | **1,220.26** | **14,486,962** | **14,486,962** | **114.233** | **126,819** | **SUCCESS** |

Complete 44-table log: [import_report.csv](../reports/phase_2/import_report.csv).

---

## 3. Partial-Failure Recovery & Idempotent Rerun Procedure

1. **Inspect Failure in Audit Log:** Query `SELECT table_name, status, error_message FROM audit.etl_load_table_logs WHERE batch_id = <id> AND status <> 'SUCCESS';`.
2. **Targeted Recovery Reload (No Full Reload Required):**
   ```powershell
   $env:PYTHONPATH = "d:\FoodPulse\src"
   D:\FoodPulse\.venv\Scripts\python.exe -m foodpulse.warehouse.run_phase2 --steps load --tables <failed_table_1>,<failed_table_2>
   ```
   Each table runs in its own atomic transaction (`TRUNCATE + COPY + COUNT(*) + audit log`); failed tables roll back cleanly without leaving partial data.
3. **Full Clean Rebuild (Fastest for All 44 Tables):**
   ```powershell
   D:\FoodPulse\.venv\Scripts\python.exe -m foodpulse.warehouse.run_phase2 --steps ddl,load,constraints,validate
   ```
   Original CSV files in `data/raw/extracted/dataset/` are opened read-only (`"rb"`) and never modified.
