# FoodPulse — Phase 1 Analysis Data Dictionary (Derived Metrics & Extracts Only)

> **Scope Note:** This document defines **only** the new derived fields, analytical flags, and aggregated extract tables introduced in Phase 1. For all 44 source tables and 371 raw columns, see Phase 0's [DATA_DICTIONARY.md](DATA_DICTIONARY.md). Zero PII columns exist in any Phase 1 extract or workbook.

---

## 1. Phase 1 Derived Analytical Metrics & Governance Flags

| Derived Field | Grain / Location | Exact Formula / Logic | Interpretation & Caveats |
|---|---|---|---|
| `gross_item_value_bdt` | Order (`orders`) & Item (`order_items`) | Item grain: `SUM(order_items.quantity * order_items.unit_price)`; Order grain check: `orders.subtotal + orders.discount_amount` | Pre-discount merchandise value before item & coupon discounts (BDT `৳`). Reconciles `0.00` between grains. |
| `net_merch_revenue_bdt` | Order (`orders`) | `orders.subtotal - orders.coupon_discount` (`WHERE status='completed'`) | Canonical **Net Merchandise Revenue** (net of both item & coupon discounts; excludes delivery fees & pass-through VAT). |
| `net_oper_revenue_bdt` | Order (`orders`) | `orders.subtotal - orders.coupon_discount + orders.delivery_fee` (`WHERE status='completed'`) | Canonical **Net Operating Revenue** (includes delivery fees; excludes pass-through 5% VAT). |
| `gross_billed_bdt` | Order (`orders`) | `orders.total_amount` (`WHERE status='completed'`) | Final checkout amount billed to customers (includes delivery fees & 5% VAT; reconciles 100% to `payments` where `status='paid'`). |
| `is_complete_order_month` | Month / Date (`monthly_kpi_summary`, `daily_branch_channel_summary`) | `year_month IN ('2026-02', '2026-03', '2026-04', '2026-05')` | `FALSE` for partial 21-day boundary months (`2026-01`, `2026-06`). Required filter for valid MoM growth. |
| `avg_daily_orders` / `avg_daily_net_merch_bdt` | Month (`monthly_kpi_summary`) | `completed_orders / active_days`; `net_merch_revenue_bdt / active_days` | Calendar-normalized daily run rate eliminating 28/30/31-day and 21-day truncation bias. |
| `mom_net_merch_growth_pct` | Month (`monthly_kpi_summary`) | `(net_merch_t - net_merch_{t-1}) / net_merch_{t-1} * 100` (computed only where `is_complete_order_month = TRUE`) | Explicitly `NULL` on partial boundary months (`2026-01`, `2026-06`) and first complete month (`2026-02`). |
| `discount_tier` | Order (`discount_stacking_summary`) | 4 mutually exclusive tiers: `Both Item + Coupon Discount`, `Item Discount Only`, `Coupon Discount Only`, `No Discount` | Confirms `orders.discount_amount` and `orders.coupon_discount` are separate, non-overlapping layers. |
| `effective_discount_rate_pct` | Order tier (`discount_stacking_summary`) | `(item_discounts_bdt + coupon_discounts_bdt) / gross_item_value_bdt * 100` | Combined discount depth relative to pre-discount merchandise value. |
| `item_discount_rate_pct` | Product / Category (`product_summary`, `category_summary`) | `item_discounts_bdt / gross_item_value_bdt * 100` | Item-level catalog discount depth (strict item grain). |
| `implied_zone_table_fee_bdt` | Delivery Zone (`delivery_zone_summary`) | `completed_delivery_orders * delivery_zones.delivery_fee` | Counterfactual fee total implied by `delivery_zones.delivery_fee` (`50–100 BDT`) for objective comparison against billed fees. |
| `variance_billed_vs_zone_bdt` | Delivery Zone (`delivery_zone_summary`) | `sum_billed_delivery_fee_bdt - implied_zone_table_fee_bdt` | Measures exact outer-zone fee gap (`-7,985,990.00 BDT` total across Zones 3–5). |
| `is_completed_order_review` | Review (`review_rating_summary`) | `orders.status == 'completed'` joined via `reviews.order_id` | Separates `748,710` completed-order reviews from `33` reviews tied to cancelled/in-flight orders. |
| `dq_flag` | Order status (`order_status_summary`) | `'INVALID_CHANNEL_STATUS (6 rows)'` where `order_type='dine_in' AND status='out_for_delivery'`, else `'OK'` | Flags the `6` anomalous dine-in rows without dropping raw records. |
| `customer_code` | Customer (`customer_distribution_summary`) | `'CUST-' + zero_padded_5(customer_id)` | Anonymized surrogate identifier replacing all PII (`name`, `email`, `phone`). |

---

## 2. Phase 1 Analytical Extract Files (`reports/phase_1/extracts/`)

| File | Grain | Rows | Purpose |
|---|---|---:|---|
| `daily_branch_channel_summary.csv` | `(order_date, branch_id, order_type)` | 972 | Daily revenue/volume extract powering Excel `Sales_Analysis` & Chart 1 |
| `monthly_kpi_summary.csv` | `year_month` | 6 | Monthly financial KPIs, daily run rates, and complete-month MoM growth |
| `hourly_dayofweek_summary.csv` | `(dow_num, hour)` | 168 | Day-of-week × hour-of-day demand matrix (timezone-naive caveat) |
| `branch_channel_summary.csv` | `(branch_id, order_type)` | 6 | Branch × channel revenue, AOV, and coupon usage comparison |
| `category_summary.csv` | `category_id` | 5 | Strict item-grain category sales & units share |
| `product_summary.csv` | `product_id` | 20 | Strict item-grain product ranking across all 20 menu items |
| `product_category_branch_summary.csv` | `(branch_id, product_id)` | 60 | Branch × product menu mix detail |
| `discount_stacking_summary.csv` | `discount_tier` | 4 | Non-overlapping discount layer economics |
| `coupon_discount_summary.csv` | `coupon_id` | 6 | Coupon redemption & discount cost (contrasted with stale `coupons.used_count`) |
| `payment_summary.csv` | `(method, status)` | 18 | Payment transaction counts & amounts across all `1,000,000` rows |
| `order_status_summary.csv` | `(status, order_type)` | 10 | Authoritative `orders.status` reconciliation table |
| `delivery_zone_summary.csv` | `zone_id` | 5 | Delivery volume & objective zone-fee variance analysis |
| `delivery_fee_mismatch_investigation.csv` | `(zone_id, delivery_fee, branch)` | 15 | Granular cross-tab verifying `orders.delivery_fee = LEAST(zone_fee, 60)` across all branches |
| `review_rating_summary.csv` | `(product_id, is_completed_order_review)` | 39 | Product-level rating distribution (3–5★ truncation documented) |
| `review_branch_summary.csv` | `branch_id` | 3 | Branch-inferred rating averages (completed orders only) |
| `customer_distribution_summary.csv` | `customer_code` (anonymized) | 5,000 | PII-free customer order/spend distribution proving synthetic uniformity |
| `phase1_reconciliation_checks.csv` | `metric_key` | 18 | Automated assertion log comparing Phase 1 vs. Phase 0 benchmarks |
