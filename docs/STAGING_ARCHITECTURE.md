# FoodPulse — Phase 3 Staging Architecture (`raw → staging → validation`)

**Phase:** Phase 3 — Staging Transformations & Data Quality Engineering  
**Dataset:** Simulated Restaurant & Food Delivery Database (*Juice Corner BD*, 3 Dhaka branches, BDT `৳`, 5% VAT)  
**Database:** PostgreSQL 17.12 (`foodpulse` on `D:\FoodPulse\pgdata`)

---

## 1. Architectural Overview

Phase 3 implements the typed, standardized, PII-stripped, quality-flagged **staging layer** strictly between the immutable `raw` landing zone (Phase 2) and the future `analytics` star schema (Phase 4 — **not built in Phase 3**).

```text
raw (44 immutable tables, 14,486,962 rows, 2,734.84 MiB)
  │  Read-only SQL transforms (17 core analytical source tables, 6,195,886 rows)
  ▼
staging (17 typed stg_* tables + stg_rejected_records quarantine, 1,127.31 MiB)
  ├── HARD_REJECT rows  ──► staging.stg_rejected_records (excluded from stg_*)
  ├── Valid rows        ──► staging.stg_* (explicit dq_* flags + PII stripped)
  └── Actionable flags  ──► staging.stg_rejected_records (SOFT_QUARANTINE)
  │
  ▼
audit + validation (audit.staging_batches, staging_table_logs, staging_dq_results)
  └── Machine-readable evidence in reports/phase_3/
```

---

## 2. Design Principles & Non-Negotiable Controls

1. **Raw Schema Immutability:** All SQL transformations only `SELECT` from `raw.*`. No `raw` table or source CSV is modified, truncated, or deleted (`44` tables / `14,486,962` rows verified untouched).
2. **In-Database Set-Based SQL Processing (Zero RAM Bloat):** Transformations execute directly inside PostgreSQL (`SET LOCAL work_mem = '128MB'`) orchestrated by modular Python (`psycopg 3`), avoiding loading 6.2M+ rows into Python/Pandas memory.
3. **Strict Parent → Child Dependency Order:** All 17 core tables load in topological order (`branches` → `holidays` → `categories` → `products` → `delivery_zones` → `coupons` → `customers` → `customer_addresses` → `users` → `delivery_personnel` → `orders` → `order_items` → `payments` → `refunds` → `coupon_redemptions` → `deliveries` → `reviews`) so every child transformation validates parent FK existence against the already-staged parent table.
4. **Atomic Per-Table Transactions & Idempotency:** Each table runs inside a single PostgreSQL transaction: `TRUNCATE staging.stg_<t>` → `DELETE` prior quarantine records for `<t>` → `INSERT HARD_REJECT` → `INSERT valid staged rows` → `INSERT SOFT_QUARANTINE` → verify `raw_row_count == staged_row_count + hard_rejected_count` → log to `audit.staging_table_logs` → `COMMIT`. Repeated runs produce identical row counts and zero duplicate quarantine records.
5. **Batch Auditability & Recovery (`--resume-batch`):** Every run creates a batch row in `audit.staging_batches` and per-table rows in `audit.staging_table_logs`. On failure, the failing table transaction rolls back cleanly, marks the batch `FAILED`, and supports resuming only uncompleted tables via `--resume-batch <batch_id>`.
6. **PII Governance Boundary:** All personal/credential columns (`name`, `phone`, `email`, `password_hash`, `referral_code`, `recipient_name`, `recipient_phone`, `address_snapshot`, `address_line`, `license_number`, `vehicle_number`) are stripped at the `raw → staging` projection boundary and replaced with anonymized codes (`CUST-00001`, `USER-0001`, `RIDER-01`). `foodpulse_bi_ro` has `REVOKE ALL` on `staging` and `audit`.
7. **Exact Financial Precision:** Every monetary column uses PostgreSQL `NUMERIC(12,2)` (zero `REAL` or `DOUBLE PRECISION` columns across the entire `staging` schema).
8. **Runtime Disk-Space Safety Guard:** Before DDL, before every table load, and before validation, `check_disk_space_guard()` verifies `C:` ≥ `8.00 GiB` free and `D:` ≥ `10.00 GiB` free, halting safely if breached.

---

## 3. Code & SQL Module Structure

| File | Responsibility |
|---|---|
| `sql/04_create_staging_schema.sql` | Idempotent DDL for 3 `audit` tables, `staging.stg_rejected_records`, 17 `staging.stg_*` tables, indexes, and RBAC revokes. |
| `sql/05_validate_staging_layer.sql` | Standalone reproducible SQL validation & financial reconciliation script for `psql`. |
| `src/foodpulse/staging/config.py` | `StagingConfig`, topological `STAGING_TABLE_ORDER`, 20 exact `Decimal` Phase 2 financial benchmarks, and `check_disk_space_guard()`. |
| `src/foodpulse/staging/transformations.py` | Parameterized SQL specs (`hard_reject_sql`, `stage_insert_sql`, `soft_quarantine_sql`) for all 17 tables (supports isolated test schemas). |
| `src/foodpulse/staging/pipeline.py` | `StagingPipeline` orchestrator (atomic per-table transactions, idempotent reloads, batch logging, `--resume-batch` recovery, `ANALYZE`). |
| `src/foodpulse/staging/dq_validator.py` | 26 structured DQ checks (18 hard gates + 8 documented anomalies), 20 financial benchmarks, PII scan, RBAC check, and raw immutability verification. |
| `src/foodpulse/staging/run_phase3.py` | Reproducible CLI entry point (`python -m foodpulse.staging.run_phase3`) exporting CSV/JSON evidence to `reports/phase_3/`. |
| `tests/staging/test_staging_pipeline.py` | Automated unit + live PostgreSQL + isolated sandbox quarantine/idempotency/recovery test suite. |

---

## 4. Scope Boundary: Included (17) vs. Deferred/Excluded (27) Tables

- **Staged in Phase 3 (17 tables — `6,195,886` rows, 100% of verified BI/warehouse scope):** `branches`, `holidays`, `categories`, `products`, `delivery_zones`, `coupons`, `customers`, `customer_addresses`, `users`, `delivery_personnel`, `orders`, `order_items`, `payments`, `refunds`, `coupon_redemptions`, `deliveries`, `reviews`.
- **Read-Only Enrichment Source (not copied to staging):** `raw.order_status_history` (`6,550,136` rows) is queried read-only during `stg_orders` staging strictly to populate `dq_status_history_mismatch`.
- **Deferred / Excluded (27 tables):** Retained intact in `raw` (`auth_tokens`, `otp_verifications`, `password_resets`, `activity_logs`, `banners`, `settings`, `product_images`, sparse inventory/procurement tables, synthetic GPS pings, etc.) per [DIMENSIONAL_MODEL_PROPOSAL.md](DIMENSIONAL_MODEL_PROPOSAL.md).
