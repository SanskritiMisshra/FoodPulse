# FoodPulse — Phase 4 Analytics Data Quality & Reconciliation Report

**Validation Date:** 2026-12-28 (Verified across Initial Build Batch #2 & Idempotency Rerun Batch #3)  
**Machine-Readable Evidence:** [phase_4_summary.json](../reports/phase_4/phase_4_summary.json) · [analytics_row_reconciliation.csv](../reports/phase_4/analytics_row_reconciliation.csv) · [analytics_financial_reconciliation.csv](../reports/phase_4/analytics_financial_reconciliation.csv) · [analytics_validation_results.csv](../reports/phase_4/analytics_validation_results.csv)

---

## 1. Executive Validation Scorecard

| Validation Category | Checks Passed | Status | Verified Result |
|---|---:|---|---|
| **Fact Grain Uniqueness & Staging Row Reconciliation** | `4 / 4` | **PASS** | `fact_order` (`1,000,000`), `fact_order_item` (`2,498,660`), `fact_payment` (`1,000,000`), `fact_review` (`748,743`) — `0` duplicates, `0` row loss (`5,247,403` total). |
| **Dimension Key Uniqueness & Sentinel Integrity** | `9 / 9` | **PASS** | All `9` dimensions (`5,476` rows) have 100% unique surrogate PKs & natural keys; all 4 `-1` sentinel rows verified. |
| **Star Schema Foreign-Key Integrity** | `1 / 1` | **PASS** | `27 / 27` FK constraints validated (`convalidated = TRUE`), `0` orphan keys, **`0` fact-to-fact FKs**. |
| **Exact `NUMERIC` Types & PII/Stale Governance** | `2 / 2` | **PASS** | `0` floating-point columns; `0` PII columns; `0` stale `loyalty_balance` / `used_count` columns. |
| **Financial Reconciliation (`analytics` vs `staging` & Phase 2)** | `20 / 20` | **PASS** | **`0.00` BDT variance** across all 20 benchmarks (including `stored_vat_bdt` preserving all `1,247` `-0.01 BDT` banker-rounded rows verbatim). |
| **Cross-Fact & BI View Fan-Out Verification** | `10 / 10` | **PASS** | 7-dimension star join on `fact_order`, cross-fact `fact_order` vs `fact_order_item`, and all `9` BI views reconcile with **zero revenue multiplication**. |
| **BI Role RBAC Isolation (`foodpulse_bi_ro`)** | `1 / 1` | **PASS** | Readable on **`22 / 22`** `analytics` objects (9 dims + 4 facts + 9 views), write operations denied, and blocked `4/4` on `raw`, `staging`, and `audit`. |
| **Source Layer Immutability (`raw` & `staging`)** | `2 / 2` | **PASS** | `raw` (`44` tables / `14,486,962` rows) and `staging` (`17` tables / `6,195,886` rows) untouched. |
| **TOTAL STRUCTURED CHECKS** | **`50 / 50`** (`30` DQ/Gov + `20` Financial) | **100% PASS** | **Zero unexplained variances.** |

---

## 2. Exact Financial Reconciliation Table (`staging` → `analytics`, `0.00` BDT Variance)

| Benchmark Metric | Expected (`staging` / Phase 2) | Actual (`analytics`) | Variance | Status |
|---|---:|---:|---:|---|
| All Orders Count | `1,000,000` | `1,000,000` | `0` | **PASS** |
| Completed Orders Count | `999,950` | `999,950` | `0` | **PASS** |
| Incomplete In-Flight Orders Count | `40` | `40` | `0` | **PASS** |
| Cancelled Orders Count | `10` | `10` | `0` | **PASS** |
| Completed Gross Item Value (BDT) | `1,141,327,650.00` | `1,141,327,650.00` | `0.00` | **PASS** |
| Completed Item Discounts (BDT) | `52,373,730.00` | `52,373,730.00` | `0.00` | **PASS** |
| All-Orders Item Discounts (BDT) | `52,376,310.00` | `52,376,310.00` | `0.00` | **PASS** |
| Completed Order Subtotal (BDT) | `1,088,953,920.00` | `1,088,953,920.00` | `0.00` | **PASS** |
| Completed Coupon Discounts (BDT) | `26,466,066.00` | `26,466,066.00` | `0.00` | **PASS** |
| All-Orders Coupon Discounts (BDT) | `26,467,393.50` | `26,467,393.50` | `0.00` | **PASS** |
| Completed Net Merchandise Revenue (BDT) | `1,062,487,854.00` | `1,062,487,854.00` | `0.00` | **PASS** |
| Completed Delivery Fees (BDT) | `31,948,000.00` | `31,948,000.00` | `0.00` | **PASS** |
| Completed Net Operating Revenue (BDT) | `1,094,435,854.00` | `1,094,435,854.00` | `0.00` | **PASS** |
| Completed Stored VAT (BDT) | `53,124,392.47` | `53,124,392.47` | `0.00` | **PASS** |
| Completed Gross Customer Billed (BDT) | `1,147,560,246.47` | `1,147,560,246.47` | `0.00` | **PASS** |
| All-Orders Gross Customer Billed (BDT) | `1,147,618,023.60` | `1,147,618,023.60` | `0.00` | **PASS** |
| Paid Payments Total (BDT) | `1,147,560,246.47` | `1,147,560,246.47` | `0.00` | **PASS** |
| Pending Payments Total (BDT) | `45,124.13` | `45,124.13` | `0.00` | **PASS** |
| Refunded Payments Total (BDT) | `12,653.00` | `12,653.00` | `0.00` | **PASS** |
| Processed Refunds Total (BDT) | `12,653.00` | `12,653.00` | `0.00` | **PASS** |

---

## 3. BI-Ready View Spot-Check Verification (Executed Live as `foodpulse_bi_ro`)

- **`vw_monthly_revenue` (`6` rows):**
  - `2026-01` (partial, 21 days): `128,830` completed orders, `136,674,559.50 BDT`, `is_complete_order_month = FALSE`, `MoM = NULL`.
  - `2026-02` (complete, 28 days): `173,600` completed orders, `184,449,533.00 BDT`, `is_complete_order_month = TRUE`, `MoM = NULL` (prior month Jan is partial).
  - `2026-03` (complete, 31 days): `192,692` completed orders, `204,929,088.00 BDT`, `MoM = +11.10%`.
  - `2026-04` (complete, 30 days): `186,524` completed orders, `198,095,667.00 BDT`, `MoM = -3.33%`.
  - `2026-05` (complete, 31 days): `192,057` completed orders, `203,877,750.00 BDT`, `MoM = +2.92%`.
  - `2026-06` (partial, 21 days): `126,247` completed orders, `134,461,256.50 BDT`, `is_complete_order_month = FALSE`, `MoM = NULL`.
- **`vw_branch_performance` (`3` rows):** Dhanmondi `354,788,922.50` (`33.39%`), Banani `353,888,568.00` (`33.31%`), Gulshan `353,810,363.50` (`33.30%`) — sum = `1,062,487,854.00 BDT` (`0.00` fan-out).
- **`vw_coupon_discount_analysis` (`FREEDEL`):** `delivery` = `35,463` completed redemptions (`1,773,150.00 BDT` coupon discount + `2,059,650.00 BDT` delivery fees); `dine_in` = `28,994` completed redemptions (`1,449,700.00 BDT` coupon discount + `0.00 BDT` delivery fees).
