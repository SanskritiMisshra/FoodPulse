# FoodPulse — Phase 4 Analytics Warehouse Design (`staging → analytics`)

**Design Date:** 2026-12-28  
**Authoritative Input Layer:** `staging` (17 typed, PII-stripped, quality-flagged tables; `raw` and `staging` remain strictly immutable during Phase 4)  
**Target Layer:** `analytics` (Conformed Star Schema + 9 BI-Ready Reporting Views + `foodpulse_bi_ro` Read-Only Access)  
**Dataset Disclosure:** Simulated *Juice Corner BD* operational database (3 Dhaka branches, BDT `৳`, 5% VAT, `2026-01-11` to `2026-06-21`)

---

## 1. Architectural Strategy & Design Validation

1. **Pure Kimball Star Schema:** Every fact table joins **exclusively** to conformed dimensions via integer surrogate keys (`*_sk` / `*_date_key`). There are **zero fact-to-fact foreign keys**, permanently eliminating the empirically verified **2.50×–2.995×** (`order_items`) and **163,314-order** (`reviews`) revenue double-counting traps.
2. **Sentinel Unknown Keys (`-1`):** Nullable operational references (`completed_at`, `paid_at`, `customer_id`, `zone_id`, `coupon_id`) map deterministically via `COALESCE(..., -1)` to explicit `-1` sentinel rows in `dim_date`, `dim_customer`, `dim_delivery_zone`, and `dim_coupon`. Every fact foreign key is `NOT NULL` and enforced by a validated PostgreSQL `FOREIGN KEY` constraint (`0` orphan or dangling keys possible).
3. **Exact `NUMERIC(12,2)` Financial Fidelity:** All 9 independent financial measures are stored using exact PostgreSQL `NUMERIC(12,2)` (zero `REAL`/`DOUBLE PRECISION`). `fact_order.stored_vat_bdt` sources `staging.stg_orders.tax_bdt` **verbatim** — never recalculated via PostgreSQL `ROUND()` — preserving all `1,247` source half-to-even banker's-rounding rows and exact `0.00` BDT reconciliation against Phase 0–3 benchmarks.
4. **Strict PII Isolation:** `staging` already strips all personal/credential fields; `analytics` exposes only anonymized surrogate codes (`CUST-00001`, `REST-001`) and grants `SELECT` on `analytics` to `foodpulse_bi_ro` while `raw`, `staging`, and `audit` remain strictly blocked.
5. **Single-Brand Honesty for `dim_restaurant`:** The source database contains no `raw.restaurants` table — it models one brand (**Juice Corner BD**, verified in read-only `raw.settings` `store_name = 'Juice Corner BD'`, `currency_symbol = '৳'`, `tax_percentage = '5.0'`). `analytics.dim_restaurant` is therefore implemented as a **1-row conformed brand dimension** (`is_single_brand_source = TRUE`) linked from `dim_branch` and all 4 facts — satisfying multi-restaurant extensibility without fabricating multi-brand data.
6. **Justified Optional Dimension (`dim_delivery_zone`) & Justified Omissions:**
   - **Included (`dim_delivery_zone`):** Strongly justified because `338,231` delivery orders (`61.47%`) hit the `60.00 BDT` delivery-fee cap across Zones 3–5; enables zone-level delivery volume & fee-variance reporting with explicit reference-only labels.
   - **Omitted (`dim_delivery_agent`, `fact_delivery`, `fact_order_status_history`):** Omitted from the core analytics layer because `deliveries` has `0` failures and `0.00` duration variance (`45.00` min constant across all `550,233` delivered rows), and `order_status_history` (`6.55M` rows) contradicts `deliveries` while introducing a `6.56×` join-multiplication hazard.

---

## 2. Dimension Table Specifications (8 Essential + 1 Justified Optional = 9 Dimensions)

| Table | Type | Grain | Primary Key | Natural / Business Key | Sentinel Row (`-1`) | Source Table(s) | SCD Policy & Justification |
|---|---|---|---|---|---|---|---|
| `analytics.dim_date` | Essential | 1 row / calendar date (`2025-11-01`..`2026-12-31`, `426` dates + `-1`) | `date_key` (`INTEGER`, `YYYYMMDD`) | `full_date` (`DATE`, UNIQUE) | `-1` (`Unknown / Pending`) | Generated spine ⟕ `DISTINCT staging.stg_holidays` | **Static Calendar.** Includes `is_complete_order_month` (`TRUE` only for `2026-02`..`2026-05`) and `is_holiday` / `holiday_name`. |
| `analytics.dim_restaurant` | Essential | 1 row / brand (`1` row: `Juice Corner BD`) | `restaurant_sk` (`INTEGER`) | `restaurant_code` (`'REST-001'`, UNIQUE) | None | Read-only `raw.settings` + `staging.stg_branches` | **SCD Type 1.** Single-brand source (`is_single_brand_source = TRUE`); no source change history. |
| `analytics.dim_branch` | Essential | 1 row / branch (`3` rows) | `branch_sk` (`INTEGER`) | `branch_bk` (`stg_branches.id`, UNIQUE) | None | `staging.stg_branches` | **SCD Type 1.** Links `restaurant_sk = 1` FK → `dim_restaurant`; excludes street address/phone. |
| `analytics.dim_customer` | Essential (Caveated) | 1 row / customer (`5,000` + `-1` sentinel = `5,001`) | `customer_sk` (`INTEGER`) | `customer_bk` (`stg_customers.id`, UNIQUE) | `-1` (`CUST-UNKNOWN`) | `staging.stg_customers` | **SCD Type 1.** Privacy-safe surrogate (`CUST-00001`); **zero PII**; **drops stale `loyalty_balance_raw`**; exposes `dq_orders_before_signup`. |
| `analytics.dim_category` | Essential | 1 row / menu category (`5` rows) | `category_sk` (`INTEGER`) | `category_bk` (`stg_categories.id`, UNIQUE) | None | `staging.stg_categories` | **SCD Type 1.** First-class conformed dimension joined directly from `fact_order_item`, `fact_review`, and `dim_product`. |
| `analytics.dim_product` | Essential | 1 row / menu item (`20` rows) | `product_sk` (`INTEGER`) | `product_bk` (`stg_products.id`, UNIQUE) | None | `staging.stg_products` ⋈ `staging.stg_categories` | **SCD Type 1.** `products.updated_at` is a single date (`2026-01-01`) and `order_items.unit_price` matches `catalog_price` on `100%` of lines — SCD Type 2 unjustified. Carries `category_sk` FK → `dim_category` + conformed `category_name`. |
| `analytics.dim_payment_method` | Essential | 1 row / payment method (`6` rows) | `payment_method_sk` (`INTEGER`) | `method_code` (`VARCHAR(20)`, UNIQUE) | None | Distinct `staging.stg_payments.method` | **Static Enum Dimension.** Deterministic `sk` (`1=cash, 2=card, 3=bkash, 4=nagad, 5=rocket, 6=gateway`) + `method_group` + `is_digital_payment`. |
| `analytics.dim_coupon` | Essential | 1 row / coupon (`6` + `-1` sentinel = `7`) | `coupon_sk` (`INTEGER`) | `coupon_bk` (`stg_coupons.id`, UNIQUE) | `-1` (`NO_COUPON`) | `staging.stg_coupons` | **SCD Type 1.** **Drops stale `used_count_raw`** (`190` vs `386,527`); exposes `is_freedel_coupon` and `discount_value_bdt`. |
| `analytics.dim_delivery_zone` | Optional (Justified) | 1 row / delivery zone (`5` + `-1` sentinel = `6`) | `zone_sk` (`INTEGER`) | `zone_bk` (`stg_delivery_zones.id`, UNIQUE) | `-1` (`Dine-in / N/A`) | `staging.stg_delivery_zones` | **SCD Type 1.** `standard_delivery_fee_bdt` and `zone_estimated_minutes_ref` labelled reference-only (not order SLA). |

---

## 3. Fact Table Specifications (4 Essential Facts)

### 3.1 `analytics.fact_order`
- **Grain:** Exactly **1 row per order** (`1,000,000` rows; `PRIMARY KEY (order_id)`).
- **Conformed Foreign Keys (`NOT NULL`):**
  - `placed_date_key` → `dim_date(date_key)` (role-playing: primary order date)
  - `completed_date_key` → `dim_date(date_key)` (role-playing: `-1` when `completed_at IS NULL`)
  - `restaurant_sk` → `dim_restaurant(restaurant_sk)`
  - `branch_sk` → `dim_branch(branch_sk)`
  - `customer_sk` → `dim_customer(customer_sk)` (`-1` if NULL)
  - `zone_sk` → `dim_delivery_zone(zone_sk)` (`-1` for `dine_in`)
  - `coupon_sk` → `dim_coupon(coupon_sk)` (`-1` when no coupon applied)
- **Independent Financial Measures (`NUMERIC(12,2)`, Additive within `fact_order`):**
  - `gross_item_value_bdt` — pre-aggregated `SUM(stg_order_items.gross_item_value_bdt)` per `order_id` (`1:1` CTE join)
  - `item_discount_bdt` — from `stg_orders.item_discount_bdt` (verified `== SUM(stg_order_items.item_discount_bdt)`)
  - `subtotal_bdt` — from `stg_orders.subtotal_bdt` (`= gross_item_value_bdt - item_discount_bdt`)
  - `coupon_discount_bdt` — from `stg_orders.coupon_discount_bdt`
  - `net_merchandise_revenue_bdt` — `= subtotal_bdt - coupon_discount_bdt`
  - `delivery_fee_bdt` — from `stg_orders.delivery_fee_bdt`
  - `net_operating_revenue_bdt` — `= net_merchandise_revenue_bdt + delivery_fee_bdt`
  - `stored_vat_bdt` — **verbatim `stg_orders.tax_bdt`** (NEVER recalculated via PostgreSQL `ROUND()`)
  - `gross_customer_billed_bdt` — from `stg_orders.total_amount_bdt` (`= net_operating_revenue_bdt + stored_vat_bdt`)
- **Non-Financial Counts, Degenerate Attributes & DQ Flags:** `order_number` (`UNIQUE`), `order_type`, `order_status`, `is_completed`, `is_cancelled`, `is_in_flight`, `item_line_count`, `total_units`, `loyalty_earned`, `cancellation_reason`, `placed_at`, `completed_at`, `dq_invalid_channel_status`, `dq_delivery_fee_zone_mismatch`, `dq_precedes_customer_created_at`, `dq_dine_in_freedel_coupon`, `dq_has_any_flag`.

### 3.2 `analytics.fact_order_item`
- **Grain:** Exactly **1 row per order item line** (`2,498,660` rows; `PRIMARY KEY (order_item_id)`).
- **Conformed Foreign Keys (`NOT NULL`):** `placed_date_key` → `dim_date`, `restaurant_sk` → `dim_restaurant`, `branch_sk` → `dim_branch`, `customer_sk` → `dim_customer`, `product_sk` → `dim_product`, `category_sk` → `dim_category`.
- **Degenerate Attributes (No FK to `fact_order`):** `order_id`, `order_type`, `order_status`, `is_completed_order`.
- **Line-Level Measures (`NUMERIC(12,2)`):** `quantity` (`INTEGER`), `unit_price_bdt`, `gross_item_value_bdt`, `item_discount_bdt`, `line_subtotal_bdt`.
- **Fan-Out Guard:** Intentionally excludes all order-level totals (`coupon_discount`, `delivery_fee`, `stored_vat`, `gross_customer_billed`).

### 3.3 `analytics.fact_payment`
- **Grain:** Exactly **1 row per payment transaction/attempt** (`1,000,000` rows; `PRIMARY KEY (payment_id)`).
- **Conformed Foreign Keys (`NOT NULL`):** `created_date_key` → `dim_date`, `paid_date_key` → `dim_date` (`-1` when unpaid), `restaurant_sk` → `dim_restaurant`, `branch_sk` → `dim_branch`, `customer_sk` → `dim_customer`, `payment_method_sk` → `dim_payment_method`.
- **Degenerate Attributes:** `order_id`, `order_status`, `payment_status`, `has_transaction_id`.
- **Measures (`NUMERIC(12,2)`):** `payment_amount_bdt`, `processed_refund_amount_bdt` (pre-aggregated from `stg_refunds WHERE status = 'processed' GROUP BY payment_id`), `refund_count`, `is_paid`, `is_pending`, `is_failed`, `is_refunded`.

### 3.4 `analytics.fact_review`
- **Grain:** Exactly **1 row per product review** (`748,743` rows; `PRIMARY KEY (review_id)`).
- **Conformed Foreign Keys (`NOT NULL`):** `review_date_key` → `dim_date`, `restaurant_sk` → `dim_restaurant`, `branch_sk` → `dim_branch`, `customer_sk` → `dim_customer`, `product_sk` → `dim_product`, `category_sk` → `dim_category`.
- **Degenerate Attributes (No FK to `fact_order`):** `order_id`, `parent_order_status`, `is_approved`, `is_completed_order_review`, `dq_non_completed_order_review`.
- **Measures:** `rating` (`SMALLINT`, `1..5`), `has_comment`, `comment_length`.

---

## 4. Financial Metric Rules, Order-Status Scope & Fan-Out Prevention

| Rule | Enforced Specification |
|---|---|
| **Completed-Order Scope (Default Revenue Scope)** | `fact_order.is_completed = TRUE` (`order_status = 'completed'`, `999,950` orders). Excludes `40` unpaid in-flight orders (`45,124.13 BDT` pending payments) and `10` cancelled/refunded orders (`12,653.00 BDT` refunded payments = `12,653.00 BDT` processed refunds). |
| **Treatment of Refunds & Cancellations** | Refunds are **never** subtracted from `paid` payments (`1,147,560,246.47 BDT`) because the `10` refunded orders already have `order_status = 'cancelled'` and `payment_status = 'refunded'`. Both completed revenue and cancelled/refunded/pending totals are reported side-by-side in `vw_executive_kpi_summary` and `vw_payment_method_analysis`. |
| **VAT Preservation** | Always aggregate `fact_order.stored_vat_bdt` (`53,124,392.47 BDT` completed). Never compute `ROUND(net_merchandise_revenue_bdt * 0.05, 2)` (which introduces `+12.47 BDT` drift across `1,247` banker-rounded rows). |
| **Item Discount Non-Double-Subtraction** | `item_discount_bdt` (`52,373,730.00 BDT` completed) is **already deducted** from `gross_item_value_bdt` (`1,141,327,650.00 BDT`) to yield `subtotal_bdt` (`1,088,953,920.00 BDT`). `coupon_discount_bdt` (`26,466,066.00 BDT`) is subtracted separately to yield `net_merchandise_revenue_bdt` (`1,062,487,854.00 BDT`). |
| **Fan-Out Prevention** | Multi-fact BI views (`vw_product_category_performance`, `vw_branch_performance`, `vw_executive_kpi_summary`) pre-aggregate each fact table in separate CTEs at the target dimension grain (`product_sk`, `branch_sk`, or global scalar) **before** joining — guaranteeing zero row multiplication. |

---

## 5. BI-Ready Reporting Views (9 Views in `analytics` Schema)

| View Name | Grain | Primary Fact Source(s) | Key Metrics & Caveat Controls |
|---|---|---|---|
| `analytics.vw_executive_kpi_summary` | 1 row (platform executive summary) | `fact_order` CTE + `fact_payment` CTE + `fact_review` CTE | All 9 completed financial metrics, AOV, completion/cancellation rates, pending & refunded payment totals, approved completed-order review average. |
| `analytics.vw_daily_revenue` | 1 row / order date (`162` rows) | `fact_order` ⋈ `dim_date` | Completed orders, all 9 financial fields, AOV, delivery share, `is_weekend`, `is_holiday`, `is_complete_order_month`. |
| `analytics.vw_monthly_revenue` | 1 row / calendar month (`6` rows) | `fact_order` ⋈ `dim_date` | Monthly totals for all 9 financial fields, active days, avg daily revenue, `is_complete_order_month` flag (explicitly marks Jan & Jun 2026 partial boundary months), MoM growth computed **only** for consecutive complete months (`Mar–May 2026`, `NULL` on partial boundary months!). |
| `analytics.vw_order_volume_and_status` | 1 row / `order_type` × `order_status` | `fact_order` | Exact volume, share %, billed amount, and `dq_invalid_channel_status` count across all `1,000,000` orders. |
| `analytics.vw_product_category_performance` | 1 row / product (`20` rows) | `fact_order_item` CTE ⟕ `fact_review` CTE ⋈ `dim_product` ⋈ `dim_category` | Completed units sold, distinct orders, gross item value, item discounts, line subtotal, category revenue share, completed-order avg rating & review count. |
| `analytics.vw_branch_performance` | 1 row / branch (`3` rows) | `fact_order` CTE ⟕ `fact_review` CTE ⋈ `dim_branch` ⋈ `dim_restaurant` | Completed orders, all 9 financial fields, AOV, delivery share, cancellation count/rate, completed-order avg rating. |
| `analytics.vw_payment_method_analysis` | 1 row / `method_code` × `payment_status` | `fact_payment` ⋈ `dim_payment_method` | Transaction count, payment amount, processed refund amount, share of paid volume, digital vs. cash grouping. |
| `analytics.vw_coupon_discount_analysis` | 1 row / `coupon_code` × `order_type` | `fact_order` ⋈ `dim_coupon` (where `coupon_sk > 0`) | Completed redemptions, total coupon discount, avg discount/order, associated net merchandise revenue & delivery fees; explicitly surfaces `FREEDEL` `dine_in` leakage (`1,449,700.00 BDT` completed / `1,449,750.00 BDT` all). Never uses stale `used_count`. |
| `analytics.vw_review_analysis` | 1 row / product × `is_completed_order_review` | `fact_review` ⋈ `dim_product` ⋈ `dim_category` | Review count, avg rating, 1★–5★ star counts (making the `0` 1–2★ synthetic floor explicit), approved %, comment %, separates the `33` non-completed-order reviews. |

---

## 6. Unsupported Analytics & Preserved Source Limitations

Explicitly **excluded** from `analytics` views and measures (per Phase 0–3 evidence):
1. **Delivery SLA / On-Time Rate / Rider Ranking:** Hardcoded `45.00`-minute zero-variance delivery durations and `0` failures.
2. **Customer Retention, Churn, Cohort Analysis & LTV:** Synthetic uniform `~200` orders/customer (`100%` repeat) and `44,010` orders preceding `customers.created_at`.
3. **Loyalty Program Balances:** `customers.loyalty_balance` matches `SUM(orders.loyalty_earned)` on `0/5,000` customers (`loyalty_used = 0` on all 1M orders); stale balance dropped from `dim_customer`.
4. **Coupon Redemption Cap Utilization:** `coupons.used_count` (`sum=190`) is stale vs. `386,527` actual redemptions; stale counter dropped from `dim_coupon`.
5. **Organic Sentiment Claims from Reviews:** Zero 1★ or 2★ reviews exist (`3–5★` only); star distribution exposed transparently in `vw_review_analysis`.
6. **Full-Month MoM Comparisons Involving Jan or Jun 2026:** Both boundary months cover only 21 days; `vw_monthly_revenue` marks `is_complete_order_month = FALSE` and sets `mom_net_merchandise_growth_pct = NULL` when either current or prior month is incomplete.
7. **Inventory Consumption & Causal Promotion Lift:** Sparse `46`-row `stock_movements` (`0` order outflows) excluded; descriptive discount metrics carry no causal claims.
