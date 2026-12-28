# FoodPulse — Phase 0 Summary (Enterprise Data Foundation & Dataset Audit)

**Execution Date:** 2026-12-27  
**Python / Environment:** Python `3.14.0` (`D:\FoodPulse\.venv`) · `pandas 3.1.2`, `numpy 2.5.5`, `scipy 1.18.1`, `matplotlib 3.11.2`, `seaborn 0.13.2`, `openpyxl 3.1.5`, `chardet 7.8.0`, `pytest 9.2.0`  
**Audit Entry Point:** `python -m foodpulse.profiling.run_audit` (`682.89s` full 7-step run + `70.03s` refreshed Step 6 quality/KPI rerun)  
**Readiness Decision:** **READY WITH LIMITATIONS** (Proceed to Phase 1 after user approval; exclude unsupported delivery-duration/SLA, inventory-reconciliation, and causal-lift scope).

---

## 1. Key Verified Dataset Facts

- **Files & Scale:** **46** extracted files (`44` CSVs + `1` PostgreSQL DDL + `1` DBML), totaling **14,486,962** rows and **1,220.30 MiB** (`1.280 GB` decimal). **46/46 PASS** (0 malformed rows, 0 empty files, 0 encoding failures, 0 duplicate filenames).
- **Schema Integrity:** **44** tables, **371** columns, **23** ENUMs, **60** declared FKs, **27** SQL indexes (`1` index `auth_tokens(tokenable_type, tokenable_id)` exists in DBML only). CSV headers match SQL DDL **44/44 (100%)** in column names and order.
- **Relational Integrity:** **44/44** PKs PASS, **100%** declared UNIQUE constraints PASS, **0** exact full-row duplicates across 14.49M rows, **60/60** declared FKs PASS with **0 orphan records**, and **6/6** polymorphic reference patterns PASS (`0` orphans).
- **Financial Reconciliation:** **100.000% exact** across `1,000,000` orders (`2,498,660` items, `1,000,000` payments, `386,527` coupon redemptions):
  - `orders.subtotal == SUM(order_items.subtotal)` (already net of `orders.discount_amount` = `52,376,310 BDT`)
  - `orders.total_amount == orders.subtotal - orders.coupon_discount + orders.delivery_fee + orders.tax` (`1,147,618,023.60 BDT` total; `1,147,560,246.47 BDT` across `999,950` completed orders; currency = BDT `৳`, 5% VAT).
- **Temporal Window:** `orders.placed_at` spans **162 consecutive days** (`2026-01-11` to `2026-06-21`, `0` gap days, **4 complete calendar months** Feb–May 2026 + 2 partial boundary months Jan & Jun 2026). All timestamps are **timezone-naive**.

---

## 2. Most Important Findings Governing Phase 1–6 Scope

1. **Zero-Variance Delivery Durations (High):** All `550,233` completed deliveries take **exactly `45.0` minutes** (`15.0` assign + `10.0` pickup + `20.0` transit, `0.0` variance) and contradict `order_status_history` (`3–10` min uniform). Delivery-delay bottlenecks, rider speed ranking, SLA compliance, and delivery-time ML are **Unsupported**.
2. **Double-Counting Multipliers (High):** Naive joins inflate `orders.total_amount` (`1.148B BDT`) by **2.995×** (`3.438B BDT`) with `order_items` and **6.562×** (`7.531B BDT`) with `order_status_history`. Separate star-schema fact tables are mandatory.
3. **Discount Double-Subtraction Trap (Critical Semantic Finding):** Subtracting `orders.discount_amount` from `orders.subtotal` would wrongly erase `52.38M BDT` because `orders.subtotal` already reflects item-level discounts.
4. **Stale Coupon Counter (High):** `SUM(coupons.used_count) = 190` vs. `386,527` actual redemptions. Never report `coupons.used_count`.
5. **Unreconcilable Inventory History (High):** `stock_movements` has only `46` rows (`0` order outflows) and `purchase_orders` has `15` rows against `1,000,000` orders. Defer Inventory & Procurement from Phase 1 core BI.
6. **Simulated Uniformity & Edge-Case Sparsity (Informational):** Only `10` cancelled orders (`0.001%`), `10` refunds (`2026-06-21` only), `0` failed payments, `0` failed deliveries, `0` 1–2★ reviews, `100%` customer repeat rate (`5,000` customers averaging `200` orders each), `6` riders handling `550,245` deliveries, and `100%` null `order_id` on `support_tickets` (`3,000`) & `loyalty_transactions` (`5,000`).
7. **Channel-Status Anomaly (Medium):** `6` `dine_in` orders carry `status='out_for_delivery'` — flag in staging without deleting raw rows.

---

## 3. Deliverable Index

| Category | Generated Artifacts |
|---|---|
| **Audit Framework** | `src/foodpulse/profiling/{config,file_inspector,schema_parser,column_profiler,key_validator,relationship_validator,business_feasibility,report_generator,run_audit}.py`, `pyproject.toml` |
| **Automated Tests** | `tests/profiling/{conftest,test_file_inspector,test_schema_parser,test_column_profiler_and_keys,test_relationships_and_reporting}.py` |
| **Machine-Readable Reports** | `reports/phase_0/{source_inventory,schema_inventory,column_profiles,data_quality_results,relationship_validation,kpi_feasibility_matrix,monthly_record_coverage,source_to_target_mapping}.csv` + `.json` exports |
| **Visuals & ERDs** | `reports/phase_0/{source_erd,proposed_warehouse_model}.png`, `reports/phase_0/figures/{core_commerce_erd,monthly_records_by_table,orders_by_date,missing_timestamps_by_table,activity_gaps_and_coverage}.png` |
| **Phase 0 Documentation** | `docs/{DATA_SOURCE,SOURCE_INVENTORY,SCHEMA_ANALYSIS,SCHEMA_DIFFERENCES,DATA_DICTIONARY,DATA_QUALITY_REPORT,RELATIONSHIP_VALIDATION,BUSINESS_DOMAIN_MAPPING,BUSINESS_ANALYTICS_FEASIBILITY,DATA_GRAIN_AND_JOIN_RISKS,TEMPORAL_COVERAGE_ANALYSIS,DIMENSIONAL_MODEL_PROPOSAL,SOURCE_TO_TARGET_MAPPING,PHASE_0_SUMMARY,PHASE_0_EXECUTIVE_REPORT}.md` |
