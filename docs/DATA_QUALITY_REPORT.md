# FoodPulse — Data Quality Assessment Report (Phase 0.5)

**Audit Scripts:** `src/foodpulse/profiling/column_profiler.py`, `key_validator.py`, `relationship_validator.py`, `business_feasibility.py`  
**Machine-Readable Outputs:** [data_quality_results.json](../reports/phase_0/data_quality_results.json) · [data_quality_results.csv](../reports/phase_0/data_quality_results.csv) · [data_quality_table_summary.csv](../reports/phase_0/tables/data_quality_table_summary.csv)

---

## 1. Executive Data Quality Summary

We evaluated all **44 source tables** (`371` columns, `14,486,962` records) across all 7 enterprise data quality dimensions (**Completeness, Uniqueness, Validity, Consistency, Referential Integrity, Accuracy Proxies, and Timeliness**).

> **Important Accuracy Caveat:** True real-world accuracy cannot be proven without an external ground-truth system of record, and this dataset is publisher-described as a **simulated database**. Passing structural validation does *not* imply real-world market fidelity—in fact, our **Accuracy Proxy** checks uncovered critical synthetic artifacts (such as zero-variance delivery durations and near-zero operational failure rates) that directly govern which BI metrics and ML models are legitimate.

### Overall Findings by Severity & Dimension (Verified)

| Severity | Count | Analytical Impact |
|---|---:|---|
| **Critical** | **0** | Zero blocking structural failures (all 44 PKs pass, all 60 declared FKs pass with 0 orphans, 0 malformed CSV rows, 0 full-row duplicates). |
| **High** | **3** | Materially invalidates specific KPIs/domains: (1) zero-variance hardcoded delivery durations (`deliveries`), (2) stale `coupons.used_count` counter vs. `coupon_redemptions`, (3) severely sparse `stock_movements`/`purchase_orders` vs. 1M orders. |
| **Medium** | **6** | Affects specific analyses: 6 `dine_in` orders marked `out_for_delivery`; 100% NULL `order_id` on `support_tickets` (`3,000`) & `loyalty_transactions` (`5,000`); 5 scheduled campaign `end_date` values (`2026-12-31`) after audit date (verified benign). |
| **Low** | **1** | Minor inconsistency: `33` reviews linked to non-completed/cancelled orders (`0.0044%` of reviews). |
| **Informational** | **13** | Critical semantic/governance notes: `orders.subtotal` already deducts `discount_amount` (preventing a 52.38M BDT error), timezone-naive timestamps, near-zero simulated exception rates, and expected nullable columns. |
| **Total Findings** | **23** | — |

| Quality Dimension | Findings | Summary Verdict |
|---|---:|---|
| **Uniqueness** | 0 failures | **Excellent:** 44/44 PKs pass, 100% declared UNIQUE constraints pass, 0 exact full-row duplicates across 14.49M rows. |
| **Referential Integrity** | 0 failures | **Excellent:** 60/60 declared FKs pass (0 orphans) and 6/6 polymorphic patterns pass (0 orphans). |
| **Validity** | 0 failures | **Excellent:** 0 unexpected PostgreSQL ENUM values, 0 invalid booleans, 0 invalid numeric tokens, 0 out-of-range coordinates, 0 invalid email formats, 0 negative quantities/prices, 0 whitespace-only strings. |
| **Completeness** | 13 (1 High, 2 Medium, 10 Info) | **Mixed:** 0 `NOT NULL` schema violations, but `support_tickets.order_id` (`100%` null), `loyalty_transactions.order_id` (`100%` null), and sparse `stock_movements` (`46` rows vs 1M orders) block specific cross-domain analytics. |
| **Consistency** | 4 (1 High, 1 Medium, 1 Low, 1 Info) | **Requires Guardrails:** Financial reconciliation (`orders` ↔ `order_items` ↔ `payments` ↔ `coupon_redemptions`) is **100.00% exact**, but `coupons.used_count` is severely stale (`190` vs `386,527`), `6` `dine_in` orders have `out_for_delivery` status, `33` reviews link to non-completed orders, and `deliveries` durations contradict `order_status_history`. |
| **Accuracy Proxies** | 2 (1 High, 1 Info) | **Major Synthetic Caveats:** All `550,233` deliveries have exact `45.0` min total duration (`0.0` variance); only `10` cancellations (`0.001%`), `10` refunds (`0.001%`), `0` failed payments, `0` failed deliveries, `0` 1–2 star reviews, and `6` riders handling `550,245` deliveries. |
| **Timeliness** | 4 (3 Medium, 1 Info) | **Clean Structure, Short Window:** 0 invalid timestamps, 0 out-of-order sequences (`placed_at <= assigned_at <= picked_up_at <= delivered_at`), 0 daily gaps across 162 days, but 100% timezone-naive and only 4 full calendar months (`Feb–May 2026`). |

---

## 2. Detailed Issue Register (All Non-Informational & Key Informational Findings)

| Severity | Table.Column | Dimension | Issue Type | Affected Count | Verified Evidence & Required Remediation |
|---|---|---|---|---:|---|
| **High** | `deliveries` (`assigned_at`, `picked_up_at`, `delivered_at`) | Accuracy Proxies | `zero_variance_synthetic_delivery_durations` | 550,233 (`100%`) | Every completed delivery takes exactly `45.0` min (`placed→assigned=15.0`, `assigned→picked_up=10.0`, `picked_up→delivered=20.0`; `min=median=mean=max`). Contradicts `order_status_history` (`3–10` min per transition). **Remediation:** Declare delivery-duration/rider-speed analytics & delivery-time ML **Unsupported**. |
| **High** | `coupons.used_count` | Consistency | `stale_counter_vs_redemptions` | 6 (`100%`) | `SUM(coupons.used_count) = 190` vs. `386,527` actual rows in `coupon_redemptions` and `orders.coupon_id`. Redemptions also exceed declared `usage_limit` (`100–500`). **Remediation:** Exclude `used_count` from `dim_coupon`; always aggregate from `fact_order` / `coupon_redemptions`. |
| **High** | `stock_movements.*` | Completeness | `sparse_inventory_history` | 46 rows | Only `46` stock movements (`26` purchase, `20` manual, `0` order outflows) and `15` POs exist against `1,000,000` orders. **Remediation:** Declare sales-to-inventory consumption reconciliation **Unsupported** and defer inventory tables from Phase 1. |
| **Medium** | `orders.status` | Consistency | `invalid_order_type_status_combination` | 6 (`0.0006%`) | `6` `dine_in` orders carry `status='out_for_delivery'` with no `deliveries` row. **Remediation:** Flag in `staging.orders` (`dq_invalid_channel_status = TRUE`); never delete raw rows. |
| **Medium** | `support_tickets.order_id` | Completeness | `all_null_foreign_key` | 3,000 (`100%`) | Every row has `order_id IS NULL`. **Remediation:** Scope any future support analytics strictly to customer/ticket grain, not order/branch grain. |
| **Medium** | `loyalty_transactions.order_id` | Completeness | `all_null_foreign_key` | 5,000 (`100%`) | Every row has `order_id IS NULL` and stops on `2026-02-01`. **Remediation:** Do not reconcile `loyalty_transactions` against `orders.loyalty_earned`. |
| **Medium** | `banners.end_date`, `coupons.end_date`, `promotions.end_date` | Timeliness | `future_timestamps` | 5 rows total | `end_date = 2026-12-31` exceeds local audit date (`2026-12-27`). **Assessment:** Benign scheduled year-end campaign expiration dates; retain unchanged. |
| **Low** | `reviews.order_id` | Consistency | `reviews_on_non_completed_orders` | 33 (`0.0044%`) | `12` `out_for_delivery`, `9` `in_prep`, `8` `cancelled`, `4` `ready` orders have reviews. **Remediation:** Add `is_completed_order_review` flag in `fact_review` so BI filters are explicit. |
| **Info** | `orders.subtotal` / `orders.discount_amount` | Consistency | `subtotal_already_net_of_item_discount` | 736,232 (`73.6%`) | **Critical financial trap avoided:** Verified on `1,000,000 / 1,000,000` rows that `orders.subtotal = SUM(order_items.subtotal)` already deducts `orders.discount_amount` (`52,376,310 BDT`). Exact formula: `total_amount = subtotal - coupon_discount + delivery_fee + tax`. |
| **Info** | `payments.status` / `orders.status` / `reviews.rating` | Accuracy Proxies | `synthetic_near_zero_exception_rates` | — | `10` cancelled orders (`0.001%`), `10` refunds all on `2026-06-21`, `0` failed payments, `0` failed deliveries, `0` 1–2★ reviews, `100%` customer repeat rate (`5,000/5,000`), `6` riders for `550,245` deliveries. Document clearly in BI narrative and reports. |
| **Info** | `*.*_at` | Timeliness | `timezone_naive_timestamps` | All timestamps | `0` timestamps contain timezone offsets (`Z` or `+06:00`). Label timezone as *unverified local time (presumed `Asia/Dhaka` per Dhaka branches)*. |

---

## 3. Highest Null-Percentage Columns (Top 15 Observed)

All observed nulls occur strictly in **schema-nullable** columns (`0` `NOT NULL` violations across all 371 columns):

| Table.Column | Null Count | Null % | Schema Nullable | Root Cause / Domain Meaning |
|---|---:|---:|---|---|
| `deliveries.failure_reason` | 550,245 | 100.00% | Yes | Zero failed deliveries exist in dataset. |
| `loyalty_transactions.order_id` | 5,000 | 100.00% | Yes | Unpopulated FK (blocks order-level loyalty reconciliation). |
| `support_tickets.order_id` | 3,000 | 100.00% | Yes | Unpopulated FK (blocks order/branch ticket attribution). |
| `orders.cancellation_reason` | 999,990 | 99.999% | Yes | Populated on 100% of the 10 cancelled orders; null on non-cancelled orders. |
| `banners.branch_id` | 4 | 80.00% | Yes | `NULL` = global banner across all branches (per DBML note). |
| `customers.referred_by` | 3,514 | 70.28% | Yes | Organic (non-referred) customer signups. |
| `orders.coupon_id` | 613,473 | 61.35% | Yes | Orders placed without a coupon (`38.65%` coupon usage rate). |
| `orders.table_id` | 550,264 | 55.03% | Yes | Delivery orders (100% of `dine_in` orders have `table_id`). |
| `products.discounted_price` | 11 | 55.00% | Yes | Non-discounted catalog items. |
| `coupons.max_discount` | 3 | 50.00% | Yes | Fixed-amount coupons have no percentage cap. |
| `orders.address_id` / delivery snapshot fields | 449,736 | 44.97% | Yes | Dine-in orders (100% of `delivery` orders have `address_id`). |
| `stock_movements.reference_id` | 20 | 43.48% | Yes | Manual adjustments (`reference_type='manual'`) have no PO ID. |
| `purchase_orders.received_date` | 6 | 40.00% | Yes | Draft/sent/cancelled POs not yet received. |
| `support_tickets.assigned_to` | 782 | 26.07% | Yes | Open/unassigned tickets (`782` open tickets = `782` null `assigned_to`). |
| `order_items.special_instructions` | 623,938 | 24.97% | Yes | Optional customer note per item. |

---

## 4. Tables with the Most Significant Analytical Quality Limitations

1. **`deliveries`** — Structurally clean (`0` orphans, `0` nulls on core timestamps), but **analytically compromised** by hardcoded zero-variance durations (`45.0` min exact) and `0` failed deliveries.
2. **`stock_movements` & `purchase_orders`** — Severely incomplete (`46` and `15` rows) relative to `1,000,000` orders; cannot support inventory consumption analytics.
3. **`coupons`** — `used_count` metadata column is severely out of sync (`190` vs `386,527` redemptions).
4. **`loyalty_transactions` & `support_tickets`** — `100%` null `order_id` prevents joining to orders or branches.

> **Composite Quality Score Note:** Per Phase 0 rules, we intentionally do **not** publish an arbitrary weighted composite quality score; instead, every table is reported via transparent, exact dimension metrics in [data_quality_table_summary.csv](../reports/phase_0/tables/data_quality_table_summary.csv).
