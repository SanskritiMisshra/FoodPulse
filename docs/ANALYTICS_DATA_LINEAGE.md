# FoodPulse — Phase 4 End-to-End Analytics Data Lineage (`raw → staging → analytics`)

**Pipeline Chain:** Immutable CSVs (`data/raw/`) → `raw` (44 tables, Phase 2) → `staging` (17 typed tables + quarantine, Phase 3) → `analytics` (9 dims + 4 facts + 9 BI views, Phase 4)

---

## 1. Dimension Table Lineage

| Target (`analytics.*`) | Authoritative Input | Join / Derivation Logic | Governance / Exclusions |
|---|---|---|---|
| `dim_date` | Calendar spine (`2025-11-01`..`2026-12-31`) ⟕ `DISTINCT staging.stg_holidays` | `date_key = YYYYMMDD` + `-1` sentinel; `is_complete_order_month = TRUE` only for `2026-02`..`2026-05` | Deduplicates 9 branch-holiday rows to 3 distinct dates (`0` fan-out). |
| `dim_restaurant` | Read-only `raw.settings` + `staging.stg_branches` | Single conformed row (`restaurant_sk = 1`, `Juice Corner BD`, `BDT`, `৳`, `5.00%` VAT, `3` active branches) | `is_single_brand_source = TRUE`; no fabricated multi-restaurant rows. |
| `dim_branch` | `staging.stg_branches` | `branch_sk = id`, `restaurant_sk = 1` | Street `address` & `phone` stripped at `staging`. |
| `dim_customer` | `staging.stg_customers` | `customer_sk = id` + `-1` (`CUST-UNKNOWN`) sentinel | **Zero PII** (`name`, `phone`, `email`, `password_hash`, `referral_code` stripped in `staging`); **stale `loyalty_balance_raw` dropped** here. |
| `dim_category` | `staging.stg_categories` | `category_sk = id` | SCD Type 1. |
| `dim_product` | `staging.stg_products` ⋈ `staging.stg_categories` | `product_sk = id`, `category_sk = category_id` | Conforms `category_name` & `category_display_order` alongside `category_sk` FK. |
| `dim_payment_method` | `DISTINCT staging.stg_payments(method, method_group)` | Deterministic `sk = 1..6` + `is_digital_payment` | Static conformed channel dimension. |
| `dim_coupon` | `staging.stg_coupons` | `coupon_sk = id` + `-1` (`NO_COUPON`) sentinel | **Stale `used_count_raw` dropped**; flags `is_freedel_coupon`. |
| `dim_delivery_zone` | `staging.stg_delivery_zones` | `zone_sk = id` + `-1` (`Dine-in / N/A`) sentinel | `standard_delivery_fee_bdt` & `zone_estimated_minutes_ref` labelled reference-only. |

---

## 2. Fact Table Lineage

| Target (`analytics.*`) | Authoritative Input(s) | Pre-Aggregation & Fan-Out Control | Key Lineage Transformations |
|---|---|---|---|
| `fact_order` | `staging.stg_orders` ⋈ `CTE(staging.stg_order_items GROUP BY order_id)` | Child `stg_order_items` aggregated to `1 row / order_id` **before** joining (`1,000,000 → 1,000,000`, `0` fan-out) | `stored_vat_bdt = stg_orders.tax_bdt` verbatim; nullable FKs (`completed_date_key`, `customer_sk`, `zone_sk`, `coupon_sk`) mapped via `COALESCE(..., -1)`; carries `_batch_id` → `audit.analytics_batches`. |
| `fact_order_item` | `staging.stg_order_items` ⋈ `staging.stg_orders` ⋈ `staging.stg_products` | Strictly `N:1` joins on unique parent PKs (`2,498,660 → 2,498,660`, `0` fan-out) | Pulls `placed_date_key`, `branch_sk`, `customer_sk`, `category_sk`, and degenerate `order_status`/`is_completed_order`; **zero order-level revenue columns**. |
| `fact_payment` | `staging.stg_payments` ⋈ `staging.stg_orders` ⋈ `analytics.dim_payment_method` ⟕ `CTE(staging.stg_refunds GROUP BY payment_id)` | Child `stg_refunds` pre-aggregated by `payment_id` **before** joining (`1,000,000 → 1,000,000`, `0` fan-out) | `paid_date_key = COALESCE(..., -1)`; separates `payment_amount_bdt` from `processed_refund_amount_bdt`. |
| `fact_review` | `staging.stg_reviews` ⋈ `staging.stg_orders` ⋈ `staging.stg_products` | Strictly `N:1` joins on unique parent PKs (`748,743 → 748,743`, `0` fan-out) | Pulls `branch_sk`, `category_sk`, `parent_order_status`, `is_completed_order_review`, `dq_non_completed_order_review`. |

---

## 3. Orchestration & Reproducibility Lineage

| Execution Step | Ordered SQL Script | Python Module | Audit Record |
|---|---|---|---|
| 1. Schema & Audit DDL | [06_create_analytics_schema.sql](../sql/06_create_analytics_schema.sql) | [analytics_builder.py](../src/foodpulse/warehouse/analytics_builder.py) | `audit.analytics_batches` |
| 2. Dimension Upsert Load | [07_load_analytics_dimensions.sql](../sql/07_load_analytics_dimensions.sql) | `AnalyticsBuilder.build()` | `audit.analytics_table_logs` (`DIMENSION`) |
| 3. Fact Truncate & Load | [08_load_analytics_facts.sql](../sql/08_load_analytics_facts.sql) | `AnalyticsBuilder.build()` | `audit.analytics_table_logs` (`FACT`) |
| 4. FKs, Indexes & `ANALYZE` | [09_add_analytics_constraints_and_indexes.sql](../sql/09_add_analytics_constraints_and_indexes.sql) | `AnalyticsBuilder.build()` | `pg_constraint` (`27` validated FKs) |
| 5. BI Views & RBAC Grants | [10_create_analytics_views.sql](../sql/10_create_analytics_views.sql) | `AnalyticsBuilder.build()` | `audit.analytics_table_logs` (`VIEW`) |
| 6. Independent Validation | CLI [run_phase4.py](../src/foodpulse/warehouse/run_phase4.py) | [analytics_validator.py](../src/foodpulse/warehouse/analytics_validator.py) | `audit.analytics_validation_results` + `reports/phase_4/` |
