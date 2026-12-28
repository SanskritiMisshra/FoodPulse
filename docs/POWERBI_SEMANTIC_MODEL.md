# FoodPulse — Power BI Semantic Model Documentation

**Phase:** Phase 5 — Power BI Semantic Model & Enterprise Dashboards  
**Model Format:** Power BI Project (PBIP) — TMDL v4.0 (`compatibilityLevel: 1567`)  
**Storage Mode:** PostgreSQL 17 Import Mode (`analytics` schema only, `foodpulse_bi_ro`)  
**Dataset Context:** Simulated *Juice Corner BD* single-brand restaurant & delivery platform (3 Dhaka branches, BDT `৳`, 162 active days: `2026-01-11` to `2026-06-21`).

---

## 1. Architecture Overview

The semantic model mirrors the validated Phase 4 PostgreSQL Star Schema with **15 Tabular tables**, **21 single-direction relationships**, and **55 explicit DAX measures** (`discourageImplicitMeasures` enabled; `__PBI_TimeIntelligenceEnabled = 0` so Power BI never creates hidden auto-date bloat).

| Layer | Table Name | Source (`analytics.*`) | Imported Rows | Grain | Role in Model |
|---|---|---|---:|---|---|
| Conformed Dim | `dim_date` | `analytics.dim_date` (`date_key > 0`) | 426 | 1 row per calendar date (`2025-11-01`..`2026-12-31`) | Official Date Table (`dataCategory: Time`, `isKey` on `full_date`) |
| Conformed Dim | `dim_restaurant` | `analytics.dim_restaurant` | 1 | 1 row (`Juice Corner BD`) | Single-brand parent of `dim_branch` |
| Conformed Dim | `dim_branch` | `analytics.dim_branch` | 4 | 3 active branches + `-1` sentinel (W-02) | Branch hierarchy (`Dhanmondi`, `Gulshan`, `Banani`) |
| Conformed Dim | `dim_customer` | `analytics.dim_customer` | 5,001 | 5,000 surrogate customers + `-1` sentinel | Privacy-safe surrogate identity (zero PII; stale `loyalty_balance` dropped) |
| Conformed Dim | `dim_category` | `analytics.dim_category` | 5 | 5 menu categories | Parent of `dim_product` |
| Conformed Dim | `dim_product` | `analytics.dim_product` | 20 | 20 menu SKUs | Product catalog attributes & pricing |
| Conformed Dim | `dim_payment_method` | `analytics.dim_payment_method` | 6 | 6 payment methods | Digital vs cash settlement classification |
| Conformed Dim | `dim_coupon` | `analytics.dim_coupon` | 7 | 6 coupons + `-1` `NO_COUPON` sentinel | Coupon configuration (stale `used_count` dropped) |
| Conformed Dim | `dim_delivery_zone` | `analytics.dim_delivery_zone` | 6 | 5 Dhaka zones + `-1` sentinel | Delivery fee schedule reference |
| Essential Fact | `fact_order` | `analytics.fact_order` | 1,000,000 | 1 row per order | Order volume, channel, status, and 9-step financial pipeline |
| Essential Fact | `fact_order_item` | `analytics.fact_order_item` | 2,498,660 | 1 row per order line item | Menu demand (`quantity`) & item-grain revenue (`line_subtotal_bdt`) |
| Essential Fact | `fact_payment` | `analytics.fact_payment` | 1,000,000 | 1 row per payment attempt | Paid / pending / refunded settlement & pre-aggregated refunds |
| Essential Fact | `fact_review` | `analytics.fact_review` | 748,743 | 1 row per product review | Ratings (`3–5★` simulated floor) & completed-order flags |
| Measures Table | `_Measures` | Static M (`1` hidden row) | 1 | Dedicated measure container | Hosts all 55 explicit DAX measures in 6 Display Folders |
| Visual Helper | `_WaterfallStep` | Static M (`5` rows, hidden) | 5 | 5 financial waterfall steps | Drives Page 2 dynamic Revenue Composition Waterfall (zero double-counting) |

**Total Imported Fact Rows:** `5,247,403`  
**Total Imported Dimension Rows:** `5,476` (5,477 in PostgreSQL minus `date_key = -1` filtered out in `dim_date` for contiguous Date Table validity).

---

## 2. Star-Schema Relationships (21 Total — Zero Fact-to-Fact Links)

All 21 relationships are **Many-to-One (`* : 1`)**, **Single-Direction** filter propagation (`Dimension → Fact`), with **zero many-to-many** and **zero fact-to-fact** relationships.

| # | From Table (Many) | From Column | To Table (One) | To Column | Active | Purpose |
|---:|---|---|---|---|---|---|
| 1 | `dim_branch` | `restaurant_sk` | `dim_restaurant` | `restaurant_sk` | Active | Restaurant → Branch hierarchy |
| 2 | `dim_product` | `category_sk` | `dim_category` | `category_sk` | Active | Category → Product hierarchy |
| 3 | `fact_order` | `placed_date_key` | `dim_date` | `date_key` | Active | Primary order date axis |
| 4 | `fact_order` | `completed_date_key` | `dim_date` | `date_key` | Inactive | Role-playing completion date (`50` non-completed orders have `-1`) |
| 5 | `fact_order` | `branch_sk` | `dim_branch` | `branch_sk` | Active | Conformed branch slicing |
| 6 | `fact_order` | `customer_sk` | `dim_customer` | `customer_sk` | Active | Conformed customer surrogate |
| 7 | `fact_order` | `zone_sk` | `dim_delivery_zone` | `zone_sk` | Active | Delivery zone slicing |
| 8 | `fact_order` | `coupon_sk` | `dim_coupon` | `coupon_sk` | Active | Coupon governance slicing |
| 9 | `fact_order_item` | `placed_date_key` | `dim_date` | `date_key` | Active | Conformed order date on item grain |
| 10 | `fact_order_item` | `branch_sk` | `dim_branch` | `branch_sk` | Active | Conformed branch on item grain |
| 11 | `fact_order_item` | `customer_sk` | `dim_customer` | `customer_sk` | Active | Conformed customer on item grain |
| 12 | `fact_order_item` | `product_sk` | `dim_product` | `product_sk` | Active | Product & Category slicing on item grain |
| 13 | `fact_payment` | `created_date_key` | `dim_date` | `date_key` | Active | Primary payment creation date |
| 14 | `fact_payment` | `paid_date_key` | `dim_date` | `date_key` | Inactive | Role-playing payment settlement date (`50` unpaid have `-1`) |
| 15 | `fact_payment` | `branch_sk` | `dim_branch` | `branch_sk` | Active | Conformed branch on payment grain |
| 16 | `fact_payment` | `customer_sk` | `dim_customer` | `customer_sk` | Active | Conformed customer on payment grain |
| 17 | `fact_payment` | `payment_method_sk` | `dim_payment_method` | `payment_method_sk` | Active | Payment method slicing |
| 18 | `fact_review` | `review_date_key` | `dim_date` | `date_key` | Active | Conformed review date |
| 19 | `fact_review` | `branch_sk` | `dim_branch` | `branch_sk` | Active | Conformed branch on review grain |
| 20 | `fact_review` | `customer_sk` | `dim_customer` | `customer_sk` | Active | Conformed customer on review grain |
| 21 | `fact_review` | `product_sk` | `dim_product` | `product_sk` | Active | Product & Category slicing on review grain |

### Fan-Out & Double-Counting Prevention
- **No `fact_order ↔ fact_order_item` link:** Prevents order-level revenue (`net_merchandise_revenue_bdt`, `coupon_discount_bdt`, `delivery_fee_bdt`) from multiplying across the ~2.50 items per order. Product/category pages strictly use item-grain `fact_order_item` measures (`Product Line Subtotal`, `Units Sold`).
- **No `fact_order ↔ fact_review` or `fact_payment` link:** Multi-fact tables (such as Page 4 Branch Scorecard) aggregate each fact independently via conformed dimensions (`dim_branch`, `dim_date`).
- **Degenerate `order_type` scope rule:** Because `order_type` is stored as a degenerate attribute on `fact_order`, slicing `fact_order[order_type]` intentionally filters `fact_order` measures only and does not cross-filter `fact_order_item` or `fact_review`. Conformed dimensions (`dim_date`, `dim_branch`, `dim_product`, `dim_category`) propagate across all connected facts.

---

## 3. Fixed-Decimal Financial Precision & Key Hiding
- Every monetary column across `fact_order`, `fact_order_item`, `fact_payment`, and pricing dimensions is cast to Power BI **`decimal` (`Currency.Type`)** in Power Query M so VertiPaq uses exact 4-decimal fixed-point arithmetic — eliminating binary floating-point drift on 1M–2.5M row sums.
- All surrogate/technical keys (`*_sk`, `*_key`, `order_id`, `order_item_id`, `payment_id`, `review_id`), boolean flag columns, and raw numeric fact columns are **`isHidden: true`** so report authors consume only governed explicit DAX measures in `_Measures`.

---

## 4. Phase 4 Audit Findings Disposition (W-01, W-02, W-03)

| Finding | Decision | Evidence |
|---|---|---|
| **W-01** (`vw_product_category_performance` live SQL ~6.7s) | **Deferred (Documented)** | Power BI operates in **Import Mode** reading base star-schema tables directly; interactive DAX queries execute in `< 50 ms` against VertiPaq in memory, so materialized-view optimization on `vw_product_category_performance` is unnecessary for Phase 5. |
| **W-02** (`fact_review` INNER JOIN risked dropping NULL `order_id` reviews) | **Fixed & Verified** | Added `-1` (`Unknown / Unlinked Branch`) sentinel to `analytics.dim_branch` (`06`/`07` SQL) and switched `fact_review` to `LEFT JOIN staging.stg_orders` with `COALESCE(o.branch_id, -1)`. Verified via isolated regression test `test_w02_and_w03_regression_null_order_review_and_zero_item_order` (`PASSED`). |
| **W-03** (`fact_order` INNER JOIN risked dropping zero-item orders) | **Fixed & Verified** | Relaxed `item_line_count`/`total_units` constraints to `>= 0` and switched `fact_order` to `LEFT JOIN item_totals` with `COALESCE(..., 0)`. Verified via isolated regression test (`PASSED`); Analytics Batch 4 reconciled `30/30` checks and `20/20` financials (`0.00` BDT). |
