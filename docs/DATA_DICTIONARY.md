# FoodPulse — Complete Source Data Dictionary (Phase 0.4)

**Generated from Verified Audit Outputs:** [column_profiles.json](../reports/phase_0/column_profiles.json) · [column_profiles.csv](../reports/phase_0/column_profiles.csv) · [schema_inventory.json](../reports/phase_0/schema_inventory.json)

**Coverage:** 44 source tables · 371 columns · 14,486,962 total records. All PII/security-sensitive fields are explicitly flagged (`PII=Yes`) and their sample values are redacted/masked.

---

## 1. `activity_logs` (15,010 rows | PK: `id` | 10 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 15,010 | `1.0` .. `15010.0` | No | PK |
| `user_id` | `INTEGER` | integer | Yes | 0.00% | 10 | `1.0` .. `10.0` | No | FK -> `users.id` |
| `action` | `VARCHAR(100)` | categorical (low-cardinality text) | No | 0.00% | 2 | `login` .. `updated_status` | No | created / updated / deleted / login / etc. |
| `entity_type` | `VARCHAR(100)` | categorical (low-cardinality text) | Yes | 0.00% | 2 | `order` .. `user` | No | vals: order(15,000), user(10) |
| `entity_id` | `INTEGER` | integer | Yes | 0.00% | 15,000 | `1.0` .. `15000.0` | No |  |
| `old_values` | `JSONB` | json | Yes | 0.07% | 1 | `{"status": "in_prep"}` | No | vals: {"status": "in_prep"}(15,000) |
| `new_values` | `JSONB` | json | Yes | 0.00% | 2 | `{"status": "ready"}` .. `{"status": "success"}` | No | vals: {"status": "ready"}(15,000), {"status": "success"}(10) |
| `ip_address` | `VARCHAR(50)` | categorical (low-cardinality text) | Yes | 0.00% | 2 | `<MASKED_PII>` | **Yes** |  |
| `user_agent` | `VARCHAR(255)` | categorical (low-cardinality text) | Yes | 0.00% | 2 | `<MASKED_PII>` | **Yes** |  |
| `created_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 14,482 | `2026-01-11 08:00:00` .. `2026-07-06 09:15:00` | No | span=2026-01-11..2026-07-06 |

## 2. `auth_tokens` (50 rows | PK: `id` | 9 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 50 | `1.0` .. `50.0` | No | PK |
| `tokenable_type` | `tokenable_type` | categorical (enum) | No | 0.00% | 2 | `customer` .. `user` | No | vals: customer(30), user(20) |
| `tokenable_id` | `INTEGER` | integer | No | 0.00% | 30 | `1.0` .. `30.0` | No | polymorphic FK to customers.id or users.id |
| `token_hash` | `VARCHAR(255)` | text | No | 0.00% | 50 | `<MASKED_PII>` | **Yes** | UNIQUE |
| `device_info` | `VARCHAR(255)` | categorical (low-cardinality text) | Yes | 0.00% | 3 | `Android App` .. `Safari on iOS` | No | vals: Chrome on Windows(31), Safari on iOS(11), Android App(8) |
| `ip_address` | `VARCHAR(50)` | text | Yes | 0.00% | 45 | `<MASKED_PII>` | **Yes** |  |
| `last_used_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 50 | `2026-01-21 17:31:43` .. `2026-05-27 02:27:11` | No | span=2026-01-21..2026-05-27 |
| `expires_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 50 | `2026-02-20 17:31:43` .. `2026-06-26 02:27:11` | No | span=2026-02-20..2026-06-26 |
| `created_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 50 | `2026-01-21 17:31:43` .. `2026-05-27 02:27:11` | No | span=2026-01-21..2026-05-27 |

## 3. `banners` (5 rows | PK: `id` | 9 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 5 | `1.0` .. `5.0` | No | PK |
| `branch_id` | `INTEGER` | integer | Yes | 80.00% | 1 | `1.0` | No | FK -> `branches.id`; NULL = applies to all branches |
| `title` | `VARCHAR(255)` | categorical (low-cardinality text) | Yes | 0.00% | 5 | `Dhanmondi Branch Exclusi` .. `Summer Mango Splash Fest` | No | vals: Summer Mango Splash Fest(1), Download Our Mobile App(1), Dhanmondi Branch Exclusive Offer(1), Refreshing Smoothies Selection(1), Earn Double Loyalty Points on Weekends(1) |
| `image_url` | `VARCHAR(255)` | categorical (low-cardinality text) | No | 0.00% | 5 | `https://juicecorner.bd/b` | No | vals: https://juicecorner.bd/banners/mango_fest.jpg(1), https://juicecorner.bd/banners/app_download.jpg(1), https://juicecorner.bd/banners/dhanmondi_special.jpg(1), https://juicecorner.bd/banners/smoothies.jpg(1), https://juicecorner.bd/banners/loyalty_weekend.jpg(1) |
| `link_url` | `VARCHAR(255)` | categorical (low-cardinality text) | Yes | 0.00% | 5 | `/category/smoothies` .. `/promotions/summer` | No | vals: /promotions/summer(1), /download(1), /menu(1), /category/smoothies(1), /loyalty(1) |
| `display_order` | `INTEGER` | integer | Yes | 0.00% | 5 | `1.0` .. `5.0` | No | mean=3.0, med=3.0 |
| `start_date` | `DATE` | date | Yes | 0.00% | 4 | `2026-01-01 00:00:00` .. `2026-06-01 00:00:00` | No | span=2026-01-01..2026-06-01 |
| `end_date` | `DATE` | date | Yes | 0.00% | 4 | `2026-06-30 00:00:00` .. `2026-12-31 00:00:00` | No | span=2026-06-30..2026-12-31 |
| `is_active` | `BOOLEAN` | boolean | Yes | 0.00% | 1 | `True` | No | vals: True(5) |

## 4. `branches` (3 rows | PK: `id` | 9 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 3 | `1.0` .. `3.0` | No | PK |
| `name` | `VARCHAR(255)` | categorical (low-cardinality text) | No | 0.00% | 3 | `Banani Branch` .. `Gulshan Branch` | No | vals: Dhanmondi Branch(1), Gulshan Branch(1), Banani Branch(1) |
| `address` | `TEXT` | categorical (low-cardinality text) | Yes | 0.00% | 3 | `<MASKED_PII>` | **Yes** |  |
| `phone` | `VARCHAR(50)` | categorical (low-cardinality text) | Yes | 0.00% | 3 | `<MASKED_PII>` | **Yes** |  |
| `latitude` | `DECIMAL(10,7)` | decimal/float | Yes | 0.00% | 3 | `23.7461` .. `23.7936` | No | mean=23.7734, med=23.7805 |
| `longitude` | `DECIMAL(10,7)` | decimal/float | Yes | 0.00% | 3 | `90.3742` .. `90.4168` | No | mean=90.3984, med=90.4043 |
| `is_active` | `BOOLEAN` | boolean | Yes | 0.00% | 1 | `True` | No | vals: True(3) |
| `created_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 3 | `2025-12-01 10:00:00` .. `2025-12-10 10:00:00` | No | span=2025-12-01..2025-12-10 |
| `updated_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 1 | `2026-01-01 10:00:00` | No | span=2026-01-01..2026-01-01 |

## 5. `cart_items` (45 rows | PK: `id` | 6 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 45 | `1.0` .. `45.0` | No | PK |
| `cart_id` | `INTEGER` | integer | No | 0.00% | 25 | `1.0` .. `25.0` | No | FK -> `carts.id` |
| `product_id` | `INTEGER` | integer | No | 0.00% | 18 | `1.0` .. `20.0` | No | FK -> `products.id` |
| `quantity` | `INTEGER` | integer | No | 0.00% | 3 | `1.0` .. `3.0` | No | mean=2.0, med=2.0 |
| `special_instructions` | `TEXT` | categorical (low-cardinality text) | Yes | 17.78% | 3 | `Extra ice` .. `No ice` | No | vals: Extra ice(14), Less sugar(12), No ice(11) |
| `added_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 25 | `2026-05-31 09:45:42` .. `2026-06-25 14:38:23` | No | span=2026-05-31..2026-06-25 |

## 6. `carts` (25 rows | PK: `id` | 4 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 25 | `1.0` .. `25.0` | No | PK |
| `customer_id` | `INTEGER` | integer | No | 0.00% | 25 | `1.0` .. `25.0` | No | UNIQUE; FK -> `customers.id` |
| `updated_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 25 | `2026-05-31 09:45:42` .. `2026-06-25 14:38:23` | No | span=2026-05-31..2026-06-25 |
| `created_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 25 | `2026-05-31 09:45:42` .. `2026-06-25 14:38:23` | No | span=2026-05-31..2026-06-25 |

## 7. `categories` (5 rows | PK: `id` | 7 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 5 | `1.0` .. `5.0` | No | PK |
| `name` | `VARCHAR(255)` | categorical (low-cardinality text) | No | 0.00% | 5 | `Fresh Juices` .. `Smoothies` | No | vals: Fresh Juices(1), Smoothies(1), Milkshakes(1), Mocktails(1), Healthy Snacks(1) |
| `description` | `TEXT` | categorical (low-cardinality text) | Yes | 0.00% | 5 | `100% natural cold-presse` .. `Thick and creamy fruit b` | No | vals: 100% natural cold-pressed juices without added sugar(1), Thick and creamy fruit blends with yogurt or almond milk(1), Rich dairy shakes made with premium ice cream and fresh fruits(1), Refreshing non-alcoholic party drinks with mint and citrus juice(1), Fresh salads, sandwiches, and fruit bowls(1) |
| `display_order` | `INTEGER` | integer | Yes | 0.00% | 5 | `1.0` .. `5.0` | No | mean=3.0, med=3.0 |
| `is_active` | `BOOLEAN` | boolean | Yes | 0.00% | 1 | `True` | No | vals: True(5) |
| `created_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 1 | `2025-12-01 10:00:00` | No | span=2025-12-01..2025-12-01 |
| `updated_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 1 | `2026-01-01 10:00:00` | No | span=2026-01-01..2026-01-01 |

## 8. `coupon_redemptions` (386,527 rows | PK: `id` | 6 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 386,527 | `1.0` .. `386527.0` | No | PK |
| `coupon_id` | `INTEGER` | integer | No | 0.00% | 6 | `1.0` .. `6.0` | No | FK -> `coupons.id` |
| `customer_id` | `INTEGER` | integer | No | 0.00% | 5,000 | `1.0` .. `5000.0` | No | FK -> `customers.id` |
| `order_id` | `INTEGER` | integer | No | 0.00% | 386,527 | `1.0` .. `1000000.0` | No | FK -> `orders.id` |
| `discount_amount` | `DECIMAL(10,2)` | decimal/float | No | 0.00% | 70 | `22.0` .. `100.0` | No | mean=68.4749, med=50.0 |
| `redeemed_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 381,286 | `2026-01-11 08:00:00` .. `2026-06-21 07:59:51` | No | span=2026-01-11..2026-06-21 |

## 9. `coupons` (6 rows | PK: `id` | 15 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 6 | `1.0` .. `6.0` | No | PK |
| `code` | `VARCHAR(100)` | categorical (low-cardinality text) | No | 0.00% | 6 | `EID50` .. `WELCOME10` | No | UNIQUE |
| `title` | `VARCHAR(255)` | categorical (low-cardinality text) | Yes | 0.00% | 6 | `Eid Special Flat Off` .. `Smoothie Day` | No | vals: New User Offer(1), Juice Lover Deal(1), Eid Special Flat Off(1), Smoothie Day(1), Free Delivery Offer(1) |
| `description` | `TEXT` | categorical (low-cardinality text) | Yes | 0.00% | 6 | `10% off on your first or` .. `Flat 50 BDT off to cover` | No | vals: 10% off on your first order(1), 20% discount on orders above 300 BDT(1), Flat 50 BDT discount on any order(1), 15% off on all smoothies(1), Flat 50 BDT off to cover delivery fee(1) |
| `discount_type` | `discount_type` | categorical (enum) | No | 0.00% | 2 | `fixed` .. `percent` | No | vals: percent(3), fixed(3) |
| `discount_value` | `DECIMAL(10,2)` | decimal/float | No | 0.00% | 5 | `10.0` .. `100.0` | No | mean=40.8333, med=35.0 |
| `min_order_amount` | `DECIMAL(10,2)` | decimal/float | Yes | 0.00% | 6 | `150.0` .. `600.0` | No | mean=308.3333, med=275.0 |
| `max_discount` | `DECIMAL(10,2)` | decimal/float | Yes | 50.00% | 3 | `50.0` .. `100.0` | No | mean=73.3333, med=70.0 |
| `usage_limit` | `INTEGER` | integer | Yes | 16.67% | 5 | `100.0` .. `500.0` | No | mean=300.0, med=300.0; global limit, NULL = unlimited |
| `per_customer_limit` | `INTEGER` | integer | Yes | 0.00% | 3 | `1.0` .. `3.0` | No | mean=1.6667, med=1.5 |
| `used_count` | `INTEGER` | integer | Yes | 0.00% | 6 | `10.0` .. `50.0` | No | mean=31.6667, med=32.5 |
| `start_date` | `DATE` | date | Yes | 0.00% | 5 | `2026-01-01 00:00:00` .. `2026-05-01 00:00:00` | No | span=2026-01-01..2026-05-01 |
| `end_date` | `DATE` | date | Yes | 0.00% | 5 | `2026-03-28 00:00:00` .. `2026-12-31 00:00:00` | No | span=2026-03-28..2026-12-31 |
| `is_active` | `BOOLEAN` | boolean | Yes | 0.00% | 2 | `False` .. `True` | No | vals: True(5), False(1) |
| `created_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 6 | `2025-12-15 10:00:00` .. `2026-04-25 10:00:00` | No | span=2025-12-15..2026-04-25 |

## 10. `customer_addresses` (6,627 rows | PK: `id` | 16 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 6,627 | `1.0` .. `6627.0` | No | PK |
| `customer_id` | `INTEGER` | integer | No | 0.00% | 5,000 | `1.0` .. `5000.0` | No | FK -> `customers.id` |
| `zone_id` | `INTEGER` | integer | Yes | 0.00% | 5 | `1.0` .. `5.0` | No | FK -> `delivery_zones.id` |
| `label` | `VARCHAR(100)` | categorical (low-cardinality text) | Yes | 0.00% | 2 | `Home` .. `Office` | No | Home, Office, Hostel |
| `recipient_name` | `VARCHAR(255)` | text | Yes | 0.00% | 898 | `<MASKED_PII>` | **Yes** |  |
| `recipient_phone` | `VARCHAR(50)` | text | Yes | 0.00% | 5,000 | `<MASKED_PII>` | **Yes** |  |
| `address_line` | `VARCHAR(255)` | text | No | 0.00% | 5,404 | `<MASKED_PII>` | **Yes** |  |
| `area` | `VARCHAR(255)` | categorical (low-cardinality text) | Yes | 0.00% | 5 | `Banani` .. `Uttara` | No | vals: Mirpur(1,423), Uttara(1,328), Banani(1,320), Gulshan(1,283), Dhanmondi(1,273) |
| `city` | `VARCHAR(255)` | categorical (low-cardinality text) | Yes | 0.00% | 1 | `Dhaka` | No | vals: Dhaka(6,627) |
| `postal_code` | `VARCHAR(20)` | categorical (low-cardinality text) | Yes | 0.00% | 5 | `1201` .. `1205` | No | vals: 1204(1,423), 1205(1,328), 1203(1,320), 1202(1,283), 1201(1,273) |
| `landmark` | `VARCHAR(255)` | categorical (low-cardinality text) | Yes | 0.00% | 5 | `<MASKED_PII>` | **Yes** |  |
| `delivery_instructions` | `TEXT` | categorical (low-cardinality text) | Yes | 0.00% | 1 | `Please call upon arrival` | No | vals: Please call upon arrival(6,627) |
| `latitude` | `DECIMAL(10,7)` | decimal/float | Yes | 0.00% | 501 | `23.74` .. `23.79` | No | mean=23.7652, med=23.7653 |
| `longitude` | `DECIMAL(10,7)` | decimal/float | Yes | 0.00% | 401 | `90.37` .. `90.41` | No | mean=90.3902, med=90.3904 |
| `is_default` | `BOOLEAN` | boolean | Yes | 0.00% | 2 | `False` .. `True` | No | vals: True(5,000), False(1,627) |
| `created_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 4,995 | `2026-01-01 08:09:00` .. `2026-02-01 07:56:08` | No | span=2026-01-01..2026-02-01 |

## 11. `customers` (5,000 rows | PK: `id` | 12 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 5,000 | `1.0` .. `5000.0` | No | PK |
| `name` | `VARCHAR(255)` | text | No | 0.00% | 898 | `<MASKED_PII>` | **Yes** |  |
| `phone` | `VARCHAR(50)` | text | Yes | 0.00% | 5,000 | `<MASKED_PII>` | **Yes** | UNIQUE |
| `email` | `VARCHAR(255)` | text | Yes | 0.00% | 5,000 | `<MASKED_PII>` | **Yes** | UNIQUE |
| `password_hash` | `VARCHAR(255)` | categorical (low-cardinality text) | Yes | 0.00% | 1 | `<MASKED_PII>` | **Yes** |  |
| `phone_verified` | `BOOLEAN` | boolean | Yes | 0.00% | 1 | `<MASKED_PII>` | **Yes** |  |
| `email_verified` | `BOOLEAN` | boolean | Yes | 0.00% | 1 | `<MASKED_PII>` | **Yes** |  |
| `loyalty_balance` | `INTEGER` | integer | Yes | 0.00% | 501 | `0.0` .. `500.0` | No | mean=250.5254, med=253.0 |
| `referral_code` | `VARCHAR(100)` | text | Yes | 0.00% | 5,000 | `<MASKED_PII>` | **Yes** | UNIQUE |
| `referred_by` | `INTEGER` | integer | Yes | 70.28% | 1,145 | `1.0` .. `4835.0` | No | FK -> `customers.id`; mean=1269.9085, med=987.0 |
| `created_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 4,995 | `2026-01-01 08:09:00` .. `2026-02-01 07:56:08` | No | span=2026-01-01..2026-02-01 |
| `updated_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 4,994 | `2026-02-01 08:07:01` .. `2026-03-03 07:52:35` | No | span=2026-02-01..2026-03-03 |

## 12. `deliveries` (550,245 rows | PK: `id` | 10 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 550,245 | `1.0` .. `550245.0` | No | PK |
| `order_id` | `INTEGER` | integer | No | 0.00% | 550,245 | `1.0` .. `1000000.0` | No | UNIQUE; FK -> `orders.id` |
| `delivery_person_id` | `INTEGER` | integer | Yes | 0.00% | 6 | `1.0` .. `6.0` | No | FK -> `delivery_personnel.id` |
| `status` | `delivery_status` | categorical (enum) | Yes | 0.00% | 2 | `delivered` .. `on_way` | No | vals: delivered(550,233), on_way(12) |
| `assigned_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 539,280 | `2026-01-11 08:15:00` .. `2026-06-21 08:14:51` | No | span=2026-01-11..2026-06-21 |
| `picked_up_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 539,280 | `2026-01-11 08:25:00` .. `2026-06-21 08:24:51` | No | span=2026-01-11..2026-06-21 |
| `delivered_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 539,268 | `2026-01-11 08:45:00` .. `2026-06-21 08:31:55` | No | span=2026-01-11..2026-06-21 |
| `delivery_notes` | `TEXT` | categorical (low-cardinality text) | Yes | 0.00% | 1 | `Delivered to recipient s` | No | vals: Delivered to recipient safely(550,245) |
| `failure_reason` | `TEXT` | text | Yes | 100.00% | 0 | `—` | No |  |
| `proof_image_url` | `VARCHAR(255)` | text | Yes | 0.00% | 550,233 | `https://juicecorner.bd/p` | No |  |

## 13. `delivery_personnel` (6 rows | PK: `id` | 8 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 6 | `1.0` .. `6.0` | No | PK |
| `user_id` | `INTEGER` | integer | No | 0.00% | 6 | `15.0` .. `20.0` | No | UNIQUE; FK -> `users.id` |
| `vehicle_type` | `VARCHAR(100)` | categorical (low-cardinality text) | Yes | 0.00% | 2 | `Bicycle` .. `Motorcycle` | No | vals: Motorcycle(4), Bicycle(2) |
| `vehicle_number` | `VARCHAR(100)` | categorical (low-cardinality text) | Yes | 0.00% | 5 | `<MASKED_PII>` | **Yes** |  |
| `license_number` | `VARCHAR(100)` | categorical (low-cardinality text) | Yes | 0.00% | 5 | `<MASKED_PII>` | **Yes** |  |
| `availability` | `delivery_availability` | categorical (enum) | Yes | 0.00% | 3 | `available` .. `offline` | No | vals: available(3), busy(2), offline(1) |
| `current_latitude` | `DECIMAL(10,7)` | decimal/float | Yes | 0.00% | 6 | `23.745` .. `23.794` | No | mean=23.7733, med=23.7805 |
| `current_longitude` | `DECIMAL(10,7)` | decimal/float | Yes | 0.00% | 6 | `90.373` .. `90.417` | No | mean=90.3979, med=90.404 |

## 14. `delivery_tracking` (1,650,735 rows | PK: `id` | 5 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 1,600,000+ | `1.0` .. `1650735.0` | No | PK |
| `delivery_id` | `INTEGER` | integer | No | 0.00% | 550,245 | `1.0` .. `550245.0` | No | FK -> `deliveries.id` |
| `latitude` | `DECIMAL(10,7)` | decimal/float | No | 0.00% | 301 | `23.75` .. `23.78` | No | mean=23.765, med=23.765 |
| `longitude` | `DECIMAL(10,7)` | decimal/float | No | 0.00% | 301 | `90.38` .. `90.41` | No | mean=90.395, med=90.395 |
| `recorded_at` | `TIMESTAMP` | timestamp | No | 0.00% | 1,508,229+ | `2026-01-11 08:25:00` .. `2026-06-21 08:36:51` | No | span=2026-01-11..2026-06-21 |

## 15. `delivery_zones` (5 rows | PK: `id` | 6 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 5 | `1.0` .. `5.0` | No | PK |
| `name` | `VARCHAR(255)` | categorical (low-cardinality text) | No | 0.00% | 5 | `Dhanmondi / Mohammadpur ` .. `Uttara / Airport Area` | No | vals: Dhanmondi / Mohammadpur Area(1), Gulshan / Banani Area(1), Mirpur / Shyamoli Area(1), Uttara / Airport Area(1), Motijheel / Old Dhaka Area(1) |
| `delivery_fee` | `DECIMAL(10,2)` | decimal/float | Yes | 0.00% | 5 | `50.0` .. `100.0` | No | mean=72.0, med=70.0 |
| `min_order_amount` | `DECIMAL(10,2)` | decimal/float | Yes | 0.00% | 3 | `200.0` .. `300.0` | No | mean=230.0, med=200.0 |
| `estimated_minutes` | `INTEGER` | integer | Yes | 0.00% | 5 | `30.0` .. `50.0` | No | mean=40.0, med=40.0 |
| `is_active` | `BOOLEAN` | boolean | Yes | 0.00% | 1 | `True` | No | vals: True(5) |

## 16. `dining_tables` (30 rows | PK: `id` | 7 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 30 | `1.0` .. `30.0` | No | PK; named dining_tables to avoid SQL reserved word |
| `branch_id` | `INTEGER` | integer | No | 0.00% | 3 | `1.0` .. `3.0` | No | FK -> `branches.id` |
| `table_number` | `VARCHAR(50)` | categorical (low-cardinality text) | No | 0.00% | 10 | `T-01` .. `T-10` | No | vals: T-01(3), T-02(3), T-03(3), T-04(3), T-05(3) |
| `capacity` | `INTEGER` | integer | Yes | 0.00% | 3 | `2.0` .. `6.0` | No | mean=3.9333, med=4.0 |
| `status` | `table_status` | categorical (enum) | Yes | 0.00% | 3 | `available` .. `reserved` | No | vals: available(17), occupied(9), reserved(4) |
| `qr_code` | `VARCHAR(255)` | categorical (low-cardinality text) | Yes | 0.00% | 30 | `QR-BR1-T01` .. `QR-BR3-T10` | No | UNIQUE |
| `is_active` | `BOOLEAN` | boolean | Yes | 0.00% | 1 | `True` | No | vals: True(30) |

## 17. `favorites` (10,000 rows | PK: `id` | 4 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 10,000 | `1.0` .. `10000.0` | No | PK |
| `customer_id` | `INTEGER` | integer | No | 0.00% | 4,408 | `1.0` .. `5000.0` | No | FK -> `customers.id` |
| `product_id` | `INTEGER` | integer | No | 0.00% | 20 | `1.0` .. `20.0` | No | FK -> `products.id` |
| `created_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 9,998 | `2026-01-11 08:11:51` .. `2026-06-01 07:50:19` | No | span=2026-01-11..2026-06-01 |

## 18. `holidays` (9 rows | PK: `id` | 5 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 9 | `1.0` .. `9.0` | No | PK |
| `branch_id` | `INTEGER` | integer | No | 0.00% | 3 | `1.0` .. `3.0` | No | FK -> `branches.id` |
| `holiday_date` | `DATE` | date | No | 0.00% | 3 | `2026-02-21 00:00:00` .. `2026-04-14 00:00:00` | No | span=2026-02-21..2026-04-14 |
| `reason` | `VARCHAR(255)` | categorical (low-cardinality text) | Yes | 0.00% | 3 | `Independence Day` .. `Pahela Baishakh` | No | vals: International Mother Language Day(3), Independence Day(3), Pahela Baishakh(3) |
| `is_closed` | `BOOLEAN` | boolean | Yes | 0.00% | 1 | `True` | No | vals: True(9) |

## 19. `ingredients` (20 rows | PK: `id` | 8 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 20 | `1.0` .. `20.0` | No | PK |
| `name` | `VARCHAR(255)` | categorical (low-cardinality text) | No | 0.00% | 20 | `Avocado` .. `Whole Milk` | No |  |
| `unit` | `ingredient_unit` | categorical (enum) | No | 0.00% | 4 | `gram` .. `piece` | No | vals: kg(12), liter(4), piece(3), gram(1) |
| `current_stock` | `DECIMAL(10,3)` | decimal/float | Yes | 0.00% | 14 | `20.0` .. `2000.0` | No | mean=233.275, med=90.0 |
| `reorder_level` | `DECIMAL(10,3)` | decimal/float | Yes | 0.00% | 10 | `5.0` .. `500.0` | No | mean=51.25, med=17.5 |
| `cost_per_unit` | `DECIMAL(10,2)` | decimal/float | Yes | 0.00% | 18 | `1.5` .. `1500.0` | No | mean=333.075, med=190.0 |
| `is_active` | `BOOLEAN` | boolean | Yes | 0.00% | 1 | `True` | No | vals: True(20) |
| `created_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 1 | `2025-12-01 10:00:00` | No | span=2025-12-01..2025-12-01 |

## 20. `loyalty_transactions` (5,000 rows | PK: `id` | 8 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 5,000 | `1.0` .. `5000.0` | No | PK |
| `customer_id` | `INTEGER` | integer | No | 0.00% | 5,000 | `1.0` .. `5000.0` | No | FK -> `customers.id` |
| `order_id` | `INTEGER` | integer | Yes | 100.00% | 0 | `—` | No | FK -> `orders.id` |
| `type` | `loyalty_txn_type` | categorical (enum) | No | 0.00% | 1 | `earn` | No | vals: earn(5,000) |
| `points` | `INTEGER` | integer | No | 0.00% | 1 | `50.0` | No | mean=50.0, med=50.0 |
| `balance_after` | `INTEGER` | integer | Yes | 0.00% | 1 | `50.0` | No | mean=50.0, med=50.0 |
| `description` | `VARCHAR(255)` | categorical (low-cardinality text) | Yes | 0.00% | 1 | `Welcome bonus points` | No | vals: Welcome bonus points(5,000) |
| `created_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 4,995 | `2026-01-01 08:09:00` .. `2026-02-01 07:56:08` | No | span=2026-01-01..2026-02-01 |

## 21. `notifications` (50,030 rows | PK: `id` | 10 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 50,030 | `1.0` .. `50030.0` | No | PK |
| `recipient_type` | `notification_recipient_type` | categorical (enum) | No | 0.00% | 1 | `customer` | No | vals: customer(50,030) |
| `recipient_id` | `INTEGER` | integer | No | 0.00% | 5,000 | `1.0` .. `5000.0` | No | polymorphic FK |
| `order_id` | `INTEGER` | integer | Yes | 0.06% | 50,000 | `1.0` .. `50000.0` | No | FK -> `orders.id` |
| `type` | `VARCHAR(100)` | categorical (low-cardinality text) | No | 0.00% | 2 | `order_status` .. `promotional` | No | vals: order_status(50,000), promotional(30) |
| `title` | `VARCHAR(255)` | categorical (low-cardinality text) | No | 0.00% | 2 | `Order Confirmed!` .. `Summer Offer is Here!` | No | vals: Order Confirmed!(50,000), Summer Offer is Here!(30) |
| `message` | `TEXT` | text | Yes | 0.00% | 50,001 | `Get 20% off on all fresh` .. `Your order #ORD-2026-999` | No |  |
| `is_read` | `BOOLEAN` | boolean | Yes | 0.00% | 2 | `False` .. `True` | No | vals: True(50,000), False(30) |
| `sent_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 48,190 | `2026-01-11 08:00:00` .. `2026-05-01 10:00:00` | No | span=2026-01-11..2026-05-01 |
| `read_at` | `TIMESTAMP` | timestamp | Yes | 0.06% | 48,189 | `2026-01-11 08:02:00` .. `2026-01-19 09:52:47` | No | span=2026-01-11..2026-01-19 |

## 22. `operating_hours` (21 rows | PK: `id` | 6 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 21 | `1.0` .. `21.0` | No | PK |
| `branch_id` | `INTEGER` | integer | No | 0.00% | 3 | `1.0` .. `3.0` | No | FK -> `branches.id` |
| `day` | `day_of_week` | categorical (enum) | No | 0.00% | 7 | `fri` .. `wed` | No | vals: mon(3), tue(3), wed(3), thu(3), fri(3) |
| `open_time` | `TIME` | time | Yes | 0.00% | 1 | `09:00:00` | No | vals: 09:00:00(21) |
| `close_time` | `TIME` | time | Yes | 0.00% | 1 | `23:00:00` | No | vals: 23:00:00(21) |
| `is_closed` | `BOOLEAN` | boolean | Yes | 0.00% | 1 | `False` | No | vals: False(21) |

## 23. `order_items` (2,498,660 rows | PK: `id` | 8 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 1,600,000+ | `1.0` .. `2498660.0` | No | PK |
| `order_id` | `INTEGER` | integer | No | 0.00% | 1,000,000 | `1.0` .. `1000000.0` | No | FK -> `orders.id` |
| `product_id` | `INTEGER` | integer | No | 0.00% | 20 | `1.0` .. `20.0` | No | FK -> `products.id` |
| `quantity` | `INTEGER` | integer | No | 0.00% | 3 | `1.0` .. `3.0` | No | mean=1.9992, med=2.0 |
| `unit_price` | `DECIMAL(10,2)` | decimal/float | No | 0.00% | 12 | `150.0` .. `320.0` | No | mean=228.4865, med=220.0; frozen at order time |
| `discount` | `DECIMAL(10,2)` | decimal/float | Yes | 0.00% | 6 | `0.0` .. `90.0` | No | mean=20.9618, med=0.0 |
| `subtotal` | `DECIMAL(12,2)` | decimal/float | No | 0.00% | 37 | `150.0` .. `870.0` | No | mean=435.837, med=440.0 |
| `special_instructions` | `TEXT` | categorical (low-cardinality text) | Yes | 24.97% | 3 | `Extra cold` .. `No sugar` | No | vals: Less ice(625,166), Extra cold(624,784), No sugar(624,772) |

## 24. `order_status_history` (6,550,136 rows | PK: `id` | 6 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 1,600,000+ | `1.0` .. `6550136.0` | No | PK |
| `order_id` | `INTEGER` | integer | No | 0.00% | 1,000,000 | `1.0` .. `1000000.0` | No | FK -> `orders.id` |
| `status` | `order_status` | categorical (enum) | No | 0.00% | 9 | `cancelled` .. `served` | No | vals: pending(1,000,000), confirmed(1,000,000), in_prep(999,990), ready(999,979), completed(999,956) |
| `changed_by` | `INTEGER` | integer | Yes | 0.00% | 9 | `6.0` .. `14.0` | No | FK -> `users.id`; mean=10.0, med=10.0 |
| `notes` | `TEXT` | categorical (low-cardinality text) | Yes | 0.00% | 9 | `Order status updated to ` | No | vals: Order status updated to pending(1,000,000), Order status updated to confirmed(1,000,000), Order status updated to in_prep(999,990), Order status updated to ready(999,979), Order status updated to completed(999,956) |
| `created_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 1,595,016+ | `2026-01-11 08:00:00` .. `2026-06-21 08:35:44` | No | span=2026-01-11..2026-06-21 |

## 25. `orders` (1,000,000 rows | PK: `id` | 28 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 1,000,000 | `1.0` .. `1000000.0` | No | PK |
| `order_number` | `VARCHAR(100)` | text | No | 0.00% | 1,000,000 | `ORD-2026-0001` .. `ORD-2026-999999` | No | UNIQUE |
| `customer_id` | `INTEGER` | integer | Yes | 0.00% | 5,000 | `1.0` .. `5000.0` | No | FK -> `customers.id`; nullable for walk-in |
| `branch_id` | `INTEGER` | integer | No | 0.00% | 3 | `1.0` .. `3.0` | No | FK -> `branches.id` |
| `order_type` | `order_type` | categorical (enum) | No | 0.00% | 2 | `delivery` .. `dine_in` | No | vals: delivery(550,264), dine_in(449,736) |
| `table_id` | `INTEGER` | integer | Yes | 55.03% | 30 | `1.0` .. `30.0` | No | FK -> `dining_tables.id`; required if dine_in |
| `address_id` | `INTEGER` | integer | Yes | 44.97% | 6,627 | `<MASKED_PII>` | **Yes** | FK -> `customer_addresses.id`; required if delivery |
| `coupon_id` | `INTEGER` | integer | Yes | 61.35% | 6 | `1.0` .. `6.0` | No | FK -> `coupons.id` |
| `recipient_name` | `VARCHAR(255)` | text | Yes | 44.97% | 898 | `<MASKED_PII>` | **Yes** |  |
| `recipient_phone` | `VARCHAR(50)` | text | Yes | 44.97% | 5,000 | `<MASKED_PII>` | **Yes** |  |
| `address_snapshot` | `TEXT` | text | Yes | 44.97% | 5,404 | `<MASKED_PII>` | **Yes** |  |
| `delivery_latitude` | `DECIMAL(10,7)` | decimal/float | Yes | 44.97% | 501 | `23.74` .. `23.79` | No | mean=23.7652, med=23.7654 |
| `delivery_longitude` | `DECIMAL(10,7)` | decimal/float | Yes | 44.97% | 401 | `90.37` .. `90.41` | No | mean=90.3903, med=90.3905 |
| `status` | `order_status` | categorical (enum) | Yes | 0.00% | 5 | `cancelled` .. `ready` | No | vals: completed(999,950), out_for_delivery(18), in_prep(11), ready(11), cancelled(10) |
| `subtotal` | `DECIMAL(12,2)` | decimal/float | No | 0.00% | 297 | `150.0` .. `3300.0` | No | mean=1089.0085, med=1040.0 |
| `discount_amount` | `DECIMAL(10,2)` | decimal/float | Yes | 0.00% | 32 | `0.0` .. `330.0` | No | mean=52.3763, med=40.0 |
| `coupon_discount` | `DECIMAL(10,2)` | decimal/float | Yes | 0.00% | 71 | `0.0` .. `100.0` | No | mean=26.4674, med=0.0 |
| `delivery_fee` | `DECIMAL(10,2)` | decimal/float | Yes | 0.00% | 3 | `0.0` .. `60.0` | No | mean=31.9498, med=50.0 |
| `tax` | `DECIMAL(10,2)` | decimal/float | Yes | 0.00% | 379 | `6.0` .. `163.5` | No | mean=53.1271, med=51.0 |
| `total_amount` | `DECIMAL(12,2)` | decimal/float | No | 0.00% | 1,106 | `126.0` .. `3483.5` | No | mean=1147.618, med=1099.5 |
| `loyalty_earned` | `INTEGER` | integer | Yes | 0.00% | 34 | `1.0` .. `34.0` | No | mean=10.9741, med=10.0 |
| `loyalty_used` | `INTEGER` | integer | Yes | 0.00% | 1 | `0.0` | No | mean=0.0, med=0.0 |
| `notes` | `TEXT` | categorical (low-cardinality text) | Yes | 0.00% | 1 | `Please ensure fresh ingr` | No | vals: Please ensure fresh ingredients(1,000,000) |
| `cancellation_reason` | `TEXT` | categorical (low-cardinality text) | Yes | 100.00% | 1 | `Customer requested cance` | No | vals: Customer requested cancellation via app(10) |
| `placed_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 964,617 | `2026-01-11 08:00:00` .. `2026-06-21 07:59:51` | No | span=2026-01-11..2026-06-21 |
| `completed_at` | `TIMESTAMP` | timestamp | Yes | 0.01% | 964,899 | `2026-01-11 08:30:53` .. `2026-06-21 08:36:43` | No | span=2026-01-11..2026-06-21 |
| `created_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 964,617 | `2026-01-11 08:00:00` .. `2026-06-21 07:59:51` | No | span=2026-01-11..2026-06-21 |
| `updated_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 964,945 | `2026-01-11 08:30:53` .. `2026-06-21 08:36:43` | No | span=2026-01-11..2026-06-21 |

## 26. `otp_verifications` (30 rows | PK: `id` | 9 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 30 | `1.0` .. `30.0` | No | PK |
| `customer_id` | `INTEGER` | integer | Yes | 0.00% | 30 | `31.0` .. `4912.0` | No | FK -> `customers.id` |
| `phone` | `VARCHAR(50)` | categorical (low-cardinality text) | No | 0.00% | 30 | `<MASKED_PII>` | **Yes** |  |
| `otp_code` | `VARCHAR(20)` | categorical (low-cardinality text) | No | 0.00% | 30 | `<MASKED_PII>` | **Yes** |  |
| `purpose` | `otp_purpose` | categorical (enum) | No | 0.00% | 3 | `login` .. `reset` | No | vals: login(12), reset(9), register(9) |
| `expires_at` | `TIMESTAMP` | timestamp | No | 0.00% | 30 | `2026-01-06 14:18:29` .. `2026-04-11 07:14:32` | No | span=2026-01-06..2026-04-11 |
| `is_used` | `BOOLEAN` | boolean | Yes | 0.00% | 1 | `True` | No | vals: True(30) |
| `attempts` | `INTEGER` | integer | Yes | 0.00% | 1 | `1.0` | No | mean=1.0, med=1.0 |
| `created_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 30 | `2026-01-06 14:08:29` .. `2026-04-11 07:04:32` | No | span=2026-01-06..2026-04-11 |

## 27. `password_resets` (10 rows | PK: `id` | 6 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 10 | `1.0` .. `10.0` | No | PK |
| `email` | `VARCHAR(255)` | categorical (low-cardinality text) | No | 0.00% | 10 | `<MASKED_PII>` | **Yes** |  |
| `token_hash` | `VARCHAR(255)` | categorical (low-cardinality text) | No | 0.00% | 10 | `<MASKED_PII>` | **Yes** | UNIQUE |
| `expires_at` | `TIMESTAMP` | timestamp | No | 0.00% | 10 | `2026-01-26 16:50:41` .. `2026-04-20 07:35:42` | No | span=2026-01-26..2026-04-20 |
| `is_used` | `BOOLEAN` | boolean | Yes | 0.00% | 1 | `True` | No | vals: True(10) |
| `created_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 10 | `2026-01-26 15:50:41` .. `2026-04-20 06:35:42` | No | span=2026-01-26..2026-04-20 |

## 28. `payments` (1,000,000 rows | PK: `id` | 9 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 1,000,000 | `1.0` .. `1000000.0` | No | PK |
| `order_id` | `INTEGER` | integer | No | 0.00% | 1,000,000 | `1.0` .. `1000000.0` | No | FK -> `orders.id` |
| `method` | `payment_method` | categorical (enum) | No | 0.00% | 6 | `bkash` .. `rocket` | No | vals: gateway(167,094), nagad(166,954), bkash(166,588), card(166,519), cash(166,426) |
| `amount` | `DECIMAL(12,2)` | decimal/float | No | 0.00% | 1,106 | `126.0` .. `3483.5` | No | mean=1147.618, med=1099.5 |
| `transaction_id` | `VARCHAR(100)` | text | Yes | 16.64% | 833,574 | `TXN-88200001` .. `TXN-8820999999` | No |  |
| `status` | `payment_status` | categorical (enum) | Yes | 0.00% | 3 | `paid` .. `refunded` | No | vals: paid(999,950), pending(40), refunded(10) |
| `paid_at` | `TIMESTAMP` | timestamp | Yes | 0.01% | 964,569 | `2026-01-11 08:05:00` .. `2026-06-21 07:51:55` | No | span=2026-01-11..2026-06-21 |
| `gateway_response` | `TEXT` | categorical (low-cardinality text) | Yes | 0.01% | 1 | `Success` | No | vals: Success(999,950) |
| `created_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 964,617 | `2026-01-11 08:00:00` .. `2026-06-21 07:59:51` | No | span=2026-01-11..2026-06-21 |

## 29. `product_images` (30 rows | PK: `id` | 5 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 30 | `1.0` .. `30.0` | No | PK |
| `product_id` | `INTEGER` | integer | No | 0.00% | 20 | `1.0` .. `20.0` | No | FK -> `products.id` |
| `image_url` | `VARCHAR(255)` | categorical (low-cardinality text) | No | 0.00% | 30 | `https://juicecorner.bd/i` | No |  |
| `is_primary` | `BOOLEAN` | boolean | Yes | 0.00% | 2 | `False` .. `True` | No | vals: True(20), False(10) |
| `display_order` | `INTEGER` | integer | Yes | 0.00% | 2 | `1.0` .. `2.0` | No | mean=1.3333, med=1.0 |

## 30. `product_ingredients` (54 rows | PK: `id` | 5 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 54 | `1.0` .. `54.0` | No | PK |
| `product_id` | `INTEGER` | integer | No | 0.00% | 20 | `1.0` .. `20.0` | No | FK -> `products.id` |
| `ingredient_id` | `INTEGER` | integer | No | 0.00% | 20 | `1.0` .. `20.0` | No | FK -> `ingredients.id` |
| `quantity` | `DECIMAL(10,3)` | decimal/float | No | 0.00% | 15 | `0.02` .. `10.0` | No | mean=0.685, med=0.15; amount per single product unit |
| `unit` | `ingredient_unit` | categorical (enum) | Yes | 0.00% | 4 | `gram` .. `piece` | No | vals: kg(30), liter(15), piece(6), gram(3) |

## 31. `product_promotions` (13 rows | PK: `id` | 3 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 13 | `1.0` .. `13.0` | No | PK |
| `product_id` | `INTEGER` | integer | No | 0.00% | 12 | `1.0` .. `19.0` | No | FK -> `products.id` |
| `promotion_id` | `INTEGER` | integer | No | 0.00% | 4 | `1.0` .. `5.0` | No | FK -> `promotions.id` |

## 32. `products` (20 rows | PK: `id` | 10 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 20 | `1.0` .. `20.0` | No | PK |
| `category_id` | `INTEGER` | integer | No | 0.00% | 5 | `1.0` .. `5.0` | No | FK -> `categories.id` |
| `name` | `VARCHAR(255)` | categorical (low-cardinality text) | No | 0.00% | 20 | `Avocado Banana Energy` .. `Watermelon Cooler` | No |  |
| `description` | `TEXT` | categorical (low-cardinality text) | Yes | 0.00% | 20 | `Blue curacao syrup, lemo` .. `Triple-layer sandwich wi` | No |  |
| `price` | `DECIMAL(10,2)` | decimal/float | No | 0.00% | 12 | `150.0` .. `320.0` | No | mean=228.5, med=220.0 |
| `discounted_price` | `DECIMAL(10,2)` | decimal/float | Yes | 55.00% | 7 | `160.0` .. `290.0` | No | mean=222.2222, med=230.0 |
| `is_seasonal` | `BOOLEAN` | boolean | Yes | 0.00% | 2 | `False` .. `True` | No | vals: False(16), True(4) |
| `is_available` | `BOOLEAN` | boolean | Yes | 0.00% | 1 | `True` | No | vals: True(20) |
| `created_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 1 | `2025-12-01 10:00:00` | No | span=2025-12-01..2025-12-01 |
| `updated_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 1 | `2026-01-01 10:00:00` | No | span=2026-01-01..2026-01-01 |

## 33. `promotions` (5 rows | PK: `id` | 9 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 5 | `1.0` .. `5.0` | No | PK |
| `title` | `VARCHAR(255)` | categorical (low-cardinality text) | No | 0.00% | 5 | `Eid Celebration Discount` .. `Weekend Smoothie Deal` | No | vals: Summer Mango Special(1), Weekend Smoothie Deal(1), Eid Celebration Discount(1), Morning Boost Offer(1), Monsoon Shake Fest(1) |
| `description` | `TEXT` | categorical (low-cardinality text) | Yes | 0.00% | 5 | `10% off on healthy snack` .. `Flat 40 BDT off on all m` | No | vals: 20% off on all fresh mango drinks(1), Flat 30 BDT off on premium smoothies(1), 15% off across all items(1), 10% off on healthy snacks and juices before 11 AM(1), Flat 40 BDT off on all milkshakes(1) |
| `discount_type` | `discount_type` | categorical (enum) | No | 0.00% | 2 | `fixed` .. `percent` | No | vals: percent(3), fixed(2) |
| `discount_value` | `DECIMAL(10,2)` | decimal/float | No | 0.00% | 5 | `10.0` .. `40.0` | No | mean=23.0, med=20.0 |
| `start_date` | `DATE` | date | Yes | 0.00% | 5 | `2026-01-01 00:00:00` .. `2026-06-01 00:00:00` | No | span=2026-01-01..2026-06-01 |
| `end_date` | `DATE` | date | Yes | 0.00% | 5 | `2026-03-25 00:00:00` .. `2026-12-31 00:00:00` | No | span=2026-03-25..2026-12-31 |
| `is_active` | `BOOLEAN` | boolean | Yes | 0.00% | 2 | `False` .. `True` | No | vals: True(4), False(1) |
| `created_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 5 | `2025-12-15 10:00:00` .. `2026-05-25 10:00:00` | No | span=2025-12-15..2026-05-25 |

## 34. `purchase_order_items` (47 rows | PK: `id` | 6 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 47 | `1.0` .. `47.0` | No | PK |
| `purchase_order_id` | `INTEGER` | integer | No | 0.00% | 15 | `1.0` .. `15.0` | No | FK -> `purchase_orders.id` |
| `ingredient_id` | `INTEGER` | integer | No | 0.00% | 20 | `1.0` .. `20.0` | No | FK -> `ingredients.id` |
| `quantity` | `DECIMAL(10,3)` | decimal/float | No | 0.00% | 47 | `10.779` .. `49.845` | No | mean=30.5718, med=31.559 |
| `unit_price` | `DECIMAL(10,2)` | decimal/float | No | 0.00% | 18 | `1.5` .. `1500.0` | No | mean=295.4149, med=180.0 |
| `subtotal` | `DECIMAL(12,2)` | decimal/float | Yes | 0.00% | 47 | `31.07` .. `45321.0` | No | mean=8711.0643, med=4842.24 |

## 35. `purchase_orders` (15 rows | PK: `id` | 11 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 15 | `1.0` .. `15.0` | No | PK |
| `po_number` | `VARCHAR(100)` | categorical (low-cardinality text) | No | 0.00% | 15 | `PO-2026-0001` .. `PO-2026-0015` | No | UNIQUE |
| `supplier_id` | `INTEGER` | integer | No | 0.00% | 5 | `1.0` .. `5.0` | No | FK -> `suppliers.id` |
| `branch_id` | `INTEGER` | integer | No | 0.00% | 3 | `1.0` .. `3.0` | No | FK -> `branches.id` |
| `status` | `po_status` | categorical (enum) | Yes | 0.00% | 3 | `draft` .. `sent` | No | vals: received(9), sent(3), draft(3) |
| `total_amount` | `DECIMAL(12,2)` | decimal/float | Yes | 0.00% | 15 | `7459.38` .. `49215.0` | No | mean=27294.668, med=28339.87 |
| `order_date` | `DATE` | date | Yes | 0.00% | 14 | `2026-01-18 00:00:00` .. `2026-05-18 00:00:00` | No | span=2026-01-18..2026-05-18 |
| `expected_date` | `DATE` | date | Yes | 0.00% | 14 | `2026-01-20 00:00:00` .. `2026-05-20 00:00:00` | No | span=2026-01-20..2026-05-20 |
| `received_date` | `DATE` | date | Yes | 40.00% | 8 | `2026-01-20 00:00:00` .. `2026-04-19 00:00:00` | No | span=2026-01-20..2026-04-19 |
| `notes` | `TEXT` | categorical (low-cardinality text) | Yes | 0.00% | 1 | `Standard weekly supply o` | No | vals: Standard weekly supply order(15) |
| `created_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 14 | `2026-01-18 09:00:00` .. `2026-05-18 09:00:00` | No | span=2026-01-18..2026-05-18 |

## 36. `referrals` (1,486 rows | PK: `id` | 7 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 1,486 | `1.0` .. `1486.0` | No | PK |
| `referrer_id` | `INTEGER` | integer | No | 0.00% | 1,145 | `1.0` .. `4835.0` | No | FK -> `customers.id` |
| `referred_id` | `INTEGER` | integer | No | 0.00% | 1,486 | `13.0` .. `4997.0` | No | UNIQUE; FK -> `customers.id` |
| `status` | `referral_status` | categorical (enum) | Yes | 0.00% | 1 | `completed` | No | vals: completed(1,486) |
| `reward_points` | `INTEGER` | integer | Yes | 0.00% | 1 | `50.0` | No | mean=50.0, med=50.0 |
| `completed_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 1,486 | `2026-01-31 09:47:49` .. `2026-06-01 01:05:58` | No | span=2026-01-31..2026-06-01 |
| `created_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 1,486 | `2026-01-01 08:18:56` .. `2026-02-01 06:59:49` | No | span=2026-01-01..2026-02-01 |

## 37. `refunds` (10 rows | PK: `id` | 9 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 10 | `1.0` .. `10.0` | No | PK |
| `order_id` | `INTEGER` | integer | No | 0.00% | 10 | `999954.0` .. `999999.0` | No | FK -> `orders.id` |
| `payment_id` | `INTEGER` | integer | No | 0.00% | 10 | `999954.0` .. `999999.0` | No | FK -> `payments.id` |
| `amount` | `DECIMAL(12,2)` | decimal/float | No | 0.00% | 9 | `682.5` .. `1918.5` | No | mean=1265.3, med=1251.75 |
| `reason` | `TEXT` | categorical (low-cardinality text) | Yes | 0.00% | 1 | `Customer requested cance` | No | vals: Customer requested cancellation via app(10) |
| `status` | `refund_status` | categorical (enum) | Yes | 0.00% | 1 | `processed` | No | vals: processed(10) |
| `processed_by` | `INTEGER` | integer | Yes | 0.00% | 1 | `1.0` | No | FK -> `users.id`; mean=1.0, med=1.0 |
| `processed_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 10 | `2026-06-21 08:47:56` .. `2026-06-21 08:59:35` | No | span=2026-06-21..2026-06-21 |
| `created_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 10 | `2026-06-21 07:47:56` .. `2026-06-21 07:59:35` | No | span=2026-06-21..2026-06-21 |

## 38. `reviews` (748,743 rows | PK: `id` | 8 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 748,743 | `1.0` .. `748743.0` | No | PK |
| `customer_id` | `INTEGER` | integer | No | 0.00% | 5,000 | `1.0` .. `5000.0` | No | FK -> `customers.id` |
| `product_id` | `INTEGER` | integer | No | 0.00% | 20 | `1.0` .. `20.0` | No | FK -> `products.id` |
| `order_id` | `INTEGER` | integer | Yes | 0.00% | 556,034 | `4.0` .. `1000000.0` | No | FK -> `orders.id` |
| `rating` | `INTEGER` | integer | No | 0.00% | 3 | `3.0` .. `5.0` | No | CHECK(rating >= 1 AND rating <= 5); mean=4.3334, med=4.0; 1 to 5 |
| `comment` | `TEXT` | categorical (low-cardinality text) | Yes | 0.00% | 5 | `Best juice in town!` .. `Will order again for sur` | No | vals: Super refreshing and delicious!(150,108), Loved the natural taste.(150,029), Best juice in town!(149,867), Will order again for sure.(149,524), Good taste and perfect temperature.(149,215) |
| `is_approved` | `BOOLEAN` | boolean | Yes | 0.00% | 1 | `True` | No | vals: True(748,743) |
| `created_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 545,006 | `2026-01-11 10:00:45` .. `2026-06-21 09:59:51` | No | span=2026-01-11..2026-06-21 |

## 39. `settings` (10 rows | PK: `id` | 7 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 10 | `1.0` .. `10.0` | No | PK |
| `key` | `VARCHAR(100)` | categorical (low-cardinality text) | No | 0.00% | 10 | `app_version_minimum` .. `tax_percentage` | No | UNIQUE |
| `value` | `TEXT` | categorical (low-cardinality text) | Yes | 0.00% | 9 | `+8801700000000` .. `৳` | No | vals: true(2), ৳(1), 5.0(1), 50.00(1), +8801700000000(1) |
| `type` | `setting_type` | categorical (enum) | Yes | 0.00% | 3 | `boolean` .. `string` | No | vals: string(4), number(4), boolean(2) |
| `group` | `VARCHAR(100)` | categorical (low-cardinality text) | Yes | 0.00% | 5 | `delivery` .. `tax` | No | general / payment / notification / etc. |
| `description` | `VARCHAR(255)` | categorical (low-cardinality text) | Yes | 0.00% | 10 | `BDT discount per loyalty` .. `Standard delivery charge` | No | vals: Currency symbol used in app(1), Government VAT percentage(1), Standard delivery charge in BDT(1), Customer care contact number(1), Official store brand name(1) |
| `updated_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 1 | `2026-01-01 00:00:00` | No | span=2026-01-01..2026-01-01 |

## 40. `stock_movements` (46 rows | PK: `id` | 10 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 46 | `1.0` .. `46.0` | No | PK |
| `ingredient_id` | `INTEGER` | integer | No | 0.00% | 20 | `1.0` .. `20.0` | No | FK -> `ingredients.id` |
| `branch_id` | `INTEGER` | integer | No | 0.00% | 3 | `1.0` .. `3.0` | No | FK -> `branches.id` |
| `type` | `stock_movement_type` | categorical (enum) | No | 0.00% | 4 | `adjust` .. `waste` | No | vals: in(26), out(10), adjust(5), waste(5) |
| `quantity` | `DECIMAL(10,3)` | decimal/float | No | 0.00% | 46 | `0.861` .. `46.525` | No | mean=18.6882, med=16.521 |
| `reference_type` | `VARCHAR(100)` | categorical (low-cardinality text) | Yes | 0.00% | 2 | `manual` .. `purchase` | No | purchase / order / manual |
| `reference_id` | `INTEGER` | integer | Yes | 43.48% | 9 | `1.0` .. `15.0` | No | vals: 5(4), 7(4), 15(4), 4(3), 8(3) |
| `notes` | `TEXT` | categorical (low-cardinality text) | Yes | 0.00% | 4 | `Received via PO` .. `Routine waste logging` | No | vals: Received via PO(26), Routine out logging(10), Routine adjust logging(5), Routine waste logging(5) |
| `created_by` | `INTEGER` | integer | Yes | 0.00% | 1 | `1.0` | No | FK -> `users.id`; mean=1.0, med=1.0 |
| `created_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 28 | `2026-01-20 11:00:00` .. `2026-06-08 15:19:25` | No | span=2026-01-20..2026-06-08 |

## 41. `suppliers` (5 rows | PK: `id` | 8 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 5 | `1.0` .. `5.0` | No | PK |
| `name` | `VARCHAR(255)` | categorical (low-cardinality text) | No | 0.00% | 5 | `Agro Poultry & Meat Supp` .. `Metro Grocery Wholesaler` | No | vals: Dhaka Fresh Fruits Ltd(1), Bengal Dairy & Milk Products(1), Agro Poultry & Meat Supply(1), Green Leaf Farms BD(1), Metro Grocery Wholesalers(1) |
| `contact_person` | `VARCHAR(255)` | categorical (low-cardinality text) | Yes | 0.00% | 5 | `<MASKED_PII>` | **Yes** |  |
| `phone` | `VARCHAR(50)` | categorical (low-cardinality text) | Yes | 0.00% | 5 | `<MASKED_PII>` | **Yes** |  |
| `email` | `VARCHAR(255)` | categorical (low-cardinality text) | Yes | 0.00% | 5 | `<MASKED_PII>` | **Yes** |  |
| `address` | `TEXT` | categorical (low-cardinality text) | Yes | 0.00% | 5 | `<MASKED_PII>` | **Yes** |  |
| `is_active` | `BOOLEAN` | boolean | Yes | 0.00% | 1 | `True` | No | vals: True(5) |
| `created_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 1 | `2025-11-15 10:00:00` | No | span=2025-11-15..2025-11-15 |

## 42. `support_tickets` (3,000 rows | PK: `id` | 10 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 3,000 | `1.0` .. `3000.0` | No | PK |
| `ticket_number` | `VARCHAR(100)` | text | No | 0.00% | 3,000 | `TICK-2026-0001` .. `TICK-2026-3000` | No | UNIQUE |
| `customer_id` | `INTEGER` | integer | No | 0.00% | 2,217 | `1.0` .. `5000.0` | No | FK -> `customers.id` |
| `order_id` | `INTEGER` | integer | Yes | 100.00% | 0 | `—` | No | FK -> `orders.id` |
| `subject` | `VARCHAR(255)` | categorical (low-cardinality text) | No | 0.00% | 4 | `App crash on checkout` .. `Wrong drink temperature` | No | vals: App crash on checkout(775), Late delivery inquiry(744), Coupon redemption issue(744), Wrong drink temperature(737) |
| `status` | `ticket_status` | categorical (enum) | Yes | 0.00% | 4 | `closed` .. `resolved` | No | vals: open(782), pending(766), resolved(738), closed(714) |
| `priority` | `ticket_priority` | categorical (enum) | Yes | 0.00% | 3 | `high` .. `medium` | No | vals: medium(1,040), low(986), high(974) |
| `assigned_to` | `INTEGER` | integer | Yes | 26.07% | 5 | `6.0` .. `10.0` | No | FK -> `users.id`; mean=7.9666, med=8.0 |
| `created_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 3,000 | `2026-02-20 08:13:01` .. `2026-06-11 07:35:36` | No | span=2026-02-20..2026-06-11 |
| `updated_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 3,000 | `2026-02-20 08:13:01` .. `2026-06-11 07:35:36` | No | span=2026-02-20..2026-06-11 |

## 43. `ticket_messages` (5,218 rows | PK: `id` | 6 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 5,218 | `1.0` .. `5218.0` | No | PK |
| `ticket_id` | `INTEGER` | integer | No | 0.00% | 3,000 | `1.0` .. `3000.0` | No | FK -> `support_tickets.id` |
| `sender_type` | `ticket_sender_type` | categorical (enum) | No | 0.00% | 2 | `customer` .. `staff` | No | vals: customer(3,000), staff(2,218) |
| `sender_id` | `INTEGER` | integer | No | 0.00% | 2,220 | `1.0` .. `5000.0` | No | polymorphic: customers.id or users.id |
| `message` | `TEXT` | categorical (low-cardinality text) | No | 0.00% | 2 | `Hello, I need some help ` .. `Thank you for reaching o` | No | vals: Hello, I need some help regarding my recent experience.(3,000), Thank you for reaching out. We are looking into this for you.(2,218) |
| `created_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 3,000 | `2026-02-20 08:13:01` .. `2026-06-11 07:35:36` | No | span=2026-02-20..2026-06-11 |

## 44. `users` (20 rows | PK: `id` | 11 columns)

| Column | SQL Type | Logical Type | Nullable | Null % | Distinct | Min / Max (or Masked) | PII | Constraints & Observed Notes |
|---|---|---|---:|---:|---:|---|---:|---|
| `id` | `SERIAL` | integer | No | 0.00% | 20 | `1.0` .. `20.0` | No | PK |
| `branch_id` | `INTEGER` | integer | Yes | 10.00% | 3 | `1.0` .. `3.0` | No | FK -> `branches.id` |
| `name` | `VARCHAR(255)` | categorical (low-cardinality text) | No | 0.00% | 20 | `<MASKED_PII>` | **Yes** |  |
| `email` | `VARCHAR(255)` | categorical (low-cardinality text) | Yes | 0.00% | 20 | `<MASKED_PII>` | **Yes** | UNIQUE |
| `phone` | `VARCHAR(50)` | categorical (low-cardinality text) | Yes | 0.00% | 20 | `<MASKED_PII>` | **Yes** |  |
| `password_hash` | `VARCHAR(255)` | categorical (low-cardinality text) | No | 0.00% | 1 | `<MASKED_PII>` | **Yes** |  |
| `role` | `user_role` | categorical (enum) | No | 0.00% | 4 | `admin` .. `staff` | No | vals: staff(9), delivery(6), manager(3), admin(2) |
| `is_active` | `BOOLEAN` | boolean | Yes | 0.00% | 1 | `True` | No | vals: True(20) |
| `last_login_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 15 | `2026-07-05 10:00:00` .. `2026-07-06 10:25:00` | No | span=2026-07-05..2026-07-06 |
| `created_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 3 | `2025-11-01 10:00:00` .. `2025-12-01 10:00:00` | No | span=2025-11-01..2025-12-01 |
| `updated_at` | `TIMESTAMP` | timestamp | Yes | 0.00% | 1 | `2026-01-01 10:00:00` | No | span=2026-01-01..2026-01-01 |
