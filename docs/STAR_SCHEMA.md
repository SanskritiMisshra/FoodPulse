# FoodPulse — Phase 4 Analytics Star Schema Reference (`analytics` Schema)

**Schema:** `analytics` in PostgreSQL 17.12 (`foodpulse` on `D:\FoodPulse\pgdata`)  
**Objects:** `9` Conformed Dimensions (`5,476` rows) · `4` Fact Tables (`5,247,403` rows) · `9` BI-Ready Reporting Views (`analytics.vw_*`)  
**Storage Footprint:** `1,005.80 MiB` (`13` base tables + `27` FK constraints + `11` analytical indexes)

---

## 1. Star Schema Entity-Relationship Diagram

```mermaid
erDiagram
    dim_restaurant ||--o{ dim_branch : "restaurant_sk"
    dim_category ||--o{ dim_product : "category_sk"

    dim_date ||--o{ fact_order : "placed_date_key / completed_date_key"
    dim_restaurant ||--o{ fact_order : "restaurant_sk"
    dim_branch ||--o{ fact_order : "branch_sk"
    dim_customer ||--o{ fact_order : "customer_sk"
    dim_delivery_zone ||--o{ fact_order : "zone_sk"
    dim_coupon ||--o{ fact_order : "coupon_sk"

    dim_date ||--o{ fact_order_item : "placed_date_key"
    dim_restaurant ||--o{ fact_order_item : "restaurant_sk"
    dim_branch ||--o{ fact_order_item : "branch_sk"
    dim_customer ||--o{ fact_order_item : "customer_sk"
    dim_product ||--o{ fact_order_item : "product_sk"
    dim_category ||--o{ fact_order_item : "category_sk"

    dim_date ||--o{ fact_payment : "created_date_key / paid_date_key"
    dim_restaurant ||--o{ fact_payment : "restaurant_sk"
    dim_branch ||--o{ fact_payment : "branch_sk"
    dim_customer ||--o{ fact_payment : "customer_sk"
    dim_payment_method ||--o{ fact_payment : "payment_method_sk"

    dim_date ||--o{ fact_review : "review_date_key"
    dim_restaurant ||--o{ fact_review : "restaurant_sk"
    dim_branch ||--o{ fact_review : "branch_sk"
    dim_customer ||--o{ fact_review : "customer_sk"
    dim_product ||--o{ fact_review : "product_sk"
    dim_category ||--o{ fact_review : "category_sk"
```

> **Zero Fact-to-Fact Relationships:** `fact_order`, `fact_order_item`, `fact_payment`, and `fact_review` have **zero** foreign keys between them (`0` verified by `FK_CONSTRAINTS_VALIDATED`). All cross-domain BI reporting joins exclusively through conformed dimensions or pre-aggregated CTEs.

---

## 2. Dimension Inventory (`9` Tables — `5,476` Rows)

| Dimension | Rows | Surrogate PK | Natural Key (`UNIQUE`) | Sentinel (`-1`) | Key Attributes |
|---|---:|---|---|---|---|
| `analytics.dim_date` | `427` | `date_key` | `full_date` | Yes (`Unknown`) | `calendar_year`, `calendar_quarter`, `month_number`, `month_name`, `year_month`, `week_of_year`, `day_of_week_iso`, `is_weekend`, `is_holiday`, `holiday_name`, `is_complete_order_month` |
| `analytics.dim_restaurant` | `1` | `restaurant_sk` | `restaurant_code` | No | `restaurant_name` (`Juice Corner BD`), `currency_code` (`BDT`), `currency_symbol` (`৳`), `standard_vat_rate_pct` (`5.00`), `default_delivery_fee_bdt` (`50.00`), `active_branch_count` (`3`), `is_single_brand_source` (`TRUE`) |
| `analytics.dim_branch` | `3` | `branch_sk` | `branch_bk` | No | `restaurant_sk` (FK), `branch_name` (`Dhanmondi`, `Gulshan`, `Banani`), `latitude`, `longitude`, `is_active` |
| `analytics.dim_customer` | `5,001` | `customer_sk` | `customer_code` | Yes (`CUST-UNKNOWN`) | Privacy-safe surrogate only (**zero PII**, **stale `loyalty_balance` dropped**): `has_phone`, `has_email`, `phone_verified`, `email_verified`, `has_referrer`, `signup_date_raw`, `first_order_date`, `orders_before_signup_count`, `dq_orders_before_signup` |
| `analytics.dim_category` | `5` | `category_sk` | `category_bk` | No | `category_name`, `description`, `display_order`, `is_active` |
| `analytics.dim_product` | `20` | `product_sk` | `product_bk` | No | `category_sk` (FK), `category_name`, `product_name`, `catalog_price_bdt`, `discounted_price_bdt`, `has_catalog_discount`, `is_seasonal`, `is_available` |
| `analytics.dim_payment_method` | `6` | `payment_method_sk` | `method_code` | No | `method_code` (`cash`, `card`, `bkash`, `nagad`, `rocket`, `gateway`), `method_group` (`Cash`, `Card`, `Mobile Wallet`, `Gateway`), `is_digital_payment` |
| `analytics.dim_coupon` | `7` | `coupon_sk` | `coupon_code` | Yes (`NO_COUPON`) | **Stale `used_count` dropped**: `title`, `discount_type`, `discount_value_bdt`, `min_order_amount_bdt`, `max_discount_bdt`, `start_date`, `end_date`, `is_active`, `is_freedel_coupon` |
| `analytics.dim_delivery_zone` | `6` | `zone_sk` | `zone_bk` | Yes (`Dine-in / N/A`) | `zone_name`, `standard_delivery_fee_bdt` *(reference only)*, `min_order_amount_bdt`, `zone_estimated_minutes_ref` *(reference only, not SLA)*, `is_active` |

---

## 3. Fact Inventory (`4` Tables — `5,247,403` Rows)

| Fact Table | Verified Grain | Rows | PK | Conformed FKs (`NOT NULL`) | Key Measures (`NUMERIC(12,2)`) |
|---|---|---:|---|---|---|
| `analytics.fact_order` | 1 row / order | `1,000,000` | `order_id` | `placed_date_key`, `completed_date_key`, `restaurant_sk`, `branch_sk`, `customer_sk`, `zone_sk`, `coupon_sk` (7 FKs) | `gross_item_value_bdt`, `item_discount_bdt`, `subtotal_bdt`, `coupon_discount_bdt`, `net_merchandise_revenue_bdt`, `delivery_fee_bdt`, `net_operating_revenue_bdt`, `stored_vat_bdt`, `gross_customer_billed_bdt`, `item_line_count`, `total_units` |
| `analytics.fact_order_item` | 1 row / order line | `2,498,660` | `order_item_id` | `placed_date_key`, `restaurant_sk`, `branch_sk`, `customer_sk`, `product_sk`, `category_sk` (6 FKs) | `quantity`, `unit_price_bdt`, `gross_item_value_bdt`, `item_discount_bdt`, `line_subtotal_bdt` |
| `analytics.fact_payment` | 1 row / payment attempt | `1,000,000` | `payment_id` | `created_date_key`, `paid_date_key`, `restaurant_sk`, `branch_sk`, `customer_sk`, `payment_method_sk` (6 FKs) | `payment_amount_bdt`, `processed_refund_amount_bdt`, `refund_count` |
| `analytics.fact_review` | 1 row / product review | `748,743` | `review_id` | `review_date_key`, `restaurant_sk`, `branch_sk`, `customer_sk`, `product_sk`, `category_sk` (6 FKs) | `rating` (`1..5`, observed `3..5`), `has_comment`, `comment_length` |

---

## 4. Analytical Indexing & Role-Based Security

- **27 Validated Foreign Keys** (`2` dimension-to-dimension + `25` fact-to-dimension; `0` fact-to-fact).
- **11 Non-Redundant Analytical Indexes** covering date/status filtering (`idx_fo_placed_status`, `idx_fo_branch_date`), coupon/channel slicing (`idx_fo_coupon_type` partial index `WHERE coupon_sk > 0`), product/category sales (`idx_foi_product_comp`, `idx_foi_category_date`), payment analysis (`idx_fp_method_status`), and product/branch reviews (`idx_fr_product_comp`, `idx_fr_branch_comp`).
- **RBAC:** `foodpulse_bi_ro` holds `USAGE` + `SELECT` on all **22/22** `analytics` objects (9 dims + 4 facts + 9 views), is denied write operations (`DELETE`/`INSERT`/`UPDATE`), and has **0** privileges on `raw`, `staging`, and `audit`.
