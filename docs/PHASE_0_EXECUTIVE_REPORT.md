# FoodPulse — Phase 0 Executive Audit Report

**Prepared by:** Data Engineering, Analytics Engineering, Data Architecture & Data Quality Audit  
**Audit Execution Date:** 2026-12-27  
**Readiness Decision:** **READY WITH LIMITATIONS** (Approved to proceed to Phase 1 upon owner sign-off, with unsupported scope explicitly removed)

---

## 1. Project Overview

**FoodPulse** is an end-to-end Restaurant and Food Delivery Analytics & Business Intelligence Platform built on Excel, Python (`pandas`, `numpy`, `scipy`, `matplotlib`, `seaborn`, `pytest`), PostgreSQL, SQL, and Power BI. Phase 0 establishes the enterprise data foundation by auditing the immutable source database before any ETL, PostgreSQL loading, or dashboarding begins.

## 2. Dataset Overview

- **Official Dataset:** *Restaurant & Food Delivery Relational Database (Juice Corner)* — https://www.kaggle.com/datasets/thesohanur/restaurant-and-food-delivery-relational-database (Publisher: `thesohanur`)
- **Domain Context:** Simulated multi-branch operational OLTP database for **Juice Corner BD** (3 Dhaka branches: Dhanmondi, Gulshan, Banani; currency: Bangladeshi Taka **BDT `৳`**; VAT: `5.0%`).
- **Realism Caveat (Verified):** This is **simulated/synthetic data**, not real-world Zomato, Swiggy, or live restaurant operations. Several operational dimensions display synthetic uniformity or zero variance (detailed in Sections 8–12).
- **License:** Reported by Kaggle CLI/API as **CC BY 4.0** (manual webpage version/license verification by project owner recommended).
- **Immutability:** Archive (`data/raw/restaurant-food-delivery-database.zip`, `169.87 MiB`, SHA-256 verified) and extracted files (`data/raw/extracted/dataset/`) remain completely untouched and Git-ignored.

## 3. Actual Number of Source Tables

- **44 relational CSV tables** (verified; matches both `create_juice_corner_schema_postgreSQL.sql` and `juice_corner_schema.dbml` 100%, alongside 2 schema files = **46 total files**).

## 4. Actual Total Number of Records

- **14,486,962 total records** across all 44 CSV files (`1,279,572,272` bytes / `1,220.30 MiB` / `1.280 GB` decimal).
- Eight transactional/event tables account for **99.27%** (`14,385,046` rows) of total volume.

## 5. Source File Inventory

All **46 / 46** files passed structural validation (`0` malformed rows, `0` inconsistent column counts, `0` empty files, `0` encoding errors, `100%` comma delimiter, `44/44` exact CSV-to-SQL column parity).

| Top 10 Tables by Volume | Rows | Columns | Size (MiB) | Status |
|---|---:|---:|---:|---|
| `order_status_history` | 6,550,136 | 6 | 503.46 | PASS |
| `order_items` | 2,498,660 | 8 | 111.87 | PASS |
| `delivery_tracking` | 1,650,735 | 5 | 86.78 | PASS |
| `orders` | 1,000,000 | 28 | 255.72 | PASS |
| `payments` | 1,000,000 | 9 | 89.72 | PASS |
| `reviews` | 748,743 | 8 | 55.03 | PASS |
| `deliveries` | 550,245 | 10 | 86.31 | PASS |
| `coupon_redemptions` | 386,527 | 6 | 17.58 | PASS |
| `notifications` | 50,030 | 10 | 8.07 | PASS |
| `activity_logs` | 15,010 | 10 | 2.10 | PASS |

Full 46-file inventory: [SOURCE_INVENTORY.md](SOURCE_INVENTORY.md) · [source_inventory.csv](../reports/phase_0/source_inventory.csv).

## 6. Database Schema Findings

- **Structure:** 44 tables, 371 columns, 23 custom PostgreSQL ENUMs, 44 single-column `id` primary keys, 60 declared foreign keys (57 inline + 3 delayed cyclic `ALTER TABLE` FKs), 1 `CHECK` constraint (`reviews.rating BETWEEN 1 AND 5`), and 27 SQL indexes.
- **SQL vs. DBML Differences ([SCHEMA_DIFFERENCES.md](SCHEMA_DIFFERENCES.md)):**
  - `0` missing tables, `0` missing columns, `0` enum/PK/FK/nullability mismatches.
  - **1 missing SQL index:** `auth_tokens(tokenable_type, tokenable_id)` exists in DBML only.
  - **2 semantic type differences:** `activity_logs.old_values` & `new_values` (`JSONB` in SQL vs. `json` in DBML).
  - **102 DDL-only enforcement rules:** 53 `ON DELETE` actions, 48 `DEFAULT` definitions, and 1 `CHECK` constraint appear only in SQL DDL.
  - **7 redundant unique indexes** in SQL DDL duplicate inline `UNIQUE` constraints; `settings."group"` uses a SQL reserved keyword.
- **Visual ERDs:** [source_erd.png](../reports/phase_0/source_erd.png) · [core_commerce_erd.png](../reports/phase_0/figures/core_commerce_erd.png).

## 7. Primary and Foreign Key Validation

- **Primary Keys:** **44 / 44 PASS** (`0` nulls, `0` duplicate PKs).
- **Declared UNIQUE Constraints / Indexes:** **100% PASS** (`0` duplicate violations).
- **Exact Full-Row Duplicates:** **0** across all 14,486,962 rows.
- **Declared Foreign Keys:** **60 / 60 PASS** with **0 orphan records** (`100.00%` referential integrity).
- **Polymorphic References (Inferred, Not Enforced):** **6 / 6 PASS** (`0` orphans across `auth_tokens`, `ticket_messages`, `notifications`, and `stock_movements` purchase links).
- **Notable All-NULL FKs:** `loyalty_transactions.order_id` (`5,000/5,000` NULL) and `support_tickets.order_id` (`3,000/3,000` NULL) pass FK checks vacuously because every value is NULL.

Full matrix: [RELATIONSHIP_VALIDATION.md](RELATIONSHIP_VALIDATION.md) · [relationship_validation.csv](../reports/phase_0/relationship_validation.csv).

## 8. Data Quality Summary

Across all 7 quality dimensions, **23 structured findings** were classified ([DATA_QUALITY_REPORT.md](DATA_QUALITY_REPORT.md)):
- **Critical:** `0`
- **High:** `3` (`deliveries` zero-variance durations, `coupons.used_count` stale counter, `stock_movements` extreme sparsity)
- **Medium:** `6` (`6` `dine_in` orders marked `out_for_delivery`, 100% null `order_id` on `support_tickets` & `loyalty_transactions`, plus `5` benign future campaign `end_date`s of `2026-12-31`)
- **Low:** `1` (`33` reviews linked to non-completed/cancelled orders)
- **Informational:** `13` (financial subtotal semantics, synthetic exception sparsity, timezone-naive timestamps, expected nullable columns).

## 9. Most Serious Data Problems

1. **Zero-Variance Synthetic Delivery Durations (High):** Every single one of the `550,233` completed deliveries takes **exactly `45.0` minutes** (`15.0` assign + `10.0` pickup + `20.0` transit; `min=median=mean=max`, `0.0` variance), contradicting `order_status_history` stage durations (`3–10` min uniform).
2. **Stale `coupons.used_count` Counter (High):** `SUM(coupons.used_count) = 190` vs. `386,527` actual redemptions in `coupon_redemptions` (and redemptions exceed declared `usage_limit` of `100–500`).
3. **Unreconcilable Inventory History (High):** Only `46` `stock_movements` (`0` order outflows) and `15` `purchase_orders` exist vs. `1,000,000` orders.
4. **Discount Double-Subtraction Trap (Critical Semantic Finding):** `orders.subtotal` (`1,089,008,540 BDT`) **already deducts** `orders.discount_amount` (`52,376,310 BDT`). Verified across `1,000,000 / 1,000,000` rows: `total_amount = subtotal - coupon_discount + delivery_fee + tax`.
5. **Channel-Status Conflict & Unlinked Support/Loyalty FKs (Medium):** `6` `dine_in` orders carry `status='out_for_delivery'`; `support_tickets.order_id` (`3,000`) and `loyalty_transactions.order_id` (`5,000`) are `100%` NULL.
6. **Simulated Exception Sparsity & Uniformity (Informational):** Only `10` cancelled orders (`0.001%`), `10` refunds (`2026-06-21` only), `0` failed payments, `0` failed deliveries, `0` 1–2★ reviews, `100%` customer repeat rate (`5,000` customers averaging `200` orders each), and `6` riders handling `550,245` deliveries.

## 10. Business Analytics Feasibility

Out of **35 KPIs** evaluated across 10 domains ([BUSINESS_ANALYTICS_FEASIBILITY.md](BUSINESS_ANALYTICS_FEASIBILITY.md), [kpi_feasibility_matrix.csv](../reports/phase_0/kpi_feasibility_matrix.csv)):
- **18 Fully Supported** · **12 Supported with Limitations** · **1 Requires Additional Validation** · **4 Unsupported**.

## 11. Supported KPIs (Highlights)

- **Sales & Revenue (100% Reconciled):** Total Orders (`1,000,000`), Completed Orders (`999,950`), Gross Item Sales (`1,141,327,650 BDT` completed), Item Discounts (`52,373,730 BDT`), Coupon Discounts (`26,466,066 BDT`), Net Food Revenue (`1,062,487,854 BDT`), VAT (`53,124,392.47 BDT`), Delivery Fees (`31,948,000 BDT`), Gross Billed GMV (`1,147,560,246.47 BDT`), AOV (`1,147.62 BDT` billed / `1,062.54 BDT` net food).
- **Branch & Menu Analytics:** Revenue, volume, AOV, category share (`5` categories), product units/sales (`20` products), and branch product mix across `3` branches.
- **Payments, Coupons, Delivery Volume & Reviews:** Payment method mix (`6` methods), 100% payment-to-order reconciliation, coupon redemptions (`386,527` orders = `38.65%`), delivery volume by zone/agent/status, and product ratings (`748,743` reviews, mean `4.3334`, 3–5★).
- **Customer Frequency / RFM (With Caveat):** Computable structurally across `5,000` stable customer IDs, clearly labeled as simulated uniform repeat behavior (`100%` repeat rate).

## 12. Unsupported KPIs (Must Be Excluded or Redesigned)

1. **On-Time Delivery Rate (SLA Compliance):** No `promised_at` / `eta_at` column exists; `delivery_zones.estimated_minutes` is a static zone parameter, not an order-level promise.
2. **Delivery Duration / Delay Bottlenecks / Rider Speed Ranking / Delivery-Time ML:** Zero variance (`45.0` min exact on all `550,233` deliveries).
3. **Promotional Lift / Causal ROI:** Observational simulated data lacks any experimental control group.
4. **Inventory Consumption Reconciled to Menu Sales:** Only `46` stock movements (`0` order outflows) vs. `1,000,000` orders.
5. **Seasonal & Year-over-Year (YoY) Analysis / Seasonal Demand Forecasting:** Only `162` calendar days (`4` full months) in a single year (`2026`) with stationary daily demand (~`6,200/day`).

## 13. Data Grain and Double-Counting Risks

Empirically measured against `orders.csv` (`true SUM(total_amount) = 1,147,618,023.60 BDT`) in [DATA_GRAIN_AND_JOIN_RISKS.md](DATA_GRAIN_AND_JOIN_RISKS.md):
- Naive `orders × order_items` inflates order revenue by **2.995×** (`3,437,661,043.54 BDT`, **+199.5%** error).
- Naive `orders × order_status_history` inflates order revenue by **6.562×** (`7,530,874,287.14 BDT`, **+556.2%** error).
- Naive `orders × reviews` duplicates `163,314` multi-review orders while dropping unreviewed orders.
- Naive `deliveries × delivery_tracking` inflates delivery metrics by **3.000×**.
- **Rule:** Separate star-schema fact tables (`fact_order`, `fact_order_item`, `fact_payment`, `fact_delivery`, `fact_review`) connected solely via conformed dimensions; pre-aggregate child tables before any cross-grain SQL join.

## 14. Temporal Coverage

- **Core Transactional Window (`orders.placed_at`):** `2026-01-11` to `2026-06-21` (**162 consecutive days**, `0` gap days, daily median `6,211` orders).
- **Monthly Completeness:** **4 full months** (`Feb–May 2026`: `173.6k–192.7k` orders/mo) + **2 partial 21-day boundary months** (`Jan 2026`: `128.8k`; `Jun 2026`: `126.3k`). Exclude or daily-normalize partial months for MoM growth.
- **Timezone:** `100%` timezone-naive (do not assume UTC; presumed local `Asia/Dhaka` pending confirmation).
- **Visual Evidence:** [monthly_records_by_table.png](../reports/phase_0/figures/monthly_records_by_table.png) · [orders_by_date.png](../reports/phase_0/figures/orders_by_date.png) · [missing_timestamps_by_table.png](../reports/phase_0/figures/missing_timestamps_by_table.png) · [activity_gaps_and_coverage.png](../reports/phase_0/figures/activity_gaps_and_coverage.png).

## 15. Recommended Warehouse Model

Proposed Star Schema ([DIMENSIONAL_MODEL_PROPOSAL.md](DIMENSIONAL_MODEL_PROPOSAL.md), [proposed_warehouse_model.png](../reports/phase_0/proposed_warehouse_model.png)):
- **8 Conformed Dimensions (SCD Type 1, PII stripped):** `dim_date` (role-playing), `dim_branch`, `dim_customer` (anonymized), `dim_product` (flattened with `categories`), `dim_delivery_agent` (anonymized), `dim_delivery_zone`, `dim_payment_method`, `dim_coupon` (excluding stale `used_count`).
- **5 Phase-1 Core Fact Tables:** `fact_order`, `fact_order_item`, `fact_payment` (with pre-aggregated `refunds`), `fact_delivery` (volume/status; constant duration flagged), `fact_review`.
- **2 Optional Phase-2 Fact Tables:** `fact_order_status_history` (6.55M rows), `fact_coupon_redemption`.

## 16. Recommended Source Tables for Phase 1

- **Essential Phase 1 Core (16 tables, `5,809,359` rows):** `branches`, `holidays`, `categories`, `products`, `customers`, `customer_addresses`, `delivery_zones`, `users` (non-PII fields only), `delivery_personnel`, `coupons`, `orders`, `order_items`, `payments`, `refunds`, `deliveries`, `reviews` *(plus `coupon_redemptions` optional 17th for reconciliation)*.
- **Optional / Phase 2 Deferred (11 tables):** `order_status_history`, `coupon_redemptions`, `support_tickets`, `ticket_messages`, `loyalty_transactions`, `referrals`, `favorites`, `promotions`, `product_promotions`, `dining_tables`, `operating_hours`.
- **Excluded (17 tables):** Security/auth/UI/telemetry (`auth_tokens`, `otp_verifications`, `password_resets`, `activity_logs`, `banners`, `settings`, `product_images`, `carts`, `cart_items`, `notifications`, `delivery_tracking`) and sparse inventory/procurement (`ingredients`, `product_ingredients`, `suppliers`, `purchase_orders`, `purchase_order_items`, `stock_movements`).

## 17. Technical Risks

1. **System `C:` Drive Disk Space (`0.30 GiB` free):** Installing PostgreSQL or Power BI caches on `C:` will fail; keep databases, virtual environments, and temp directories on `D:` (`219.2+ GiB` free) and free space on `C:`.
2. **Excel Worksheet Row Limits:** `order_status_history` (`6.55M`), `order_items` (`2.50M`), and `delivery_tracking` (`1.65M`) exceed Excel's `1,048,576`-row limit; `orders` & `payments` sit at `1,000,000` rows. Use Power Query / Data Model or Python-reconciled summary extracts in Phase 1.
3. **PII & Security Exposure:** `customers`, `users`, `customer_addresses`, `orders` (delivery snapshot fields), `delivery_personnel`, `suppliers`, and auth tables contain PII/hashes; strip before `analytics` and Power BI.
4. **Power BI Scope Adjustment:** Original `PROJECT.md` Page 6 (*Inventory & Procurement*) and Delivery SLA/duration visuals on Page 4 are unsupported by actual data and should be redesigned or dropped before Phase 5.

## 18. Required Remediation (Before & During Phases 1–4)

1. Free space on `C:` (or configure PostgreSQL `PGDATA` on `D:`) and rotate the Kaggle API token shared during setup.
2. Confirm Kaggle dataset version and CC BY 4.0 license directly on the dataset webpage.
3. Approve the official revenue definitions (`Net Food Revenue` vs. `Gross Billed GMV`) and exclusion of `coupons.used_count`, inventory consumption reconciliation, delivery-duration ML, and SLA KPIs.
4. In Phase 3 Staging: add `dq_invalid_channel_status` (flags 6 `dine_in`/`out_for_delivery` orders), `is_completed_order_review` (flags 33 reviews), `is_complete_order_month` (`dim_date`), and `is_synthetic_constant_duration` (`fact_delivery`) without deleting raw rows.

## 19. Test Execution Results

Executed `pytest -v tests/profiling` on `Python 3.14.0` / `pytest 9.2.0` using isolated temporary fixtures (original raw files untouched):
- **Total Tests:** `12`
- **Passed:** `12` (`100%`, duration `8.08s`)
- **Failed:** `0`
- **Skipped:** `0`
- **Coverage:** CSV discovery, row counting, column detection, null calculation, PII masking, duplicate detection, PK validation, FK orphan detection, empty-file detection, malformed CSV handling, SQL & DBML schema parsing/comparison, boolean `email_verified` regression check, report/visual generation, memory-efficient multi-chunk processing, and partial CLI rerun (`run_audit --steps`).
- **Known Limitation:** Tests validate synthetic fixtures rather than the 1.28 GB raw files (intentionally fast and non-destructive for fresh-clone CI).

## 20. Final Readiness Decision

### Decision: **READY WITH LIMITATIONS**

**Evidence:** The FoodPulse source dataset has **100% file readability, 100% schema-to-CSV parity, 100% primary-key uniqueness, 100% foreign-key referential integrity (0 orphans across 60 FKs), and 100% exact financial reconciliation across 1,000,000 orders and 2,498,660 order items**. It is an exceptionally strong foundation for **Sales/Revenue, Branch Performance, Menu/Product Analytics, Payment Mix, Coupon Usage, Delivery Volume, and Product Reviews**.

Proceeding to **Phase 1 (Excel & Python Profiling / EDA)** is recommended **subject to explicit project-owner approval of the reduced honest scope**: dropping unsupported delivery-duration/SLA/ML claims, dropping sales-reconciled inventory/procurement reporting, excluding partial boundary months (`Jan`/`Jun 2026`) from MoM growth, and framing all outputs transparently as simulated Juice Corner BD data.
