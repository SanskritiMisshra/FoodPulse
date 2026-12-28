# FoodPulse — Source Database Schema Analysis (Phase 0.3)

**Audit Script:** `src/foodpulse/profiling/schema_parser.py`  
**Machine-Readable Outputs:** [schema_inventory.json](../reports/phase_0/schema_inventory.json) · [schema_inventory.csv](../reports/phase_0/schema_inventory.csv)  
**Visual ERDs:** [source_erd.png](../reports/phase_0/source_erd.png) · [core_commerce_erd.png](../reports/phase_0/figures/core_commerce_erd.png)

---

## 1. Schema Overview (Verified Findings)

Both `create_juice_corner_schema_postgreSQL.sql` (708 lines) and `juice_corner_schema.dbml` (841 lines) describe an OLTP restaurant ordering, POS, inventory, and delivery database for a single multi-branch brand (**Juice Corner**), scoped under PostgreSQL schema `juice_corner`.

| Structural Metric | SQL DDL (`create_juice_corner_schema_postgreSQL.sql`) | DBML (`juice_corner_schema.dbml`) |
|---|---:|---:|
| **Tables** | 44 | 44 |
| **Total Columns** | 371 | 371 |
| **Custom ENUM Types** | 23 | 23 |
| **Primary Keys** | 44 (all single-column `id SERIAL PRIMARY KEY`) | 44 (`id integer [pk, increment]`) |
| **Declared Foreign Keys** | 60 (57 inline + 3 delayed `ALTER TABLE`) | 60 (all inline `ref: >`) |
| **Explicit Indexes** | 27 (`CREATE [UNIQUE] INDEX`) | 28 (`indexes {}` blocks) |
| **CHECK Constraints** | 1 (`reviews.rating >= 1 AND rating <= 5`) | 0 (documented only as `note: '1 to 5'`) |
| **Generated / Computed Columns** | 0 | 0 |
| **Polymorphic (Unenforced) References** | 5 documented patterns (`auth_tokens`, `ticket_messages`, `notifications`, `stock_movements`, `activity_logs`) | Same 5 documented in notes |

---

## 2. Custom PostgreSQL ENUM Definitions (23 Types)

| # | Enum Type | Allowed Values |
|---:|---|---|
| 1 | `ingredient_unit` | `kg`, `gram`, `liter`, `ml`, `piece` |
| 2 | `stock_movement_type` | `in`, `out`, `adjust`, `waste` |
| 3 | `po_status` | `draft`, `sent`, `received`, `cancelled` |
| 4 | `day_of_week` | `mon`, `tue`, `wed`, `thu`, `fri`, `sat`, `sun` |
| 5 | `table_status` | `available`, `occupied`, `reserved` |
| 6 | `user_role` | `admin`, `manager`, `staff`, `delivery` |
| 7 | `delivery_availability` | `available`, `busy`, `offline` |
| 8 | `order_type` | `dine_in`, `delivery` |
| 9 | `order_status` | `pending`, `confirmed`, `in_prep`, `ready`, `served`, `out_for_delivery`, `delivered`, `completed`, `cancelled` |
| 10 | `delivery_status` | `assigned`, `picked_up`, `on_way`, `delivered`, `failed` |
| 11 | `payment_method` | `cash`, `card`, `bkash`, `nagad`, `rocket`, `gateway` |
| 12 | `payment_status` | `pending`, `paid`, `failed`, `refunded` |
| 13 | `refund_status` | `requested`, `approved`, `processed`, `rejected` |
| 14 | `discount_type` | `percent`, `fixed` |
| 15 | `otp_purpose` | `register`, `login`, `reset` |
| 16 | `loyalty_txn_type` | `earn`, `redeem`, `expire`, `adjust` |
| 17 | `referral_status` | `pending`, `completed` |
| 18 | `ticket_status` | `open`, `pending`, `resolved`, `closed` |
| 19 | `ticket_priority` | `low`, `medium`, `high` |
| 20 | `ticket_sender_type` | `customer`, `staff` |
| 21 | `notification_recipient_type` | `customer`, `staff`, `delivery` |
| 22 | `tokenable_type` | `customer`, `user` |
| 23 | `setting_type` | `string`, `number`, `boolean`, `json` |

---

## 3. Architectural Classification of All 44 Tables

### Entity Roles & Cardinality Patterns
- **Reference / Master Tables (15):** `branches`, `operating_hours`, `holidays`, `categories`, `products`, `product_images`, `ingredients`, `suppliers`, `users`, `dining_tables`, `delivery_personnel`, `customers`, `delivery_zones`, `promotions`, `coupons`, `banners`, `settings`. *(Note: `delivery_personnel` has a `1:1` UNIQUE FK `user_id -> users.id`; `carts` has a `1:1` UNIQUE FK `customer_id -> customers.id`; `deliveries` has a `1:1` UNIQUE FK `order_id -> orders.id`; `referrals` has a `1:1` UNIQUE FK `referred_id -> customers.id`.)*
- **Many-to-Many Junction Tables (4):**
  - `product_ingredients` (`products` ↔ `ingredients`, `UNIQUE (product_id, ingredient_id)`)
  - `favorites` (`customers` ↔ `products`, `UNIQUE (customer_id, product_id)`)
  - `cart_items` (`carts` ↔ `products`, `UNIQUE (cart_id, product_id)`)
  - `product_promotions` (`products` ↔ `promotions`, `UNIQUE (product_id, promotion_id)`)
- **Core Transactional Fact-Like Tables (11):** `orders`, `order_items`, `payments`, `refunds`, `deliveries`, `coupon_redemptions`, `reviews`, `purchase_orders`, `purchase_order_items`, `support_tickets`, `referrals`.
- **Historical / Event / Audit Stream Tables (7):** `order_status_history`, `delivery_tracking`, `stock_movements`, `loyalty_transactions`, `ticket_messages`, `notifications`, `activity_logs`.
- **Auth / Session / Ephemeral Operational Tables (6):** `carts`, `cart_items`, `otp_verifications`, `password_resets`, `auth_tokens`, `customer_addresses`.

### Referential Action Summary (SQL DDL)
Of the 60 declared foreign keys:
- **36** specify `ON DELETE CASCADE` (including `order_items -> orders`, `payments -> orders`, `deliveries -> orders`, `reviews -> customers/products`).
- **17** specify `ON DELETE SET NULL` (including `orders.customer_id`, `orders.table_id`, `orders.address_id`, `orders.coupon_id`, and all 3 delayed cyclic FKs: `fk_reviews_order`, `fk_loyalty_order`, `fk_support_tickets_order`).
- **7** omit `ON DELETE` (default PostgreSQL `NO ACTION`): `purchase_orders -> suppliers/branches`, `purchase_order_items -> ingredients`, `stock_movements -> ingredients/branches`, `orders -> branches`, `order_items -> products`.

### Notable Schema Design Observations
1. **Delayed Cyclic Constraints (Verified):** `reviews.order_id`, `loyalty_transactions.order_id`, and `support_tickets.order_id` are added via `ALTER TABLE` at lines 666–676 because those tables are declared before `orders` in the DDL script.
2. **Self-Referential Hierarchy (Verified):** `customers.referred_by -> customers(id)` models customer referral trees.
3. **Reserved SQL Keyword Column (Potential Issue):** `settings."group"` uses a PostgreSQL reserved word (`group`), requiring double-quoting in SQL queries and careful handling in ETL/ORM tooling.
4. **Denormalized Snapshots on `orders` (Verified):** `orders` freezes `recipient_name`, `recipient_phone`, `address_snapshot`, `delivery_latitude`, `delivery_longitude`, and `order_items` freezes `unit_price` at order time. This is strong OLTP design for historical revenue integrity, though the address/recipient snapshot columns introduce PII into `orders`.
5. **No Multi-Restaurant Entity (Verified):** There is no `restaurants` table—only `branches` (representing Juice Corner branch locations).
6. **Redundant Indexes in SQL DDL (Informational):** Six unique indexes (`idx_operating_hours_branch_day`, `idx_product_ingredients_prod_ing`, `idx_dining_tables_branch_num`, `idx_favorites_cust_prod`, `idx_referrals_referred`, `idx_cart_items_cart_prod`, `idx_product_promotions_prod_promo`) duplicate `UNIQUE` constraints already declared inline inside `CREATE TABLE`, creating duplicate B-tree indexes if executed verbatim in PostgreSQL.

---

## 4. Complete Table Structure Summary (44 Tables)

| Table | Cols | Primary Key | Declared UNIQUE Constraints | Declared FKs | Explicit SQL Indexes |
|---|---:|---|---|---:|---:|
| `branches` | 9 | `id` | — | 0 | 0 |
| `operating_hours` | 6 | `id` | `(branch_id, day)` | 1 | 1 |
| `holidays` | 5 | `id` | — | 1 | 0 |
| `categories` | 7 | `id` | — | 0 | 0 |
| `products` | 10 | `id` | — | 1 | 0 |
| `product_images` | 5 | `id` | — | 1 | 0 |
| `ingredients` | 8 | `id` | — | 0 | 0 |
| `product_ingredients` | 5 | `id` | `(product_id, ingredient_id)` | 2 | 1 |
| `suppliers` | 8 | `id` | — | 0 | 0 |
| `purchase_orders` | 11 | `id` | `po_number` | 2 | 0 |
| `purchase_order_items` | 6 | `id` | — | 2 | 0 |
| `users` | 11 | `id` | `email` | 1 | 0 |
| `stock_movements` | 10 | `id` | — | 3 | 2 |
| `dining_tables` | 7 | `id` | `qr_code`; `(branch_id, table_number)` | 1 | 1 |
| `delivery_personnel` | 8 | `id` | `user_id` | 1 | 0 |
| `customers` | 12 | `id` | `phone`; `email`; `referral_code` | 1 | 0 |
| `delivery_zones` | 6 | `id` | — | 0 | 0 |
| `customer_addresses` | 16 | `id` | — | 2 | 0 |
| `otp_verifications` | 9 | `id` | — | 1 | 1 |
| `password_resets` | 6 | `id` | `token_hash` | 0 | 0 |
| `auth_tokens` | 9 | `id` | `token_hash` | 0 | 0 |
| `favorites` | 4 | `id` | `(customer_id, product_id)` | 2 | 1 |
| `reviews` | 8 | `id` | — | 3 | 1 |
| `loyalty_transactions` | 8 | `id` | — | 2 | 1 |
| `referrals` | 7 | `id` | `referred_id` | 2 | 1 |
| `support_tickets` | 10 | `id` | `ticket_number` | 3 | 0 |
| `ticket_messages` | 6 | `id` | — | 1 | 0 |
| `carts` | 4 | `id` | `customer_id` | 1 | 0 |
| `cart_items` | 6 | `id` | `(cart_id, product_id)` | 2 | 1 |
| `promotions` | 9 | `id` | — | 0 | 0 |
| `product_promotions` | 3 | `id` | `(product_id, promotion_id)` | 2 | 1 |
| `coupons` | 15 | `id` | `code` | 0 | 0 |
| `orders` | 28 | `id` | `order_number` | 5 | 4 |
| `order_items` | 8 | `id` | — | 2 | 2 |
| `order_status_history` | 6 | `id` | — | 2 | 1 |
| `coupon_redemptions` | 6 | `id` | — | 3 | 1 |
| `payments` | 9 | `id` | — | 1 | 2 |
| `refunds` | 9 | `id` | — | 3 | 0 |
| `deliveries` | 10 | `id` | `order_id` | 2 | 1 |
| `delivery_tracking` | 5 | `id` | — | 1 | 1 |
| `notifications` | 10 | `id` | — | 1 | 1 |
| `banners` | 9 | `id` | — | 1 | 0 |
| `activity_logs` | 10 | `id` | — | 1 | 2 |
| `settings` | 7 | `id` | `key` | 0 | 0 |

Full column-level metadata is exported in [schema_inventory.csv](../reports/phase_0/schema_inventory.csv).
