# FoodPulse — Source-to-Target Lineage Mapping (Phase 0.11)

**Machine-Readable Export:** [source_to_target_mapping.csv](../reports/phase_0/source_to_target_mapping.csv)  
**Target Architecture:** PostgreSQL `raw` → `staging` → `analytics` (Star Schema)

---

## 1. Layer Transformation Contract

| Layer | Purpose | Allowed Operations | Prohibited Operations |
|---|---|---|---|
| **`raw`** | Source-faithful landing zone | Bulk `COPY` of selected CSVs + load metadata (`_source_file`, `_batch_id`, `_loaded_at`) | Business filtering, row deletion, metric calculation |
| **`staging`** | Typed, standardized, quality-flagged layer | Strict PostgreSQL typing (`NUMERIC(12,2)`, `TIMESTAMP`, enums), DQ flags (`dq_invalid_channel_status`, `is_completed_order_review`), PII stripping/masking views, deduplication guard | Silent row drops (preserve 100% row-count reconciliation with `raw`) |
| **`analytics`** | Conformed Star Schema for SQL & Power BI | Surrogate keys, role-playing `dim_date`, denormalized `dim_product`, pre-aggregated child measures (`refunds` → `fact_payment`), KPI views | Mixing fact grains or exposing customer/staff PII |

---

## 2. Dimension Table Lineage (8 Dimensions)

| Target Table | Source Table(s) | Join / Key Logic | Selected Attributes & Transformations | PII & Governance Rule | Priority |
|---|---|---|---|---|---|
| `analytics.dim_date` | Generated calendar spine + `staging.holidays` | Spine `2025-11-01`..`2026-12-31`; `LEFT JOIN holidays` | `date_key (YYYYMMDD)`, calendar attributes, `is_weekend`, `is_holiday`, `is_complete_order_month` (`FALSE` for Jan/Jun 2026) | No PII | **Phase 1 Core** |
| `analytics.dim_branch` | `staging.branches` | `branches.id -> branch_bk` | `branch_sk`, `branch_name`, `latitude`, `longitude`, `is_active` | Exclude `phone` & raw street `address` from public BI exports | **Phase 1 Core** |
| `analytics.dim_customer` | `staging.customers` | `customers.id -> customer_bk` + sentinel `-1` (`Walk-in / Unknown`) | `customer_sk`, `customer_code`, `phone_verified`, `email_verified`, `loyalty_balance`, `has_referrer`, `signup_date` | **DROP** `name`, `phone`, `email`, `password_hash`, `referral_code` | **Phase 1 Core** |
| `analytics.dim_product` | `staging.products` ⋈ `staging.categories` | `products.category_id = categories.id` | `product_sk`, `product_bk`, `product_name`, `category_id`, `category_name`, `category_display_order`, `catalog_price`, `discounted_price`, `is_seasonal`, `is_available` | No PII | **Phase 1 Core** |
| `analytics.dim_delivery_agent` | `staging.delivery_personnel` ⋈ `staging.users` | `delivery_personnel.user_id = users.id` | `agent_sk`, `agent_bk`, `agent_code`, `branch_id`, `vehicle_type`, `availability`, `is_active` | **DROP** `users.name`, `email`, `phone`, `password_hash`, `vehicle_number`, `license_number` | **Phase 1 Core** |
| `analytics.dim_delivery_zone` | `staging.delivery_zones` | `delivery_zones.id -> zone_bk` + sentinel `-1` (`Dine-in / N/A`) | `zone_sk`, `zone_name`, `standard_delivery_fee`, `min_order_amount`, `zone_estimated_minutes`, `is_active` | No PII | **Phase 1 Core** |
| `analytics.dim_payment_method` | `staging.payments` (`DISTINCT method`) | `method -> method_bk` | `payment_method_sk`, `method_code`, `method_group` (`Cash`, `Card`, `Mobile Wallet`, `Gateway`) | No PII | **Phase 1 Core** |
| `analytics.dim_coupon` | `staging.coupons` | `coupons.id -> coupon_bk` + sentinel `-1` (`No Coupon`) | `coupon_sk`, `coupon_code`, `title`, `discount_type`, `discount_value`, `min_order_amount`, `max_discount`, `start_date`, `end_date`, `is_active` | **DROP stale `used_count`** | **Phase 1 Core** |

---

## 3. Fact Table Lineage (5 Phase-1 Core + 2 Phase-2 Optional)

| Target Table | Source Table(s) | Verified Grain & Join Strategy | Mapped Measures & Derived Fields | Key DQ / Grain Rules | Priority |
|---|---|---|---|---|---|
| `analytics.fact_order` | `staging.orders` ⟕ `staging.customer_addresses` | 1 row / `orders.id`; left join `customer_addresses` solely for `zone_id` | `subtotal_bdt`, `item_discount_bdt`, `coupon_discount_bdt`, `net_food_revenue_bdt (= subtotal - coupon_discount)`, `delivery_fee_bdt`, `tax_bdt`, `total_amount_bdt`, `loyalty_earned`, `loyalty_used`, `is_completed`, `is_cancelled`, `dq_invalid_channel_status` | **DROP PII snapshots** (`recipient_name`, `recipient_phone`, `address_snapshot`); never subtract `item_discount_bdt` from `subtotal_bdt` | **Phase 1 Core** |
| `analytics.fact_order_item` | `staging.order_items` ⋈ `staging.orders` | 1 row / `order_items.id`; join `orders` for `placed_at`, `branch_id`, `customer_id`, `status`, `order_type` | `quantity`, `unit_price_bdt`, `gross_item_sales_bdt (= quantity * unit_price)`, `item_discount_bdt`, `line_subtotal_bdt` | **NEVER store `orders.total_amount` here** (prevents `2.995×` double counting) | **Phase 1 Core** |
| `analytics.fact_payment` | `staging.payments` ⟕ `CTE(refunds GROUP BY payment_id)` ⋈ `staging.orders` | 1 row / `payments.id` | `payment_amount_bdt`, `refunded_amount_bdt`, `net_collected_bdt`, `is_paid`, `is_pending`, `is_failed`, `is_refunded` | Pre-aggregate `refunds` by `payment_id` before join; drop raw `gateway_response` if unused | **Phase 1 Core** |
| `analytics.fact_delivery` | `staging.deliveries` ⋈ `staging.orders` ⟕ `staging.customer_addresses` | 1 row / `deliveries.id` (`1:1` with delivery orders) | `is_delivered`, `is_failed`, `placed_to_delivered_min`, `assign_to_pickup_min`, `pickup_to_delivered_min`, `is_synthetic_constant_duration` | Explicitly flag zero-variance duration limitation; drop `proof_image_url` | **Phase 1 Core** |
| `analytics.fact_review` | `staging.reviews` ⟕ `staging.orders` | 1 row / `reviews.id` | `rating`, `is_approved`, `is_completed_order_review` | Flag 33 reviews on non-completed orders; exclude free-text `comment` from Power BI import if large | **Phase 1 Core** |
| `analytics.fact_order_status_history` | `staging.order_status_history` ⋈ `staging.orders` | 1 row / `order_status_history.id` | `stage_duration_min` (via `LEAD` over `order_id, created_at`), `status_seq_num` | Optional Phase 2 (`6.55M` rows); document contradiction vs `deliveries` | **Phase 2 Optional** |
| `analytics.fact_coupon_redemption` | `staging.coupon_redemptions` ⋈ `staging.orders` | 1 row / `coupon_redemptions.id` | `discount_amount_bdt` | Optional Phase 2 (currently 1:1 with `fact_order` where `coupon_id IS NOT NULL`) | **Phase 2 Optional** |

---

## 4. Source Tables Recommended for Phase 1 Loading vs. Deferred/Excluded

- **Recommended for Phase 1 Core Load (16 tables — `5,809,359` rows, `40.1%` of total rows, `100%` of reliable BI value):**
  `branches`, `holidays`, `categories`, `products`, `customers`, `customer_addresses`, `delivery_zones`, `users` (non-PII fields only), `delivery_personnel`, `coupons`, `orders`, `order_items`, `payments`, `refunds`, `deliveries`, `reviews` *(with `coupon_redemptions` as an optional 17th audit table, `6,195,886` rows total)*.
- **Deferred to Phase 2 Optional (11 tables):** `order_status_history` (`6,550,136` rows), `coupon_redemptions` (`386,527` rows), `support_tickets`, `ticket_messages`, `loyalty_transactions`, `referrals`, `favorites`, `promotions`, `product_promotions`, `dining_tables`, `operating_hours`.
- **Excluded from Analytics Implementation (17 tables):**
  - *Security/Auth/UI/Telemetry (11):* `auth_tokens`, `otp_verifications`, `password_resets`, `activity_logs`, `banners`, `settings`, `product_images`, `carts`, `cart_items`, `notifications`, `delivery_tracking`.
  - *Sparse Inventory/Procurement (6):* `ingredients`, `product_ingredients`, `suppliers`, `purchase_orders`, `purchase_order_items`, `stock_movements`.
