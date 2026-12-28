# FoodPulse — Primary Key, Unique Constraint & Foreign Key Validation (Phase 0.6)

**Audit Scripts:** `src/foodpulse/profiling/key_validator.py`, `src/foodpulse/profiling/relationship_validator.py`  
**Machine-Readable Outputs:** [relationship_validation.csv](../reports/phase_0/relationship_validation.csv) · [key_validation_summary.csv](../reports/phase_0/tables/key_validation_summary.csv)

---

## 1. Executive Summary (Verified Findings)

| Check Category | Tested | Passed | Failed | Key Evidence |
|---|---:|---:|---:|---|
| **Declared Primary Keys** | 44 | 44 | 0 | 0 NULL PKs and 0 duplicate PKs across all 44 tables (`14,486,962` rows). |
| **Declared UNIQUE Constraints & Unique Indexes** | 22 | 22 | 0 | 100% pass across all single and composite unique constraints. |
| **Exact Full-Row Duplicates** | 44 tables | 44 | 0 | 0 exact full-row duplicates across all 44 CSV files. |
| **Declared Foreign Keys (SQL DDL)** | 60 | 60 | 0 | **0 orphan records** across all 60 declared FK relationships (`100.00%` referential integrity). |
| **Documented Polymorphic Links (Inferred, Not Enforced)** | 6 | 6 | 0 | 100% match across `auth_tokens`, `ticket_messages`, `notifications`, and `stock_movements` (purchase refs). |

### Special Attention Relationship Checks (Section 10 Checklist)
- **Orders with missing/orphan customers:** `0` nulls, `0` orphans (`1,000,000 / 1,000,000` match `customers.id`).
- **Orders with missing/orphan branch references:** `0` nulls, `0` orphans (`1,000,000 / 1,000,000` match `branches.id`).
- **Order items with missing parent orders:** `0` nulls, `0` orphans (`2,498,660 / 2,498,660` match `orders.id`).
- **Payments without valid orders:** `0` nulls, `0` orphans (`1,000,000 / 1,000,000` match `orders.id`; observed `1:1` cardinality).
- **Refunds without valid payment or order references:** `0` nulls, `0` orphans (`10 / 10` match both `payments.id` and `orders.id`).
- **Delivery records without valid orders:** `0` nulls, `0` orphans (`550,245 / 550,245` match `orders.id`; `0` linked to `dine_in`; `19` delivery orders lack a delivery record because they are cancelled/in_prep/ready).
- **Reviews without valid customers, products, or orders:** `0` nulls, `0` orphans (`748,743 / 748,743` match `customers.id`, `products.id`, and `orders.id`; note 33 reviews link to non-completed/cancelled orders).
- **Inventory records without valid ingredients/branches:** `0` orphans across `product_ingredients` (`54`), `purchase_order_items` (`47`), and `stock_movements` (`46`); however, `stock_movements` has **0** order-linked consumption rows.
- **All-NULL Optional FKs (Notable Completeness Findings):** `loyalty_transactions.order_id` (`5,000/5,000` NULL) and `support_tickets.order_id` (`3,000/3,000` NULL) pass FK integrity vacuously because every value is NULL, preventing order-level attribution.

---

## 2. Declared Foreign Key Validation Matrix (All 60 Relationships)

| # | Parent Table | Parent Key | Child Table | Child Key | Non-Null Child Rows | Null Child Rows | Matches | Orphans | Integrity % | Parent w/o Children | Observed Cardinality | Result |
|---:|---|---|---|---|---:|---:|---:|---:|---:|---:|---|---|
| 1 | `users` | `id` | `activity_logs` | `user_id` | 15,010 | 0 | 15,010 | 0 | 100.00% | 10 | 1:N (max=3078) | **PASS** |
| 2 | `branches` | `id` | `banners` | `branch_id` | 1 | 4 | 1 | 0 | 100.00% | 2 | 1:1 (or 1:0..1) | **PASS** |
| 3 | `carts` | `id` | `cart_items` | `cart_id` | 45 | 0 | 45 | 0 | 100.00% | 0 | 1:N (max=3) | **PASS** |
| 4 | `products` | `id` | `cart_items` | `product_id` | 45 | 0 | 45 | 0 | 100.00% | 2 | 1:N (max=5) | **PASS** |
| 5 | `customers` | `id` | `carts` | `customer_id` | 25 | 0 | 25 | 0 | 100.00% | 4,975 | 1:1 (or 1:0..1) | **PASS** |
| 6 | `coupons` | `id` | `coupon_redemptions` | `coupon_id` | 386,527 | 0 | 386,527 | 0 | 100.00% | 0 | 1:N (max=64781) | **PASS** |
| 7 | `customers` | `id` | `coupon_redemptions` | `customer_id` | 386,527 | 0 | 386,527 | 0 | 100.00% | 0 | 1:N (max=109) | **PASS** |
| 8 | `orders` | `id` | `coupon_redemptions` | `order_id` | 386,527 | 0 | 386,527 | 0 | 100.00% | 613,473 | 1:1 (or 1:0..1) | **PASS** |
| 9 | `customers` | `id` | `customer_addresses` | `customer_id` | 6,627 | 0 | 6,627 | 0 | 100.00% | 0 | 1:N (max=2) | **PASS** |
| 10 | `delivery_zones` | `id` | `customer_addresses` | `zone_id` | 6,627 | 0 | 6,627 | 0 | 100.00% | 0 | 1:N (max=1423) | **PASS** |
| 11 | `customers` | `id` | `customers` | `referred_by` | 1,486 | 3,514 | 1,486 | 0 | 100.00% | 3,855 | 1:N (max=5) | **PASS** |
| 12 | `orders` | `id` | `deliveries` | `order_id` | 550,245 | 0 | 550,245 | 0 | 100.00% | 449,755 | 1:1 (or 1:0..1) | **PASS** |
| 13 | `delivery_personnel` | `id` | `deliveries` | `delivery_person_id` | 550,245 | 0 | 550,245 | 0 | 100.00% | 0 | 1:N (max=92326) | **PASS** |
| 14 | `users` | `id` | `delivery_personnel` | `user_id` | 6 | 0 | 6 | 0 | 100.00% | 14 | 1:1 (or 1:0..1) | **PASS** |
| 15 | `deliveries` | `id` | `delivery_tracking` | `delivery_id` | 1,650,735 | 0 | 1,650,735 | 0 | 100.00% | 0 | 1:N (max=3) | **PASS** |
| 16 | `branches` | `id` | `dining_tables` | `branch_id` | 30 | 0 | 30 | 0 | 100.00% | 0 | 1:N (max=10) | **PASS** |
| 17 | `customers` | `id` | `favorites` | `customer_id` | 10,000 | 0 | 10,000 | 0 | 100.00% | 592 | 1:N (max=8) | **PASS** |
| 18 | `products` | `id` | `favorites` | `product_id` | 10,000 | 0 | 10,000 | 0 | 100.00% | 0 | 1:N (max=529) | **PASS** |
| 19 | `branches` | `id` | `holidays` | `branch_id` | 9 | 0 | 9 | 0 | 100.00% | 0 | 1:N (max=3) | **PASS** |
| 20 | `customers` | `id` | `loyalty_transactions` | `customer_id` | 5,000 | 0 | 5,000 | 0 | 100.00% | 0 | 1:1 (or 1:0..1) | **PASS** |
| 21 | `orders` | `id` | `loyalty_transactions` | `order_id` | 0 | 5,000 | 0 | 0 | 100.00% | 1,000,000 | empty_or_all_null | **PASS** |
| 22 | `orders` | `id` | `notifications` | `order_id` | 50,000 | 30 | 50,000 | 0 | 100.00% | 950,000 | 1:1 (or 1:0..1) | **PASS** |
| 23 | `branches` | `id` | `operating_hours` | `branch_id` | 21 | 0 | 21 | 0 | 100.00% | 0 | 1:N (max=7) | **PASS** |
| 24 | `orders` | `id` | `order_items` | `order_id` | 2,498,660 | 0 | 2,498,660 | 0 | 100.00% | 0 | 1:N (max=4) | **PASS** |
| 25 | `products` | `id` | `order_items` | `product_id` | 2,498,660 | 0 | 2,498,660 | 0 | 100.00% | 0 | 1:N (max=125359) | **PASS** |
| 26 | `orders` | `id` | `order_status_history` | `order_id` | 6,550,136 | 0 | 6,550,136 | 0 | 100.00% | 0 | 1:N (max=7) | **PASS** |
| 27 | `users` | `id` | `order_status_history` | `changed_by` | 6,550,136 | 0 | 6,550,136 | 0 | 100.00% | 11 | 1:N (max=729272) | **PASS** |
| 28 | `customers` | `id` | `orders` | `customer_id` | 1,000,000 | 0 | 1,000,000 | 0 | 100.00% | 0 | 1:N (max=257) | **PASS** |
| 29 | `branches` | `id` | `orders` | `branch_id` | 1,000,000 | 0 | 1,000,000 | 0 | 100.00% | 0 | 1:N (max=333872) | **PASS** |
| 30 | `dining_tables` | `id` | `orders` | `table_id` | 449,736 | 550,264 | 449,736 | 0 | 100.00% | 0 | 1:N (max=15202) | **PASS** |
| 31 | `customer_addresses` | `id` | `orders` | `address_id` | 550,264 | 449,736 | 550,264 | 0 | 100.00% | 0 | 1:N (max=145) | **PASS** |
| 32 | `coupons` | `id` | `orders` | `coupon_id` | 386,527 | 613,473 | 386,527 | 0 | 100.00% | 0 | 1:N (max=64781) | **PASS** |
| 33 | `customers` | `id` | `otp_verifications` | `customer_id` | 30 | 0 | 30 | 0 | 100.00% | 4,970 | 1:1 (or 1:0..1) | **PASS** |
| 34 | `orders` | `id` | `payments` | `order_id` | 1,000,000 | 0 | 1,000,000 | 0 | 100.00% | 0 | 1:1 (or 1:0..1) | **PASS** |
| 35 | `products` | `id` | `product_images` | `product_id` | 30 | 0 | 30 | 0 | 100.00% | 0 | 1:N (max=2) | **PASS** |
| 36 | `products` | `id` | `product_ingredients` | `product_id` | 54 | 0 | 54 | 0 | 100.00% | 0 | 1:N (max=4) | **PASS** |
| 37 | `ingredients` | `id` | `product_ingredients` | `ingredient_id` | 54 | 0 | 54 | 0 | 100.00% | 0 | 1:N (max=8) | **PASS** |
| 38 | `products` | `id` | `product_promotions` | `product_id` | 13 | 0 | 13 | 0 | 100.00% | 8 | 1:N (max=2) | **PASS** |
| 39 | `promotions` | `id` | `product_promotions` | `promotion_id` | 13 | 0 | 13 | 0 | 100.00% | 1 | 1:N (max=4) | **PASS** |
| 40 | `categories` | `id` | `products` | `category_id` | 20 | 0 | 20 | 0 | 100.00% | 0 | 1:N (max=4) | **PASS** |
| 41 | `purchase_orders` | `id` | `purchase_order_items` | `purchase_order_id` | 47 | 0 | 47 | 0 | 100.00% | 0 | 1:N (max=4) | **PASS** |
| 42 | `ingredients` | `id` | `purchase_order_items` | `ingredient_id` | 47 | 0 | 47 | 0 | 100.00% | 0 | 1:N (max=6) | **PASS** |
| 43 | `suppliers` | `id` | `purchase_orders` | `supplier_id` | 15 | 0 | 15 | 0 | 100.00% | 0 | 1:N (max=5) | **PASS** |
| 44 | `branches` | `id` | `purchase_orders` | `branch_id` | 15 | 0 | 15 | 0 | 100.00% | 0 | 1:N (max=6) | **PASS** |
| 45 | `customers` | `id` | `referrals` | `referrer_id` | 1,486 | 0 | 1,486 | 0 | 100.00% | 3,855 | 1:N (max=5) | **PASS** |
| 46 | `customers` | `id` | `referrals` | `referred_id` | 1,486 | 0 | 1,486 | 0 | 100.00% | 3,514 | 1:1 (or 1:0..1) | **PASS** |
| 47 | `orders` | `id` | `refunds` | `order_id` | 10 | 0 | 10 | 0 | 100.00% | 999,990 | 1:1 (or 1:0..1) | **PASS** |
| 48 | `payments` | `id` | `refunds` | `payment_id` | 10 | 0 | 10 | 0 | 100.00% | 999,990 | 1:1 (or 1:0..1) | **PASS** |
| 49 | `users` | `id` | `refunds` | `processed_by` | 10 | 0 | 10 | 0 | 100.00% | 19 | 1:N (max=10) | **PASS** |
| 50 | `customers` | `id` | `reviews` | `customer_id` | 748,743 | 0 | 748,743 | 0 | 100.00% | 0 | 1:N (max=209) | **PASS** |
| 51 | `products` | `id` | `reviews` | `product_id` | 748,743 | 0 | 748,743 | 0 | 100.00% | 0 | 1:N (max=37729) | **PASS** |
| 52 | `orders` | `id` | `reviews` | `order_id` | 748,743 | 0 | 748,743 | 0 | 100.00% | 443,966 | 1:N (max=4) | **PASS** |
| 53 | `ingredients` | `id` | `stock_movements` | `ingredient_id` | 46 | 0 | 46 | 0 | 100.00% | 0 | 1:N (max=5) | **PASS** |
| 54 | `branches` | `id` | `stock_movements` | `branch_id` | 46 | 0 | 46 | 0 | 100.00% | 0 | 1:N (max=27) | **PASS** |
| 55 | `users` | `id` | `stock_movements` | `created_by` | 46 | 0 | 46 | 0 | 100.00% | 19 | 1:N (max=46) | **PASS** |
| 56 | `customers` | `id` | `support_tickets` | `customer_id` | 3,000 | 0 | 3,000 | 0 | 100.00% | 2,783 | 1:N (max=5) | **PASS** |
| 57 | `users` | `id` | `support_tickets` | `assigned_to` | 2,218 | 782 | 2,218 | 0 | 100.00% | 15 | 1:N (max=486) | **PASS** |
| 58 | `orders` | `id` | `support_tickets` | `order_id` | 0 | 3,000 | 0 | 0 | 100.00% | 1,000,000 | empty_or_all_null | **PASS** |
| 59 | `support_tickets` | `id` | `ticket_messages` | `ticket_id` | 5,218 | 0 | 5,218 | 0 | 100.00% | 0 | 1:N (max=2) | **PASS** |
| 60 | `branches` | `id` | `users` | `branch_id` | 18 | 2 | 18 | 0 | 100.00% | 0 | 1:N (max=6) | **PASS** |

---

## 3. Documented Polymorphic Reference Checks (Inferred — Not Enforced as Hard FKs)

| Polymorphic Rule | Parent Table | Child Table | Child Key | Child Rows | Matches | Orphans | Integrity % | Result |
|---|---|---|---|---:|---:|---:|---:|---|
| polymorphic_inferred (tokenable_type=customer) | `customers.id` | `auth_tokens` | `tokenable_id` | 30 | 30 | 0 | 100.00% | **PASS** |
| polymorphic_inferred (tokenable_type=user) | `users.id` | `auth_tokens` | `tokenable_id` | 20 | 20 | 0 | 100.00% | **PASS** |
| polymorphic_inferred (sender_type=customer) | `customers.id` | `ticket_messages` | `sender_id` | 3,000 | 3,000 | 0 | 100.00% | **PASS** |
| polymorphic_inferred (sender_type=staff) | `users.id` | `ticket_messages` | `sender_id` | 2,218 | 2,218 | 0 | 100.00% | **PASS** |
| polymorphic_inferred (recipient_type=customer) | `customers.id` | `notifications` | `recipient_id` | 50,030 | 50,030 | 0 | 100.00% | **PASS** |
| polymorphic_inferred (reference_type=purchase) | `purchase_orders.id` | `stock_movements` | `reference_id` | 26 | 26 | 0 | 100.00% | **PASS** |

---

## 4. Primary Key & Full-Row Duplicate Validation Summary (All 44 Tables)

| Table | Declared PK | Total Rows | PK Nulls | PK Duplicates | Uniqueness % | Unique Constraints Checked (Failed) | Full-Row Duplicates | Result |
|---|---|---:|---:|---:|---:|---:|---:|---|
| `activity_logs` | `id` | 15,010 | 0 | 0 | 100.00% | 0 (0) | 0 | **PASS** |
| `auth_tokens` | `id` | 50 | 0 | 0 | 100.00% | 1 (0) | 0 | **PASS** |
| `banners` | `id` | 5 | 0 | 0 | 100.00% | 0 (0) | 0 | **PASS** |
| `branches` | `id` | 3 | 0 | 0 | 100.00% | 0 (0) | 0 | **PASS** |
| `cart_items` | `id` | 45 | 0 | 0 | 100.00% | 1 (0) | 0 | **PASS** |
| `carts` | `id` | 25 | 0 | 0 | 100.00% | 1 (0) | 0 | **PASS** |
| `categories` | `id` | 5 | 0 | 0 | 100.00% | 0 (0) | 0 | **PASS** |
| `coupon_redemptions` | `id` | 386,527 | 0 | 0 | 100.00% | 0 (0) | 0 | **PASS** |
| `coupons` | `id` | 6 | 0 | 0 | 100.00% | 1 (0) | 0 | **PASS** |
| `customer_addresses` | `id` | 6,627 | 0 | 0 | 100.00% | 0 (0) | 0 | **PASS** |
| `customers` | `id` | 5,000 | 0 | 0 | 100.00% | 3 (0) | 0 | **PASS** |
| `deliveries` | `id` | 550,245 | 0 | 0 | 100.00% | 1 (0) | 0 | **PASS** |
| `delivery_personnel` | `id` | 6 | 0 | 0 | 100.00% | 1 (0) | 0 | **PASS** |
| `delivery_tracking` | `id` | 1,650,735 | 0 | 0 | 100.00% | 0 (0) | 0 | **PASS** |
| `delivery_zones` | `id` | 5 | 0 | 0 | 100.00% | 0 (0) | 0 | **PASS** |
| `dining_tables` | `id` | 30 | 0 | 0 | 100.00% | 2 (0) | 0 | **PASS** |
| `favorites` | `id` | 10,000 | 0 | 0 | 100.00% | 1 (0) | 0 | **PASS** |
| `holidays` | `id` | 9 | 0 | 0 | 100.00% | 0 (0) | 0 | **PASS** |
| `ingredients` | `id` | 20 | 0 | 0 | 100.00% | 0 (0) | 0 | **PASS** |
| `loyalty_transactions` | `id` | 5,000 | 0 | 0 | 100.00% | 0 (0) | 0 | **PASS** |
| `notifications` | `id` | 50,030 | 0 | 0 | 100.00% | 0 (0) | 0 | **PASS** |
| `operating_hours` | `id` | 21 | 0 | 0 | 100.00% | 1 (0) | 0 | **PASS** |
| `order_items` | `id` | 2,498,660 | 0 | 0 | 100.00% | 0 (0) | 0 | **PASS** |
| `order_status_history` | `id` | 6,550,136 | 0 | 0 | 100.00% | 0 (0) | 0 | **PASS** |
| `orders` | `id` | 1,000,000 | 0 | 0 | 100.00% | 1 (0) | 0 | **PASS** |
| `otp_verifications` | `id` | 30 | 0 | 0 | 100.00% | 0 (0) | 0 | **PASS** |
| `password_resets` | `id` | 10 | 0 | 0 | 100.00% | 1 (0) | 0 | **PASS** |
| `payments` | `id` | 1,000,000 | 0 | 0 | 100.00% | 0 (0) | 0 | **PASS** |
| `product_images` | `id` | 30 | 0 | 0 | 100.00% | 0 (0) | 0 | **PASS** |
| `product_ingredients` | `id` | 54 | 0 | 0 | 100.00% | 1 (0) | 0 | **PASS** |
| `product_promotions` | `id` | 13 | 0 | 0 | 100.00% | 1 (0) | 0 | **PASS** |
| `products` | `id` | 20 | 0 | 0 | 100.00% | 0 (0) | 0 | **PASS** |
| `promotions` | `id` | 5 | 0 | 0 | 100.00% | 0 (0) | 0 | **PASS** |
| `purchase_order_items` | `id` | 47 | 0 | 0 | 100.00% | 0 (0) | 0 | **PASS** |
| `purchase_orders` | `id` | 15 | 0 | 0 | 100.00% | 1 (0) | 0 | **PASS** |
| `referrals` | `id` | 1,486 | 0 | 0 | 100.00% | 1 (0) | 0 | **PASS** |
| `refunds` | `id` | 10 | 0 | 0 | 100.00% | 0 (0) | 0 | **PASS** |
| `reviews` | `id` | 748,743 | 0 | 0 | 100.00% | 0 (0) | 0 | **PASS** |
| `settings` | `id` | 10 | 0 | 0 | 100.00% | 1 (0) | 0 | **PASS** |
| `stock_movements` | `id` | 46 | 0 | 0 | 100.00% | 0 (0) | 0 | **PASS** |
| `suppliers` | `id` | 5 | 0 | 0 | 100.00% | 0 (0) | 0 | **PASS** |
| `support_tickets` | `id` | 3,000 | 0 | 0 | 100.00% | 1 (0) | 0 | **PASS** |
| `ticket_messages` | `id` | 5,218 | 0 | 0 | 100.00% | 0 (0) | 0 | **PASS** |
| `users` | `id` | 20 | 0 | 0 | 100.00% | 1 (0) | 0 | **PASS** |