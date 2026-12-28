# FoodPulse — Phase 3 Staging Transformation Rules & Source-to-Target Mapping

**Source Schema:** `raw` (immutable)  
**Target Schema:** `staging` (17 typed tables + `stg_rejected_records`)  
**Lineage Columns on Every Staging Table:** `_batch_id` (`BIGINT`), `_source_table` (`VARCHAR(100)`), `_staged_at` (`TIMESTAMPTZ`), plus original source primary key `id` (`INTEGER PRIMARY KEY`).

---

## 1. Global Cleaning & Normalization Rules

| Dimension | Standardized Rule |
|---|---|
| **Strings & Whitespace** | All free-text/label fields trimmed via `BTRIM()`; empty or whitespace-only strings normalized to `NULL` via `NULLIF(BTRIM(col), '')`. |
| **Codes & Enums** | Enum columns cast from `raw.*` PostgreSQL enums to normalized lowercase `VARCHAR` with explicit `CHECK` constraints; `coupons.code` normalized via `UPPER(BTRIM(code))`. |
| **Financial Values** | Every monetary column explicitly cast to `NUMERIC(12,2)` with `CHECK (>= 0)`. Zero floating-point arithmetic. |
| **Timestamps** | Standardized as `TIMESTAMP WITHOUT TIME ZONE`, explicitly documented as timezone-naive local Dhaka operational time (never falsely converted to UTC). |
| **Boolean Flags & NULL Safety** | Every `dq_*` boolean flag wrapped in `COALESCE(..., FALSE)` (`NOT NULL DEFAULT FALSE`) to prevent SQL three-valued `NULL` propagation when optional FKs (`coupon_id`, `order_id`, `delivered_at`) are `NULL`. |
| **Deduplication Guard** | `ROW_NUMBER() OVER (PARTITION BY id ORDER BY ctid)` retains `rn = 1` and routes any `rn > 1` or `id IS NULL` row to `staging.stg_rejected_records` (`HARD_REJECT`). |
| **PII Removal** | Personal/credential attributes are excluded from `staging` projections and replaced with non-identifying codes (`CUST-00001`, `USER-0001`, `RIDER-01`) or boolean presence indicators (`has_phone`, `has_email`). |

---

## 2. Table-by-Table Source-to-Target Rules (All 17 Staged Tables)

| # | Source (`raw.*`) | Target (`staging.*`) | Key Transformations & Derived Columns | Hard-Reject Rules (`HARD_REJECT`) | Explicit DQ Flags (`dq_*`) |
|---:|---|---|---|---|---|
| 1 | `branches` (`3`) | `stg_branches` | Trim `name` → `branch_name`; drop street `address`/`phone`; cast coords `NUMERIC(10,7)`. | NULL/dup PK, empty `name`. | `dq_valid_coordinates` |
| 2 | `holidays` (`9`) | `stg_holidays` | Trim `reason`; `COALESCE(is_closed, TRUE)`. | NULL/dup PK, NULL `holiday_date`, orphan `branch_id`. | `dq_has_any_flag` |
| 3 | `categories` (`5`) | `stg_categories` | Trim `name`/`description`; `COALESCE(display_order, 0)`. | NULL/dup PK, empty `name`. | `dq_has_any_flag` |
| 4 | `products` (`20`) | `stg_products` | Cast `price` → `catalog_price`, `discounted_price` `NUMERIC(12,2)`; derive `has_catalog_discount`. | NULL/dup PK, orphan `category_id`, empty `name`, negative/NULL `price`. | `dq_discount_exceeds_price` |
| 5 | `delivery_zones` (`5`) | `stg_delivery_zones` | Rename `delivery_fee` → `standard_delivery_fee` (`NUMERIC(12,2)`), `estimated_minutes` → `zone_estimated_minutes`. | NULL/dup PK, empty `name`, negative fees, `estimated_minutes <= 0`. | `dq_has_any_flag` |
| 6 | `coupons` (`6`) | `stg_coupons` | Uppercase `code`; retain `used_count_raw`; compute `actual_redemption_count` from `raw.coupon_redemptions`. | NULL/dup PK, empty `code`, invalid `discount_type`, negative values. | `dq_stale_used_count` (+ `SOFT_QUARANTINE`) |
| 7 | `customers` (`5,000`) | `stg_customers` | **Strip PII** (`name`, `phone`, `email`, `password_hash`, `referral_code`); create `customer_code`; compute `computed_loyalty_earned`, `first_order_placed_at`, `orders_before_signup_count`. | NULL/dup PK. | `dq_stale_loyalty_balance`, `dq_orders_before_signup` |
| 8 | `customer_addresses` (`6,627`) | `stg_customer_addresses` | **Strip PII** (`recipient_name`, `recipient_phone`, `address_line`, `landmark`, `delivery_instructions`); keep `zone_id`, `area`, `city`, `postal_code`, coords. | NULL/dup PK, orphan `customer_id`, orphan `zone_id`. | `dq_valid_coordinates`, `dq_missing_zone` |
| 9 | `users` (`20`) | `stg_users` | **Strip PII** (`name`, `email`, `phone`, `password_hash`); create `user_code`; normalize `role`. | NULL/dup PK, orphan `branch_id`, invalid `role`. | `dq_has_any_flag` |
| 10 | `delivery_personnel` (`6`) | `stg_delivery_personnel` | **Strip PII** (`vehicle_number`, `license_number`); create `agent_code`; normalize `availability`. | NULL/dup PK, orphan `user_id`. | `dq_valid_coordinates` |
| 11 | `orders` (`1,000,000`) | `stg_orders` | **Strip PII snapshots** (`recipient_name`, `recipient_phone`, `address_snapshot`); lookup `zone_id` via 1:1 `stg_customer_addresses`; derive `is_completed`, `is_cancelled`, `net_merchandise_revenue_bdt (= subtotal - coupon_discount)`, `net_operating_revenue_bdt (= subtotal - coupon_discount + delivery_fee)`; preserve stored source `tax_bdt` verbatim (never recompute via PG `ROUND()`); cross-check latest `raw.order_status_history`. | NULL/dup PK, NULL/blank `order_number`, orphan `branch_id`/`customer_id`/`address_id`/`coupon_id`, NULL `placed_at`, invalid `order_type`/`status`, negative/NULL monetary cols, `coupon_discount > subtotal`, exact `total_amount` formula diff `> 0.00`. | `dq_invalid_channel_status` (+ `SOFT_QUARANTINE`), `dq_status_history_mismatch`, `dq_delivery_fee_zone_mismatch`, `dq_precedes_customer_created_at`, `dq_dine_in_freedel_coupon`, `dq_financial_formula_mismatch` |
| 12 | `order_items` (`2,498,660`) | `stg_order_items` | Derive `gross_item_value_bdt = (quantity * unit_price)::NUMERIC(12,2)`, `line_subtotal_bdt`, `has_special_instructions`. | NULL/dup PK, orphan `order_id`/`product_id`, `quantity <= 0`, negative/NULL price/discount/subtotal, exact line-math diff `> 0.00`. | `dq_line_math_mismatch` |
| 13 | `payments` (`1,000,000`) | `stg_payments` | Derive `method_group` (`Cash`, `Card`, `Mobile Wallet`, `Gateway`); drop raw `gateway_response`; cross-check parent `stg_orders.total_amount_bdt` & `status`. | NULL/dup PK, orphan `order_id`, negative/NULL `amount`, invalid `method`/`status`. | `dq_order_amount_mismatch`, `dq_status_order_mismatch` |
| 14 | `refunds` (`10`) | `stg_refunds` | Exact `NUMERIC(12,2)` `amount_bdt`; trim `reason`; cross-check `stg_payments.amount_bdt`. | NULL/dup PK, orphan `order_id`/`payment_id`, negative/NULL `amount`, invalid `status`. | `dq_exceeds_payment_amount` |
| 15 | `coupon_redemptions` (`386,527`) | `stg_coupon_redemptions` | Exact `NUMERIC(12,2)` `discount_amount_bdt`; cross-check `stg_orders.coupon_discount_bdt` & `FREEDEL` on `dine_in`. | NULL/dup PK, orphan `coupon_id`/`customer_id`/`order_id`, negative/NULL `discount_amount`. | `dq_order_coupon_discount_mismatch`, `dq_dine_in_freedel` |
| 16 | `deliveries` (`550,245`) | `stg_deliveries` | Drop `proof_image_url`/`delivery_notes`; derive `assign_to_pickup_min`, `pickup_to_delivered_min`, `placed_to_delivered_min` (`NUMERIC(10,2)`). | NULL/dup PK, orphan `order_id`/`delivery_person_id`, invalid `status`. | `dq_synthetic_constant_duration`, `dq_timestamp_sequence_invalid` |
| 17 | `reviews` (`748,743`) | `stg_reviews` | Compute `has_comment`, `comment_length`; join `stg_orders.status` to derive `is_completed_order_review`. | NULL/dup PK, orphan `customer_id`/`product_id`/`order_id`, `rating NOT BETWEEN 1 AND 5`. | `dq_non_completed_order_review` (+ `SOFT_QUARANTINE`) |

---

## 3. Verified Financial Pipeline Definitions (Preserved Identically from Phase 0–2)

- **Gross Item Value:** `SUM(stg_order_items.gross_item_value_bdt)` where `stg_orders.status = 'completed'`
- **Item Discounts:** `SUM(stg_orders.item_discount_bdt)` (`= SUM(stg_order_items.item_discount_bdt)`) — **already deducted** inside `subtotal_bdt`; never subtracted a second time.
- **Order Subtotal:** `SUM(stg_orders.subtotal_bdt)` (`= Gross Item Value - Item Discounts`)
- **Net Merchandise Revenue:** `SUM(stg_orders.net_merchandise_revenue_bdt)` (`= subtotal_bdt - coupon_discount_bdt`)
- **Net Operating Revenue:** `SUM(stg_orders.net_operating_revenue_bdt)` (`= net_merchandise_revenue_bdt + delivery_fee_bdt`)
- **Gross Customer Billed:** `SUM(stg_orders.total_amount_bdt)` (`= net_operating_revenue_bdt + tax_bdt`; `5%` VAT on `net_merchandise_revenue_bdt`)
- **Authoritative Order Status:** `stg_orders.status` (never `order_status_history`). Completed revenue scope = `status = 'completed'` (`999,950` orders).
