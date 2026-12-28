# FoodPulse — Phase 3 Staging Data Quality Report

**Audit Batch:** Batch #3 (fresh full run, `100.45s`) & Batch #4 (interrupted/resumed recovery run, `102.24s`), `2026-12-28`  
**Machine-Readable Evidence:** [staging_dq_results.csv](../reports/phase_3/staging_dq_results.csv) · [staging_financial_reconciliation.csv](../reports/phase_3/staging_financial_reconciliation.csv) · [staging_row_reconciliation.csv](../reports/phase_3/staging_row_reconciliation.csv) · [phase_3_summary.json](../reports/phase_3/phase_3_summary.json)

---

## 1. Executive Data Quality Summary

- **Total Staged Tables:** `17 / 17` (`6,195,886` rows, `100.00%` row-count reconciliation `raw = staged + hard_rejected`).
- **Hard Integrity Gates:** **`23 / 23 PASS`** (`0` structural, uniqueness, referential integrity, channel-exclusivity, dispatch-completeness, timestamp-monotonicity, financial-formula, or range violations across `6,195,886` rows).
- **Documented Source Anomalies Preserved Visibly:** **`9 / 9 FLAGGED`** (`979,463` table-row `dq_*` flags across 6 tables + `1,247` VAT banker's-rounding drift rows tracked at `INFO` severity — kept completely visible; zero fabricated corrections).
- **Exact `NUMERIC` Financial Benchmarks:** **`20 / 20 PASS`** (`0.00` BDT variance vs. Phase 0, Phase 1, and Phase 2).
- **Governance & Immutability:** `0` forbidden PII columns in `staging`; `foodpulse_bi_ro` blocked from `staging`; `raw` untouched (`44` tables / `14,486,962` rows).

---

## 2. Hard Data Quality Gates (23 / 23 PASS)

| Rule Code | Target Table | Dimension | Severity | Rows Evaluated | Failed | Failure % | Status |
|---|---|---|---:|---:|---:|---:|---|
| `PK_UNIQUENESS_ORDERS` | `stg_orders` | Uniqueness | CRITICAL | 1,000,000 | 0 | 0.0000% | **PASS** |
| `PK_UNIQUENESS_ORDER_ITEMS` | `stg_order_items` | Uniqueness | CRITICAL | 2,498,660 | 0 | 0.0000% | **PASS** |
| `PK_UNIQUENESS_PAYMENTS` | `stg_payments` | Uniqueness | CRITICAL | 1,000,000 | 0 | 0.0000% | **PASS** |
| `UNIQUENESS_ORDER_NUMBER` | `stg_orders` | Uniqueness | CRITICAL | 1,000,000 | 0 | 0.0000% | **PASS** |
| `FK_ORDER_ITEMS_TO_ORDERS` | `stg_order_items` | Referential Integrity | CRITICAL | 2,498,660 | 0 | 0.0000% | **PASS** |
| `FK_PAYMENTS_TO_ORDERS` | `stg_payments` | Referential Integrity | CRITICAL | 1,000,000 | 0 | 0.0000% | **PASS** |
| `FK_REFUNDS_TO_PAYMENTS` | `stg_refunds` | Referential Integrity | CRITICAL | 10 | 0 | 0.0000% | **PASS** |
| `FK_DELIVERIES_TO_ORDERS` | `stg_deliveries` | Referential Integrity | CRITICAL | 550,245 | 0 | 0.0000% | **PASS** |
| `FK_REVIEWS_TO_PRODUCTS_AND_CUSTOMERS` | `stg_reviews` | Referential Integrity | CRITICAL | 748,743 | 0 | 0.0000% | **PASS** |
| `COMPLETENESS_ORDER_REQUIRED_FIELDS` | `stg_orders` | Completeness | CRITICAL | 1,000,000 | 0 | 0.0000% | **PASS** |
| `COMPLETENESS_DELIVERY_DISPATCH` | `stg_deliveries` | Completeness | CRITICAL | 550,245 | 0 | 0.0000% | **PASS** |
| `VALIDITY_ORDER_FINANCIAL_FORMULA` | `stg_orders` | Validity | CRITICAL | 1,000,000 | 0 | 0.0000% | **PASS** |
| `VALIDITY_ORDER_ITEM_LINE_MATH` | `stg_order_items` | Validity | CRITICAL | 2,498,660 | 0 | 0.0000% | **PASS** |
| `VALIDITY_VAT_WITHIN_ONE_PAISA` | `stg_orders` | Validity | CRITICAL | 1,000,000 | 0 | 0.0000% | **PASS** |
| `CONSISTENCY_ORDER_SUBTOTAL_VS_ITEMS` | `stg_orders` | Consistency | CRITICAL | 1,000,000 | 0 | 0.0000% | **PASS** |
| `CONSISTENCY_PAYMENT_AMOUNT_VS_ORDER` | `stg_payments` | Consistency | CRITICAL | 1,000,000 | 0 | 0.0000% | **PASS** |
| `CONSISTENCY_PAYMENT_STATUS_VS_ORDER` | `stg_payments` | Consistency | CRITICAL | 1,000,000 | 0 | 0.0000% | **PASS** |
| `CONSISTENCY_COUPON_REDEMPTION_VS_ORDER` | `stg_coupon_redemptions` | Consistency | CRITICAL | 386,527 | 0 | 0.0000% | **PASS** |
| `CONSISTENCY_CHANNEL_ATTRIBUTES` | `stg_orders` | Consistency | CRITICAL | 1,000,000 | 0 | 0.0000% | **PASS** |
| `VALIDITY_REFUND_NOT_EXCEEDING_PAYMENT` | `stg_refunds` | Validity | CRITICAL | 10 | 0 | 0.0000% | **PASS** |
| `TIMELINESS_ORDER_COMPLETED_AFTER_PLACED` | `stg_orders` | Timeliness | CRITICAL | 999,950 | 0 | 0.0000% | **PASS** |
| `VALIDITY_DELIVERY_TIMESTAMP_SEQUENCE` | `stg_deliveries` | Timeliness | CRITICAL | 550,245 | 0 | 0.0000% | **PASS** |
| `VALIDITY_REVIEW_RATING_RANGE` | `stg_reviews` | Validity | CRITICAL | 748,743 | 0 | 0.0000% | **PASS** |

*(Note on `COMPLETENESS_DELIVERY_DISPATCH`: `550,264` total delivery orders minus `550,245` dispatched deliveries leaves `19` legitimate pre-dispatch orders — `7` `cancelled`, `7` `in_prep`, `5` `ready` — which are correctly excluded from missing-dispatch failures; `0` dispatched/completed delivery orders lack a delivery record and `0` `dine_in` orders appear in `stg_deliveries`.)*

---

## 3. Documented Source Anomalies Flagged in Staging (9 Rules)

Per Phase 3 engineering rules, documented anomalies in the simulated source dataset are **kept visible and never silently altered or invented away**:

| Rule Code | Target Table | Dimension | Severity | Evaluated | Flagged Rows | Flagged % | Downstream Phase 4 Handling |
|---|---|---|---:|---:|---:|---:|---|
| `ANOMALY_DINE_IN_OUT_FOR_DELIVERY` | `stg_orders` | Consistency | HIGH | 1,000,000 | **6** | 0.0006% | Authoritative `status = 'out_for_delivery'` preserved (`is_completed = FALSE`); logged in `stg_rejected_records`. |
| `ANOMALY_DELIVERY_FEE_ZONE_CAP` | `stg_orders` | Consistency | MEDIUM | 550,264 | **338,231** | 61.4670% | `orders.delivery_fee` caps at `60.00 BDT` in Zones 3–5; label `dim_delivery_zone.standard_delivery_fee` as reference only. |
| `ANOMALY_ORDERS_PRECEDING_CUSTOMER_SIGNUP` | `stg_orders` | Timeliness | MEDIUM | 1,000,000 | **44,010** | 4.4010% | Synthetic timestamp artifact across `3,238` customers; cohort/retention/LTV remain unsupported. |
| `ANOMALY_DINE_IN_FREEDEL_COUPON` | `stg_orders` | Consistency | MEDIUM | 1,000,000 | **28,995** | 2.8995% | `FREEDEL` is a **fixed `50.00 BDT` coupon discount** (not a delivery-fee waiver): `28,994` completed + `1` cancelled `dine_in` orders received `1,449,750.00 BDT` (`1,449,700.00 BDT` completed) in unintended coupon discounts despite `0.00 BDT` delivery fee. Flagged on `stg_orders` and `stg_coupon_redemptions`. |
| `ANOMALY_STALE_COUPON_USED_COUNT` | `stg_coupons` | Accuracy Proxy | HIGH | 6 | **6** | 100.0000% | `used_count_raw` (`sum=190`) contradicts `actual_redemption_count` (`386,527`); drop `used_count_raw` in `dim_coupon`. |
| `ANOMALY_STALE_CUSTOMER_LOYALTY_BALANCE` | `stg_customers` | Accuracy Proxy | HIGH | 5,000 | **5,000** | 100.0000% | `loyalty_balance_raw` matches `computed_loyalty_earned` on `0/5,000` customers; drop stale column in `dim_customer`. |
| `ANOMALY_SYNTHETIC_CONSTANT_DELIVERY_DURATION` | `stg_deliveries` | Accuracy Proxy | HIGH | 550,245 | **550,233** | 99.9978% | `100%` of delivered rows have hardcoded `45.00` min (`15/10/20` split, zero variance); SLA/duration forecasting remains unsupported. |
| `ANOMALY_REVIEW_ON_NON_COMPLETED_ORDER` | `stg_reviews` | Consistency | MEDIUM | 748,743 | **33** | 0.0044% | `33` reviews reference in-flight/cancelled orders; expose `is_completed_order_review` in `fact_review` & log in `stg_rejected_records`. |
| `ANOMALY_VAT_BANKERS_ROUNDING_DRIFT` | `stg_orders` | Accuracy Proxy | INFO | 1,000,000 | **1,247** | 0.1247% | Source stored `tax_bdt` differs by exactly `-0.01 BDT` from PostgreSQL half-away-from-zero `ROUND(net_merch * 0.05, 2)` due to Python half-to-even banker's rounding (`0` rows `> 0.01 BDT`). **Source `tax_bdt` is preserved verbatim and must never be recomputed via PG `ROUND()`.** |

### `FREEDEL` Coupon Channel & Financial Distinction (Independently Verified)

`FREEDEL` is implemented in `raw.coupons` as a **`fixed` `50.00 BDT` coupon discount** (deducted from `subtotal_bdt` into `net_merchandise_revenue_bdt`), **not** as a waiver of `delivery_fee_bdt`:

| Order Channel | All `FREEDEL` Orders | Completed `FREEDEL` Orders | Fixed Discount / Order | Total `coupon_discount_bdt` (All) | Completed `coupon_discount_bdt` | Total `delivery_fee_bdt` Charged (All) |
|---|---:|---:|---:|---:|---:|---:|
| **`delivery`** | 35,465 | 35,463 | `50.00 BDT` | `1,773,250.00 BDT` | `1,773,150.00 BDT` | `2,059,760.00 BDT` |
| **`dine_in`** | 28,995 | 28,994 | `50.00 BDT` | `1,449,750.00 BDT` | `1,449,700.00 BDT` | `0.00 BDT` |
| **Total `FREEDEL`** | **64,460** | **64,457** | **`50.00 BDT`** | **`3,223,000.00 BDT`** | **`3,222,850.00 BDT`** | **`2,059,760.00 BDT`** |

- **Accounting Distinction Preserved:** `coupon_discount_bdt` reduces **Net Merchandise Revenue** (`subtotal_bdt - coupon_discount_bdt`), whereas `delivery_fee_bdt` is a separate operational charge added to produce **Net Operating Revenue** (`net_merchandise_revenue_bdt + delivery_fee_bdt`). On `dine_in` orders (`delivery_fee_bdt = 0.00`), `FREEDEL` still reduced `net_merchandise_revenue_bdt` by `50.00 BDT` per order (`1,449,700.00 BDT` across completed orders; `1,449,750.00 BDT` across all orders).

---

## 4. Exact `NUMERIC` Financial Reconciliation (`20 / 20 PASS`, `0.00` BDT Variance)

| Financial Benchmark | Expected (Phase 2) | Actual (`staging`) | Variance | Status |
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
| Completed VAT 5% (BDT) | `53,124,392.47` | `53,124,392.47` | `0.00` | **PASS** |
| Completed Gross Customer Billed (BDT) | `1,147,560,246.47` | `1,147,560,246.47` | `0.00` | **PASS** |
| All-Orders Gross Customer Billed (BDT) | `1,147,618,023.60` | `1,147,618,023.60` | `0.00` | **PASS** |
| Paid Payments Total (BDT) | `1,147,560,246.47` | `1,147,560,246.47` | `0.00` | **PASS** |
| Pending Payments Total (BDT) | `45,124.13` | `45,124.13` | `0.00` | **PASS** |
| Refunded Payments Total (BDT) | `12,653.00` | `12,653.00` | `0.00` | **PASS** |
| Processed Refunds Total (BDT) | `12,653.00` | `12,653.00` | `0.00` | **PASS** |
