# FoodPulse — Dataset Download & Verification Report

## 1. Source & Download Summary

| Field | Value | Status / Provenance |
|---|---|---|
| **Dataset Name** | Restaurant & Food Delivery Relational Database (Juice Corner) | Publisher-stated / Kaggle API |
| **Official Dataset URL** | https://www.kaggle.com/datasets/thesohanur/restaurant-and-food-delivery-relational-database | Official source |
| **Download Date (Local)** | 2026-12-27 | Observed |
| **Download Method** | Kaggle CLI v2.2.6 (`kaggle datasets download -d thesohanur/restaurant-and-food-delivery-relational-database`) | Observed |
| **Stored Archive Path** | `data/raw/restaurant-food-delivery-database.zip` | Observed (archive bytes preserved unchanged from Kaggle download; archive filename normalized to required target path) |
| **Archive SHA-256** | `0e4bb5b70626f82656b59f234b5c932757c455de0e08c73e3bcd6a326d417224` | Observed |
| **Extracted Directory** | `data/raw/extracted/` (nested subfolder: `data/raw/extracted/dataset/`) | Observed |
| **Download Status** | **SUCCESS** | Observed |
| **ZIP Integrity (`zipfile.testzip()`)** | **PASSED** (0 corrupt CRC entries across 46 archive members) | Observed |
| **Extraction Status** | **SUCCESS** (`EXTRACTED_OK`; original archive preserved unchanged) | Observed |
| **License Information** | Reported by Kaggle CLI/API as **Attribution 4.0 International (CC BY 4.0)** | **API-reported; manual webpage verification by project owner still pending** |
| **Dataset Version** | Not verified from webpage | **Unverified** (confirm current Kaggle dataset version on the official page during Phase 0) |

---

## 2. Size, Format & Storage Verification

| Metric | Observed Value |
|---|---|
| **Downloaded Archive Size** | `178,122,867` bytes (`169.87 MiB` / `178.12 MB`) |
| **Total Extracted Size** | `1,279,572,272` bytes (`1,220.30 MiB` / `1.192 GiB` / `1.280 GB` decimal) |
| **Total Extracted Files** | **46 files** |
| **File Format Breakdown** | `.csv`: 44 files · `.sql`: 1 file · `.dbml`: 1 file |
| **SQL Schema / DB Documentation Files** | **Yes (2 files):** `dataset/create_juice_corner_schema_postgreSQL.sql` (25,568 bytes) and `dataset/juice_corner_schema.dbml` (18,893 bytes). No separate README or PDF documentation file is inside the archive. |
| **Corrupted / Unreadable / Empty Files** | **None (0)** — all 46 files passed ZIP CRC verification, non-zero byte check, and UTF-8 / binary readability checks. |
| **Available Disk Space After Extraction (`D:`)** | **219.27 GiB free** |
| **Available Disk Space After Extraction (`C:`)** | **0.30 GiB free** (see Warnings below) |

---

## 3. Git Protection Verification

- [.gitignore](../.gitignore) exists at the repository root and ignores:
  - `data/raw/`
  - `data/interim/`
  - `data/processed/`
  - `.venv/`, `.env`, `.env.*` (except `!.env.example`), `.tmp/`, and Python cache/log files.
- No raw data, extracted files, or credentials have been staged or committed.

---

## 4. Actual Extracted File Inventory

All 46 files were extracted intact without modifying, renaming, or deleting any original source file inside `data/raw/extracted/`:

| # | Relative Path (under `data/raw/extracted/`) | Format | Size (Bytes) | Size (MB, decimal) | Check Status |
|---:|---|---|---:|---:|---|
| 1 | `dataset/activity_logs.csv` | `.csv` | 2,202,019 | 2.20 | OK |
| 2 | `dataset/auth_tokens.csv` | `.csv` | 6,215 | 0.01 | OK |
| 3 | `dataset/banners.csv` | `.csv` | 708 | <0.01 | OK |
| 4 | `dataset/branches.csv` | `.csv` | 491 | <0.01 | OK |
| 5 | `dataset/cart_items.csv` | `.csv` | 1,811 | <0.01 | OK |
| 6 | `dataset/carts.csv` | `.csv` | 1,195 | <0.01 | OK |
| 7 | `dataset/categories.csv` | `.csv` | 658 | <0.01 | OK |
| 8 | `dataset/coupon_redemptions.csv` | `.csv` | 18,432,800 | 18.43 | OK |
| 9 | `dataset/coupons.csv` | `.csv` | 1,021 | <0.01 | OK |
| 10 | `dataset/create_juice_corner_schema_postgreSQL.sql` | `.sql` | 25,568 | 0.03 | OK |
| 11 | `dataset/customer_addresses.csv` | `.csv` | 1,205,448 | 1.21 | OK |
| 12 | `dataset/customers.csv` | `.csv` | 951,840 | 0.95 | OK |
| 13 | `dataset/deliveries.csv` | `.csv` | 90,506,244 | 90.51 | OK |
| 14 | `dataset/delivery_personnel.csv` | `.csv` | 531 | <0.01 | OK |
| 15 | `dataset/delivery_tracking.csv` | `.csv` | 90,996,788 | 91.00 | OK |
| 16 | `dataset/delivery_zones.csv` | `.csv` | 311 | <0.01 | OK |
| 17 | `dataset/dining_tables.csv` | `.csv` | 1,209 | <0.01 | OK |
| 18 | `dataset/favorites.csv` | `.csv` | 332,128 | 0.33 | OK |
| 19 | `dataset/holidays.csv` | `.csv` | 434 | <0.01 | OK |
| 20 | `dataset/ingredients.csv` | `.csv` | 1,381 | <0.01 | OK |
| 21 | `dataset/juice_corner_schema.dbml` | `.dbml` | 18,893 | 0.02 | OK |
| 22 | `dataset/loyalty_transactions.csv` | `.csv` | 317,860 | 0.32 | OK |
| 23 | `dataset/notifications.csv` | `.csv` | 8,460,751 | 8.46 | OK |
| 24 | `dataset/operating_hours.csv` | `.csv` | 754 | <0.01 | OK |
| 25 | `dataset/order_items.csv` | `.csv` | 117,302,338 | 117.30 | OK |
| 26 | `dataset/order_status_history.csv` | `.csv` | 527,916,586 | 527.92 | OK |
| 27 | `dataset/orders.csv` | `.csv` | 268,143,454 | 268.14 | OK |
| 28 | `dataset/otp_verifications.csv` | `.csv` | 2,608 | <0.01 | OK |
| 29 | `dataset/password_resets.csv` | `.csv` | 978 | <0.01 | OK |
| 30 | `dataset/payments.csv` | `.csv` | 94,075,356 | 94.08 | OK |
| 31 | `dataset/product_images.csv` | `.csv` | 2,516 | <0.01 | OK |
| 32 | `dataset/product_ingredients.csv` | `.csv` | 1,083 | <0.01 | OK |
| 33 | `dataset/product_promotions.csv` | `.csv` | 128 | <0.01 | OK |
| 34 | `dataset/products.csv` | `.csv` | 3,008 | <0.01 | OK |
| 35 | `dataset/promotions.csv` | `.csv` | 696 | <0.01 | OK |
| 36 | `dataset/purchase_order_items.csv` | `.csv` | 1,492 | <0.01 | OK |
| 37 | `dataset/purchase_orders.csv` | `.csv` | 1,836 | <0.01 | OK |
| 38 | `dataset/referrals.csv` | `.csv` | 100,284 | 0.10 | OK |
| 39 | `dataset/refunds.csv` | `.csv` | 1,249 | <0.01 | OK |
| 40 | `dataset/reviews.csv` | `.csv` | 57,701,162 | 57.70 | OK |
| 41 | `dataset/settings.csv` | `.csv` | 980 | <0.01 | OK |
| 42 | `dataset/stock_movements.csv` | `.csv` | 3,274 | <0.01 | OK |
| 43 | `dataset/suppliers.csv` | `.csv` | 722 | <0.01 | OK |
| 44 | `dataset/support_tickets.csv` | `.csv` | 311,733 | 0.31 | OK |
| 45 | `dataset/ticket_messages.csv` | `.csv` | 529,841 | 0.53 | OK |
| 46 | `dataset/users.csv` | `.csv` | 3,890 | <0.01 | OK |

---

## 5. Errors & Warnings

- **Download / Extraction Errors:** None (`0` errors).
- **Warning — Low Free Space on `C:` Drive (`0.30 GiB` free):** Keep virtual environments, PostgreSQL data directories, temporary files, and caches on `D:` (`219.27 GiB` free), and free space on `C:` before installing heavy local software (e.g., PostgreSQL / Power BI Desktop if not already installed).
- **Warning — Large CSV Files:** `order_status_history.csv` (`527.92 MB`), `orders.csv` (`268.14 MB`), `order_items.csv` (`117.30 MB`), `payments.csv` (`94.08 MB`), `delivery_tracking.csv` (`91.00 MB`), and `deliveries.csv` (`90.51 MB`) are large; Phase 0 auditing and profiling should use streaming/chunked reads rather than naive full-table loading in memory or Excel worksheets.
- **Warning — Potentially Sensitive Tables Present:** Filenames include `auth_tokens.csv`, `password_resets.csv`, `otp_verifications.csv`, `users.csv`, `customers.csv`, and `customer_addresses.csv`. Even though the dataset is publisher-described as simulated, Phase 0 must flag sensitive columns without printing personal/credential-like values into reports or logs.
- **Security Action Reminder:** Because a Kaggle API token was shared in chat during setup, revoke/rotate that token in Kaggle Account Settings (`https://www.kaggle.com/settings`) and update `C:\Users\sansk\.kaggle\access_token` locally.
- **License & Version Verification:** Kaggle CLI/API reported `Attribution 4.0 International (CC BY 4.0)`. Confirm the current dataset version and license directly on the Kaggle webpage before finalizing `docs/DATA_SOURCE.md` in Phase 0.

---

## 6. Next Recommended Action

1. Review this report and verify the dataset license/version on the Kaggle page.
2. Rotate the Kaggle API token shared in chat and consider freeing space on `C:`.
3. Once approved, proceed to **Phase 0 (Foundation & Dataset Audit)**: inspect `create_juice_corner_schema_postgreSQL.sql` and `juice_corner_schema.dbml`, calculate exact row counts and column inventories for all 44 CSV files, validate keys/orphans/nulls/ranges, assess PII risk, and produce `docs/DATA_SOURCE.md`, the source ERD, and the draft data dictionary.
