# FoodPulse — Source Inventory & File Validation Report (Phase 0.2)

**Audit Script:** `src/foodpulse/profiling/file_inspector.py`  
**Machine-Readable Output:** [source_inventory.csv](../reports/phase_0/source_inventory.csv)  
**Source Directory:** `data/raw/extracted/dataset/` (immutable; zero files modified)

---

## 1. Executive Summary

| Check | Verified Finding | Evidence Classification |
|---|---|---|
| **Total Files Discovered** | **46** (44 `.csv`, 1 `.sql`, 1 `.dbml`) | Verified finding |
| **Matches Download Report (`DATA_DOWNLOAD_REPORT.md`)** | **Yes** (`46 == 46`) | Verified finding |
| **Duplicate Filenames** | **None (`0`)** | Verified finding |
| **Total CSV Data Records** | **14,486,962** | Verified finding |
| **Total Extracted Size** | **1,279,572,272 bytes** (`1,220.30 MiB` / `1.280 GB` decimal) | Verified finding |
| **Files Passing All Structural Checks** | **46 / 46 (100%)** | Verified finding |
| **Malformed / Inconsistent-Column Rows** | **0** across all 44 CSVs | Verified finding |
| **Empty CSV Files (0 bytes or 0 data rows)** | **0** | Verified finding |
| **Encoding Issues** | **0** — 43 CSVs are UTF-8 (ASCII subset); `settings.csv` uses multi-byte UTF-8 (`utf-8`, valid strict UTF-8) | Verified finding |
| **Delimiter Consistency** | **100% comma (`,`)** across all 44 CSVs | Verified finding |
| **CSV Header vs. SQL DDL Column Match** | **44 / 44 exact match** (column names and exact ordinal positions match `create_juice_corner_schema_postgreSQL.sql`) | Verified finding |

---

## 2. Scale Distribution Insights

The dataset is heavily skewed toward 8 high-volume transactional/event tables representing **99.27%** of all records (`14,385,046` of `14,486,962` rows), while 26 operational/configuration/inventory tables each contain fewer than 100 rows:

- **Top 8 High-Volume Tables (>100k rows):**
  1. `order_status_history.csv`: **6,550,136** rows (`503.46 MiB`)
  2. `order_items.csv`: **2,498,660** rows (`111.87 MiB`)
  3. `delivery_tracking.csv`: **1,650,735** rows (`86.78 MiB`)
  4. `orders.csv`: **1,000,000** rows (`255.72 MiB`)
  5. `payments.csv`: **1,000,000** rows (`89.72 MiB`)
  6. `reviews.csv`: **748,743** rows (`55.03 MiB`)
  7. `deliveries.csv`: **550,245** rows (`86.31 MiB`)
  8. `coupon_redemptions.csv`: **386,527** rows (`17.58 MiB`)
- **Engineering Implication (Recommendation):** `order_status_history` (6.55M), `order_items` (2.50M), and `delivery_tracking` (1.65M) exceed Excel's 1,048,576-row worksheet limit, and `orders`/`payments` sit right at 1,000,000 rows. Phase 1 Excel validation must use Power Query / Data Model or PostgreSQL-backed aggregates rather than raw CSV worksheets.

---

## 3. Complete File Inventory (All 46 Extracted Files)

| # | Filename | Table Name | Format | Size (Bytes) | Size (MiB) | Rows / Lines | Cols | Encoding | Delim | Readability | Empty | Status |
|---:|---|---|---|---:|---:|---:|---:|---|---|---|---|---|
| 1 | `activity_logs.csv` | `activity_logs` | `.csv` | 2,202,019 | 2.1000 | 15,010 | 10 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 2 | `auth_tokens.csv` | `auth_tokens` | `.csv` | 6,215 | 0.0059 | 50 | 9 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 3 | `banners.csv` | `banners` | `.csv` | 708 | 0.0007 | 5 | 9 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 4 | `branches.csv` | `branches` | `.csv` | 491 | 0.0005 | 3 | 9 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 5 | `cart_items.csv` | `cart_items` | `.csv` | 1,811 | 0.0017 | 45 | 6 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 6 | `carts.csv` | `carts` | `.csv` | 1,195 | 0.0011 | 25 | 4 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 7 | `categories.csv` | `categories` | `.csv` | 658 | 0.0006 | 5 | 7 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 8 | `coupon_redemptions.csv` | `coupon_redemptions` | `.csv` | 18,432,800 | 17.5789 | 386,527 | 6 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 9 | `coupons.csv` | `coupons` | `.csv` | 1,021 | 0.0010 | 6 | 15 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 10 | `create_juice_corner_schema_postgreSQL.sql` | — | `.sql` | 25,568 | 0.0244 | 708 (lines) | — | utf-8 (ascii-subset) | — | readable | False | PASS |
| 11 | `customer_addresses.csv` | `customer_addresses` | `.csv` | 1,205,448 | 1.1496 | 6,627 | 16 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 12 | `customers.csv` | `customers` | `.csv` | 951,840 | 0.9077 | 5,000 | 12 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 13 | `deliveries.csv` | `deliveries` | `.csv` | 90,506,244 | 86.3135 | 550,245 | 10 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 14 | `delivery_personnel.csv` | `delivery_personnel` | `.csv` | 531 | 0.0005 | 6 | 8 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 15 | `delivery_tracking.csv` | `delivery_tracking` | `.csv` | 90,996,788 | 86.7813 | 1,650,735 | 5 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 16 | `delivery_zones.csv` | `delivery_zones` | `.csv` | 311 | 0.0003 | 5 | 6 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 17 | `dining_tables.csv` | `dining_tables` | `.csv` | 1,209 | 0.0012 | 30 | 7 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 18 | `favorites.csv` | `favorites` | `.csv` | 332,128 | 0.3167 | 10,000 | 4 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 19 | `holidays.csv` | `holidays` | `.csv` | 434 | 0.0004 | 9 | 5 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 20 | `ingredients.csv` | `ingredients` | `.csv` | 1,381 | 0.0013 | 20 | 8 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 21 | `juice_corner_schema.dbml` | — | `.dbml` | 18,893 | 0.0180 | 841 (lines) | — | utf-8 (ascii-subset) | — | readable | False | PASS |
| 22 | `loyalty_transactions.csv` | `loyalty_transactions` | `.csv` | 317,860 | 0.3031 | 5,000 | 8 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 23 | `notifications.csv` | `notifications` | `.csv` | 8,460,751 | 8.0688 | 50,030 | 10 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 24 | `operating_hours.csv` | `operating_hours` | `.csv` | 754 | 0.0007 | 21 | 6 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 25 | `order_items.csv` | `order_items` | `.csv` | 117,302,338 | 111.8682 | 2,498,660 | 8 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 26 | `order_status_history.csv` | `order_status_history` | `.csv` | 527,916,586 | 503.4605 | 6,550,136 | 6 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 27 | `orders.csv` | `orders` | `.csv` | 268,143,454 | 255.7215 | 1,000,000 | 28 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 28 | `otp_verifications.csv` | `otp_verifications` | `.csv` | 2,608 | 0.0025 | 30 | 9 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 29 | `password_resets.csv` | `password_resets` | `.csv` | 978 | 0.0009 | 10 | 6 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 30 | `payments.csv` | `payments` | `.csv` | 94,075,356 | 89.7173 | 1,000,000 | 9 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 31 | `product_images.csv` | `product_images` | `.csv` | 2,516 | 0.0024 | 30 | 5 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 32 | `product_ingredients.csv` | `product_ingredients` | `.csv` | 1,083 | 0.0010 | 54 | 5 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 33 | `product_promotions.csv` | `product_promotions` | `.csv` | 128 | 0.0001 | 13 | 3 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 34 | `products.csv` | `products` | `.csv` | 3,008 | 0.0029 | 20 | 10 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 35 | `promotions.csv` | `promotions` | `.csv` | 696 | 0.0007 | 5 | 9 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 36 | `purchase_order_items.csv` | `purchase_order_items` | `.csv` | 1,492 | 0.0014 | 47 | 6 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 37 | `purchase_orders.csv` | `purchase_orders` | `.csv` | 1,836 | 0.0018 | 15 | 11 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 38 | `referrals.csv` | `referrals` | `.csv` | 100,284 | 0.0956 | 1,486 | 7 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 39 | `refunds.csv` | `refunds` | `.csv` | 1,249 | 0.0012 | 10 | 9 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 40 | `reviews.csv` | `reviews` | `.csv` | 57,701,162 | 55.0281 | 748,743 | 8 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 41 | `settings.csv` | `settings` | `.csv` | 980 | 0.0009 | 10 | 7 | utf-8 | `,` | readable | False | PASS |
| 42 | `stock_movements.csv` | `stock_movements` | `.csv` | 3,274 | 0.0031 | 46 | 10 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 43 | `suppliers.csv` | `suppliers` | `.csv` | 722 | 0.0007 | 5 | 8 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 44 | `support_tickets.csv` | `support_tickets` | `.csv` | 311,733 | 0.2973 | 3,000 | 10 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 45 | `ticket_messages.csv` | `ticket_messages` | `.csv` | 529,841 | 0.5053 | 5,218 | 6 | utf-8 (ascii-subset) | `,` | readable | False | PASS |
| 46 | `users.csv` | `users` | `.csv` | 3,890 | 0.0037 | 20 | 11 | utf-8 (ascii-subset) | `,` | readable | False | PASS |

Full headers for all 44 CSVs are preserved in [source_inventory.csv](../reports/phase_0/source_inventory.csv).
