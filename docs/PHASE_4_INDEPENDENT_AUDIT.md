# FoodPulse — Phase 4 Independent Analytics Warehouse Audit

**Audit Date:** 2026-12-28  
**Audit Mode:** Strictly Read-Only (Zero modifications to `analytics`, `staging`, `raw`, `audit`, or historical reports)  
**Machine-Readable Evidence:** [independent_audit_results.csv](../reports/phase_4/independent_audit_results.csv) · [independent_grain_validation.csv](../reports/phase_4/independent_grain_validation.csv) · [independent_financial_reconciliation.csv](../reports/phase_4/independent_financial_reconciliation.csv)

---

## Final Audit Decision: **APPROVED** *(Zero `FAIL` Findings; 12 `PASS` Gates; 6 Non-Blocking `WARNING` Observations)*

The Phase 4 `analytics` Star Schema (`9` conformed dimensions, `4` fact tables, `27` validated Foreign Keys, `9` BI-ready views, and least-privilege `foodpulse_bi_ro` access) is **independently verified sound, financially exact (`0.00` BDT variance across all 20 benchmarks), free of join fan-out, and safe for Phase 5 Power BI Import Mode**. All six `WARNING` findings represent latent future-data hardening notes or DirectQuery performance optimizations — none affect current data correctness, financial accuracy, or security.

---

## 1. Executive Scorecard

| Audit Section | Checks | PASS | FAIL | WARNING | Summary Verdict |
|---|---:|---:|---:|---:|---|
| 1. Artifact & Code Inspection | — | — | 0 | 2 | Docs (`PHASE_4_DESIGN.md`..`PHASE_4_FINAL_GATE.md`), SQL (`06`–`10`), Python & JSON reviewed; 2 latent `INNER JOIN` risks noted (`W-02`, `W-03`). |
| 2. Independent Fact Grain & Dim Keys | 13 tables + 27 FKs | **3** | **0** | 0 | **PASS** — `5,247,403` fact rows exact `1:1` via `EXCEPT`; `fact_payment` attempt grain verified; `0` orphans across `27/27` FKs; `0` fact-to-fact FKs. |
| 3. Independent Financial Recalculation | 20 metrics | **1** | **0** | 0 | **PASS** — `20/20` benchmarks match `staging` to **`0.00` BDT** without using `analytics_validator.py`; stored VAT preserved verbatim. |
| 4. Join Safety & View Reproduction | 13 joins + 9 views | **2** | **0** | 0 | **PASS** — All 4 fact-to-dimension star joins produce `0` fan-out; all **`9/9` BI views** independently reproduced from `staging` with `100%` match. |
| 5. Business Definitions & Limitations | 4 domains | **4** | **0** | 2 | **PASS** — Completed scope, refunds, `FREEDEL` `50.00 BDT` distinction, partial-month guards & unsupported exclusions verified (`W-05`, `W-06`). |
| 6. Security, Immutability & Audit Trail | 35 RBAC + 3 schemas | **2** | **0** | 0 | **PASS** — `foodpulse_bi_ro` reads `22/22` `analytics`, denied `4/4` writes & `9/9` `raw`/`staging`/`audit` reads; `raw`/`staging`/audit intact; Batch 2 == Batch 3. |
| 7. BI View & Query Performance | 12 `EXPLAIN ANALYZE` runs | — | **0** | 2 | **WARNING (`W-01`, `W-04`)** — Filtered star queries run in `102–462 ms`; 4 full views execute redundant double fact scans (`1.4–8.4s`). |
| **TOTAL** | — | **12 PASS** | **0 FAIL** | **6 WARNING** | **APPROVED FOR PHASE 5** |

---

## 2. Independent Fact Grain & Dimension Key Audit (Section 2) — **PASS**

Executed completely independent SQL `EXCEPT` set-difference checks directly against `staging.*` and `analytics.*`:

| Fact Table | Source (`staging.*`) | Source Rows | Target Rows | Distinct PKs | Missing (`src - tgt`) | Extra (`tgt - src`) | Status |
|---|---|---:|---:|---:|---:|---:|---|
| `analytics.fact_order` | `stg_orders` | `1,000,000` | `1,000,000` | `1,000,000` | `0` | `0` | **PASS** |
| `analytics.fact_order_item` | `stg_order_items` | `2,498,660` | `2,498,660` | `2,498,660` | `0` | `0` | **PASS** |
| `analytics.fact_payment` | `stg_payments` | `1,000,000` | `1,000,000` | `1,000,000` | `0` | `0` | **PASS** |
| `analytics.fact_review` | `stg_reviews` | `748,743` | `748,743` | `748,743` | `0` | `0` | **PASS** |

### Special Deep Grain Audit of `analytics.fact_payment`
- **Schema / Architectural Grain:** **1 row per payment transaction/attempt** (`PRIMARY KEY (payment_id)` — NOT keyed on `order_id`), which safely supports future payment retries or failed attempts.
- **Empirical Source Cardinality Observed:** `1,000,000` distinct `payment_id`s across `1,000,000` distinct `order_id`s (`0` orders with multiple payment attempts, `0` failed payments, `999,950` `paid`, `40` `pending`, `10` `refunded`, `10` processed refunds across `10` distinct `payment_id`s, `0` multi-refund payments, `0` non-processed refunds).
- **Sentinel Reference Verification (`0` Orphans Across All 27 Validated FKs):**
  - `fact_order.completed_date_key = -1`: `50` rows (`40` in-flight + `10` cancelled — exact match).
  - `fact_order.coupon_sk = -1`: `613,473` rows (`1,000,000 - 386,527` coupon redemptions — exact match).
  - `fact_order.zone_sk = -1`: `449,736` rows (`100%` of `dine_in` orders — exact match).
  - `fact_payment.paid_date_key = -1`: `50` rows (independently verified against `raw.payments`: `40/40` `pending` + `10/10` `refunded` have `paid_at IS NULL`, `0` NULLs on `paid` rows — exact match).

---

## 3. Independent Financial Recalculation (Section 3) — **PASS**

Recalculated all 20 financial benchmarks via a single independent SQL query comparing `staging.*` directly to `analytics.fact_order` and `analytics.fact_payment` (without importing or running `analytics_validator.py`):

- **Total Financial Variances (`staging` vs. `analytics`):** **`0 / 20`** (`0.00` BDT difference on every metric — full table in [independent_financial_reconciliation.csv](../reports/phase_4/independent_financial_reconciliation.csv)).
- **Key Verified Figures (Completed `999,950` Orders):** Gross Item Value `1,141,327,650.00` − Item Discounts `52,373,730.00` = Subtotal `1,088,953,920.00` − Coupon Discounts `26,466,066.00` = **Net Merchandise Revenue `1,062,487,854.00`** + Delivery Fees `31,948,000.00` = **Net Operating Revenue `1,094,435,854.00`** + Stored VAT **`53,124,392.47`** (verbatim `stg_orders.tax_bdt`, never recalculated with PG `ROUND()`) = **Gross Customer Billed `1,147,560,246.47`** = **Paid Payments `1,147,560,246.47`**.
- **Non-Completed & Refund Reconciliation:** Pending Payments = `45,124.13` (`40` in-flight orders); Refunded Payments = Processed Refunds = `12,653.00` (`10` cancelled orders); All-Orders Gross Billed = `1,147,618,023.60`.

---

## 4. Join Safety & Independent BI View Reproduction (Section 4) — **PASS**

### A. Star-Join Safety vs. Naive Fact-to-Fact Hazards (Live Measurements)

| Join Tested | Output Rows | Measure Returned | Fan-Out / Distortion | Verdict |
|---|---:|---:|---|---|
| `fact_order ⋈ all 7 dims` | `1,000,000` | `1,062,487,854.00` (net merch) | **0.00%** | **PASS** |
| `fact_order_item ⋈ all 6 dims` | `2,498,660` | `1,088,953,920.00` (line subtotal) | **0.00%** | **PASS** |
| `fact_payment ⋈ all 6 dims` | `1,000,000` | `1,147,560,246.47` (paid amount) | **0.00%** | **PASS** |
| `fact_review ⋈ all 6 dims` | `748,743` | `4.3334` (avg completed rating) | **0.00%** | **PASS** |
| *Hazard Proof:* naive `fact_order ⋈ fact_order_item` | `2,498,660` | `3,197,842,794.00` | **`3.010×` revenue inflation** | Blocked by 0 fact-to-fact FKs |
| *Hazard Proof:* naive `fact_order ⋈ fact_review` | `748,743` | `957,899,904.50` | **`-9.84%` distortion** (drops unreviewed + duplicates multi-review) | Blocked by 0 fact-to-fact FKs |
| *Hazard Proof:* naive `fact_order ⋈ fact_payment` | `1,000,000` | `1,062,487,854.00` | `1.00×` today only (`0` retries), unsafe if retries occur | Blocked by 0 fact-to-fact FKs |

### B. Independent Reproduction of All 9 BI Views vs. `staging`
Every single one of the **9** BI views (`vw_executive_kpi_summary`, `vw_daily_revenue` `162` rows, `vw_monthly_revenue` `6` rows, `vw_order_volume_and_status` `10` rows, `vw_product_category_performance` `20` rows, `vw_branch_performance` `3` rows, `vw_payment_method_analysis` `17` rows, `vw_coupon_discount_analysis` `12` rows, `vw_review_analysis` `38` rows) matched independent direct `staging` queries **`100%` row-for-row** (`True` on all 9 views).

---

## 5. Business Definitions & Unsupported Metrics Audit (Section 5) — **PASS (with `W-05`, `W-06`)**

- **Completed vs. Non-Completed & Refunds:** `PASS` — `999,950` completed orders drive revenue KPIs; `40` in-flight (`45,124.13`) and `10` cancelled/refunded (`12,653.00`) are isolated and refunds are never subtracted from `paid_payments_bdt`.
- **`FREEDEL` Coupon Accounting:** `PASS` — `vw_coupon_discount_analysis` accurately separates `FREEDEL` `50.00 BDT` fixed coupon discounts from delivery fees (`delivery`: `35,463` completed = `1,773,150.00 BDT` coupon disc + `2,059,650.00 BDT` delivery fees; `dine_in`: `28,994` completed = `1,449,700.00 BDT` coupon disc + `0.00 BDT` delivery fees).
- **Partial-Month Handling:** `PASS` — `2026-01` and `2026-06` carry `is_complete_order_month = FALSE`; `mom_net_merchandise_growth_pct` is `NULL` for Jan, Feb, and Jun, and computed strictly across consecutive complete months (`Mar +11.10%`, `Apr -3.33%`, `May +2.92%`).
- **Unsupported Metrics & Source Limits:** `PASS` — Constant `45.00`-min delivery durations, uniform customer retention/LTV, stale `loyalty_balance`, stale `used_count`, and sparse inventory consumption are strictly excluded; restricted `3–5★` review floor is surfaced explicitly in `vw_review_analysis`.
- **Warnings Noted:** `W-05` (`dim_date.is_weekend` uses ISO Sat/Sun rather than Dhaka Fri/Sat — consistent with Phase 0/1, label explicitly in Power BI); `W-06` (no dedicated `vw_*` view slices `dim_delivery_zone` — Power BI can join `fact_order → dim_delivery_zone` directly).

---

## 6. Security, Immutability & Historical Audit Trail (Section 6) — **PASS**

- **`foodpulse_bi_ro` Live RBAC Verification:**
  - Read access on `analytics`: **`22 / 22`** (`9` dims + `4` facts + `9` views) **PASS**.
  - Write denial on `analytics`: **`4 / 4`** (`INSERT`, `UPDATE`, `DELETE`, `CREATE TABLE` all raised `InsufficientPrivilege`) **PASS**.
  - Cross-schema denial: **`9 / 9`** (`raw.customers`, `raw.orders`, `raw.settings`, `staging.stg_orders`, `staging.stg_customers`, `staging.stg_rejected_records`, `audit.etl_load_batches`, `audit.staging_batches`, `audit.analytics_batches` all raised `InsufficientPrivilege`) **PASS**.
- **Source Immutability & Historical Audit Trail:**
  - `raw`: `44` tables / `14,486,962` rows; raw archive SHA-256 intact (`True`).
  - `staging`: `17` tables / `6,195,886` rows + `45` `stg_rejected_records` intact.
  - `audit`: Phase 2 `etl_load_batches` (`2` `SUCCESS` batches intact), Phase 3 `staging_batches` (`4` `COMPLETED` batches intact), Phase 4 `analytics_batches` (`Batch 1 FAILED` preserved as historical evidence; `Batch 2 COMPLETED` and `Batch 3 COMPLETED` hold identical `9` dims / `5,476` rows, `4` facts / `5,247,403` rows, `9` views).

---

## 7. Performance Audit via `EXPLAIN (ANALYZE, BUFFERS)` as `foodpulse_bi_ro` (Section 7) — **WARNING (`W-01`, `W-04`)**

| Query / BI View Tested | Execution Time | Plan Time | Scan Pattern Observed | Assessment |
|---|---:|---:|---|---|
| `filtered star query: branch=1 & Mar 2026` | **`102.53 ms`** | `0.50 ms` | `Bitmap Index Scan(idx_fo_branch_date)` | **PASS** — index effective |
| `vw_daily_revenue (WHERE year_month='2026-03')` | `374.67 ms` | `0.65 ms` | `Seq Scan(fact_order)` + `dim_date` | Acceptable (string filter on dim) |
| `filtered star query: product=1 item sales` | `461.97 ms` | `0.18 ms` | `Bitmap Index Scan(idx_foi_product_comp)` | **PASS** — index effective |
| `vw_coupon_discount_analysis` | `550.89 ms` | `7.38 ms` | `Seq Scan(fact_order)` + `dim_coupon` | **PASS** |
| `vw_review_analysis` | `627.25 ms` | `1.39 ms` | `Seq Scan(fact_review)` + dims | **PASS** |
| `vw_daily_revenue (full 162d)` | `1,170.10 ms` | `6.47 ms` | `Seq Scan(fact_order)` + `dim_date` | **PASS** (full 1M aggregate) |
| `vw_branch_performance` | `1,421.04 ms` | `7.16 ms` | **2× `Seq Scan(fact_order)`** + `fact_review` | **WARNING (`W-01`)** — redundant 2nd scan |
| `vw_payment_method_analysis` | `2,087.55 ms` | `5.95 ms` | **2× `Seq Scan(fact_payment)`** | **WARNING (`W-01`)** — redundant 2nd scan |
| `vw_executive_kpi_summary` | `2,573.43 ms` | `31.35 ms` | `fact_order` + `fact_payment` + `fact_review` | Acceptable (3 full facts) |
| `vw_order_volume_and_status` | `2,604.59 ms` | `2.55 ms` | `Index Only Scan` + `Seq Scan(fact_order)` | **WARNING (`W-01`)** — redundant 2nd scan |
| `vw_monthly_revenue` | `4,311.33 ms` | `3.05 ms` | `Seq Scan(fact_order)` + `dim_date` + window | Acceptable for Import Mode |
| `vw_product_category_performance` | **`8,352.14 ms`** | `17.46 ms` | **2× `Seq Scan(fact_order_item)`** + `fact_review` | **WARNING (`W-01`)** — slowest view; redundant 2nd 2.5M scan |

- **No New Indexes Recommended Today:** Filtered queries already hit `idx_fo_branch_date` (`102.53 ms`) and `idx_foi_product_comp` (`461.97 ms`). Adding extra indexes would only slow reloads further without helping full-table aggregates.
- **High-Impact Zero-Index Optimization (`W-01`):** Replacing the `CROSS JOIN` total CTEs in `vw_product_category_performance`, `vw_branch_performance`, `vw_payment_method_analysis`, and `vw_order_volume_and_status` with window functions (`SUM(...) OVER (...)`) eliminates 4 redundant multi-million-row scans with zero schema/index overhead.

---

## 8. Outstanding Issues Summary (All Non-Blocking `WARNING`s)

| ID | Severity | Issue | Blocks Phase 5? | Recommended Timing |
|---|---|---|---|---|
| `W-01` | WARNING | 4 BI views perform redundant second sequential fact scans (`vw_product_category_performance` = `8.35s`) | **No** (Import Mode refreshes all 9 views in `~22s`) | Optional pre-DirectQuery SQL rewrite using window functions |
| `W-02` | WARNING | `08_load_analytics_facts.sql` uses `INNER JOIN stg_orders` on nullable `stg_reviews.order_id` (`0` NULLs today) | **No** (`0` rows affected) | Harden to `LEFT JOIN` + `dim_branch` sentinel `-1` if future unlinked reviews arrive |
| `W-03` | WARNING | `08_load_analytics_facts.sql` uses `INNER JOIN item_totals` on `fact_order` (`0` zero-item orders today) | **No** (`0` rows affected) | Harden to `LEFT JOIN` if zero-item draft/cancelled orders become possible |
| `W-04` | WARNING | Active-FK full fact reload takes `282.85s` vs `46.39s` pre-FK load (`~6×` overhead) | **No** | Drop/recreate fact indexes around bulk reloads only if refresh SLA tightens |
| `W-05` | WARNING | `dim_date.is_weekend` uses ISO Sat/Sun (matching Phase 0/1) vs Dhaka Fri/Sat | **No** | Label ISO Sat/Sun clearly on Power BI visuals |
| `W-06` | WARNING | No dedicated `vw_*` view slices optional `dim_delivery_zone` | **No** | Power BI joins `fact_order → dim_delivery_zone` directly; optional view later |

---

**Conclusion:** Phase 4 is **APPROVED** to proceed to **Phase 5 (Power BI Semantic Model, DAX & Executive Dashboards)** upon your explicit authorization. Phase 5 has **not** been started.
