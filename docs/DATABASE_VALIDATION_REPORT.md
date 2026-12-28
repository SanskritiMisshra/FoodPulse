# FoodPulse — Independent PostgreSQL Database Validation Report (Phase 2)

**Validation Module:** `src/foodpulse/warehouse/validator.py` & [03_validate_raw_database.sql](../sql/03_validate_raw_database.sql)  
**Machine-Readable Evidence:** [validation_report.json](../reports/phase_2/validation_report.json) · [validation_table_counts.csv](../reports/phase_2/validation_table_counts.csv) · [validation_financial_checks.csv](../reports/phase_2/validation_financial_checks.csv)

---

## 1. Structural, Row-Count, Constraint & RBAC Validation Summary

| Validation Check | Expected | PostgreSQL Observed | Result |
|---|---:|---:|---|
| **Required Schemas** | `4` (`analytics`, `audit`, `raw`, `staging`) | `4` (`analytics`, `audit`, `raw`, `staging`) | **PASS** |
| **Source Tables in `raw`** | `44` | `44` | **PASS** |
| **Per-Table Row Count Parity** | `44 / 44` exact match | `44 / 44` exact match (`0` discrepancies) | **PASS** |
| **Exact Grand Total Row Count** | **`14,486,962`** | **`14,486,962`** (`diff = 0`) | **PASS** |
| **Column Counts (`source + 3 lineage`)** | `44 / 44` exact match (`371` source + `132` lineage) | `44 / 44` exact match | **PASS** |
| **Exact `NUMERIC` Financial Types (`0` `FLOAT`)** | `0` `real`/`double precision` cols | `39` `NUMERIC` cols, **`0` float cols** | **PASS** |
| **Primary Keys (`pg_constraint`, `convalidated`)** | `44 / 44` | `44 / 44` validated | **PASS** |
| **Foreign Keys (`pg_constraint`, `convalidated`)** | `60 / 60` | `60 / 60` validated (`0` orphans) | **PASS** |
| **Unique Constraints (`pg_constraint`)** | `22 / 22` | `22 / 22` validated | **PASS** |
| **Check Constraints (`pg_constraint`)** | `1 / 1` (`reviews.rating BETWEEN 1 AND 5`) | `1 / 1` validated | **PASS** |
| **RBAC PII Isolation (`foodpulse_bi_ro`)** | Blocked from `raw.customers` | Raised `InsufficientPrivilege` | **PASS** |

---

## 2. Independent Financial Benchmark Reconciliation (PostgreSQL `NUMERIC` vs. Phase 0 / Phase 1)

All **16 financial benchmarks** were independently computed directly inside PostgreSQL `raw` tables using exact `NUMERIC` arithmetic and reconciled against Phase 0 & Phase 1 with **`0.00` BDT difference on every single metric**:

| # | Financial Metric (BDT `৳`) | Phase 0 / Phase 1 Verified | PostgreSQL Observed (`raw.*`) | Difference | Status |
|---:|---|---:|---:|---:|---|
| 1 | Completed Orders (`status = 'completed'`) | `999,950` | `999,950` | `0` | **PASS** |
| 2 | Gross Item Value (Completed) | `1,141,327,650.00` | `1,141,327,650.00` | `0.00` | **PASS** |
| 3 | Item-Level Discounts (Completed) | `52,373,730.00` | `52,373,730.00` | `0.00` | **PASS** |
| 4 | Order Subtotal (Completed) | `1,088,953,920.00` | `1,088,953,920.00` | `0.00` | **PASS** |
| 5 | Completed Order Items Subtotal Cross-Check (`JOIN`) | `1,088,953,920.00` | `1,088,953,920.00` | `0.00` | **PASS** |
| 6 | Coupon Discounts (Completed) | `26,466,066.00` | `26,466,066.00` | `0.00` | **PASS** |
| 7 | **Net Merchandise Revenue** | **`1,062,487,854.00`** | **`1,062,487,854.00`** | **`0.00`** | **PASS** |
| 8 | Delivery Fees Billed (Completed) | `31,948,000.00` | `31,948,000.00` | `0.00` | **PASS** |
| 9 | **Net Operating Revenue** | **`1,094,435,854.00`** | **`1,094,435,854.00`** | **`0.00`** | **PASS** |
| 10 | VAT Collected (`5.0%`) | `53,124,392.47` | `53,124,392.47` | `0.00` | **PASS** |
| 11 | **Gross Customer Billed Amount (Completed)** | **`1,147,560,246.47`** | **`1,147,560,246.47`** | **`0.00`** | **PASS** |
| 12 | Paid Payments (`raw.payments`, `status='paid'`) | `1,147,560,246.47` | `1,147,560,246.47` | `0.00` | **PASS** |
| 13 | Pending Payments (`status='pending'`, `40` rows) | `45,124.13` | `45,124.13` | `0.00` | **PASS** |
| 14 | Refunded Payments (`status='refunded'`, `10` rows) | `12,653.00` | `12,653.00` | `0.00` | **PASS** |
| 15 | Processed Refunds (`raw.refunds`, `10` rows) | `12,653.00` | `12,653.00` | `0.00` | **PASS** |
| 16 | All Orders Gross Billed (`1,000,000` rows) | `1,147,618,023.60` | `1,147,618,023.60` | `0.00` | **PASS** |

---

## 3. Discrepancies Observed
- **Database Import / Constraint / Financial Discrepancies:** **`0`** (every table, row, column, constraint, and financial benchmark reconciled cleanly).
- **Source Data Issues Preserved Faithfully in `raw` (Not Silently Altered):** All known Phase 0/Phase 1 source anomalies (`6` `dine_in` orders with `status='out_for_delivery'`, `33` reviews on non-completed orders, stale `coupons.used_count`, stale `customers.loyalty_balance`, `44,010` pre-signup orders, `60 BDT` outer-zone delivery fee cap, constant `45.0`-min delivery durations) remain intact in `raw` for transparent handling/flagging in Phase 3 `staging`.
