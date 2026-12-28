# FoodPulse — Phase 1 Execution Plan (Excel Validation & Python Business EDA)

**Scope Boundary:** Phase 1 covers **exploratory business analysis, KPI cross-validation between Python and Excel, distribution/trend diagnostics, and initial BI visualization planning**. It does **NOT** repeat Phase 0's full 44-table structural profiling, and it does **NOT** start PostgreSQL loading (Phase 2), staging ETL (Phase 3), or Power BI building (Phase 5).

---

## 1. Guiding Principles & Technical Constraints

1. **No Redundant Phase 0 Work:** Reuse Phase 0 verified outputs (`source_inventory.csv`, `column_profiles.json`, `relationship_validation.csv`, `deep_audit_metrics.json`) directly for metadata/dictionary tabs instead of rescanning all 14.49M rows for basic null/key counts.
2. **Respect Excel's 1,048,576-Row Limit:**
   - Full-table aggregations across `orders` (`1,000,000` rows), `order_items` (`2,498,660` rows), `payments` (`1,000,000` rows), `reviews` (`748,743` rows), and `deliveries` (`550,245` rows) will run in **Python** (chunked `pandas` scripts + clean notebooks).
   - **Excel (`excel/FoodPulse_Data_Profiling.xlsx`)** will consume **clean, bounded, reproducible validation extracts & aggregated summaries** (plus a bounded random sample for PivotTable mechanics) — never loading `order_items`, `order_status_history`, or `delivery_tracking` raw CSVs into Excel sheets.
3. **Strict Scope Alignment (Honest Analytics Only):**
   - **In Scope:** Sales & Revenue (canonical BDT metrics), Branch Performance (3 Dhaka branches), Menu & Product Analytics (5 categories, 20 products), Channel Mix (`dine_in` vs `delivery`), Payment Method Mix & Reconciliation, Coupon Usage & Discount Distribution (excluding stale `coupons.used_count`), Delivery Volume by Zone/Status, Product Ratings & Reviews, and Empirical Customer Uniformity Diagnostics.
   - **Explicitly Excluded:** Delivery SLA/on-time rate, delivery duration/delay bottleneck & rider speed rankings, causal promotional lift, sales-to-inventory consumption reconciliation, customer churn/cohort retention/LTV claims, and YoY/seasonal forecasting.
4. **Immutability & Privacy:** Original raw CSVs in `data/raw/extracted/dataset/` remain untouched; zero PII columns (`name`, `phone`, `email`, `address`, `password_hash`) appear in Excel workbooks, notebooks, or exported charts.

---

## 2. Phase 1 Workstreams & Concrete Deliverables

### Workstream 1 — Reusable Python EDA & Validation Extract Modules (`src/foodpulse/eda/`)
Build lightweight, tested Python modules that produce deterministic CSV aggregates for both notebooks and Excel:
- `daily_branch_channel_summary.csv` (`162 days × 3 branches × 2 channels = ~972` rows) — exact daily orders, completed orders, Gross Item Value, Item Discounts, Coupon Discounts, Net Merchandise Revenue, Delivery Fees, VAT, Gross Customer Billed Amount.
- `monthly_kpi_summary.csv` (`6 months` with explicit `is_complete_order_month` flag marking `2026-01` & `2026-06` as partial).
- `product_category_branch_summary.csv` (`3 branches × 20 products = 60` rows) — units sold, gross item value, item discounts, net item subtotal, average price, share of sales.
- `payment_coupon_summary.csv` — payment counts/amounts by method & status; coupon usage & discount totals by coupon code (verified against `coupon_redemptions`).
- `delivery_zone_review_summary.csv` — delivery volume by zone & status; review rating counts & means by product/category/branch (with `is_completed_order_review` flag).
- `customer_distribution_sample.csv` (`5,000` anonymized rows: `customer_code`, `completed_orders`, `total_billed_bdt`, `net_merch_bdt`, `delivery_share`, `coupon_order_share` — zero PII).

### Workstream 2 — Excel Validation Workbook (`excel/FoodPulse_Data_Profiling.xlsx`)
Generate a formatted, formula-driven Excel workbook (via `openpyxl`) with independent Excel `SUM`/`SUMIFS`/`AVERAGE` cross-check formulas reconciling back to Python totals (`0.00` variance):
1. `README` — Dataset provenance, currency (`BDT ৳`), simulated-data disclaimer, canonical KPI formulas, and Excel row-limit handling note.
2. `Table_Summary` — All 44 tables with Phase 0 verified row counts, sizes, PK/FK status, and Phase 1 inclusion decision (`16` Core / `11` Optional / `17` Excluded).
3. `Data_Quality_Summary` — Structured register of all Phase 0 & Final Gate DQ findings (including `44,010` pre-signup orders, stale `coupons.used_count`, stale `customers.loyalty_balance`, `6` dine-in `out_for_delivery` rows, zero-variance delivery durations).
4. `Order_Validation` — Monthly & Branch × Channel aggregated extract (`~972` daily rows + Excel `SUMIFS` summary block verifying `999,950` completed orders, `1,062,487,854.00 BDT` Net Merchandise Revenue, and `1,147,560,246.47 BDT` Gross Customer Billed Amount).
5. `Product_Validation` — Branch × Category × Product extract (`60` rows) verifying `SUM(line_subtotal) == 1,088,953,920.00 BDT` (completed orders) and `2,498,660` total order lines.
6. `Payment_Coupon_Delivery` — Payment method mix (`1,000,000` rows summarized), coupon redemptions (`386,527`), and delivery volume by zone (`550,245`, with explicit constant-duration caveat).
7. `Customer_Uniformity_Check` — Full `5,000`-customer anonymized summary (fits cleanly in Excel!) with Excel `AVERAGE`, `STDEV.S`, `MIN`, `MAX`, and quantile checks independently confirming the artificial uniform distribution (`mean=200.0`, `std=13.87`).
8. `KPI_Reconciliation` — Master reconciliation table (Python vs. Excel populated in Phase 1; SQL & Power BI columns initialized as templates for Phases 4 and 5).

### Workstream 3 — Focused Python Exploratory Data Analysis (`notebooks/01_business_eda.ipynb` & `reports/phase_1/`)
Instead of repeating Phase 0's raw file audit, author a crisp, business-driven EDA notebook and reproducible report answering the validated FoodPulse business questions:
1. **Sales, Revenue & Discount Economics:** Daily/hourly demand curves, day-of-week patterns, complete-month (`Feb–May 2026`) MoM comparison, discount stacking (`item_discount` vs `coupon_discount`), AOV distribution (`dine_in` vs `delivery`).
2. **Branch Performance:** Dhanmondi vs. Gulshan vs. Banani — testing whether branch revenue, AOV, channel mix, or product mix show real statistical differences or uniform synthetic parity.
3. **Menu & Category Performance:** Top/bottom 20 products by units sold and net item sales, category revenue share, item-discount depth by product, price-tier contribution, and branch-level menu mix.
4. **Payments, Coupons & Reviews:** Payment method mix, coupon code redemption share & average discount per coupon, basket-size comparison (coupon vs non-coupon orders — strictly *observational association*, zero causal claims), and product rating distribution (3–5★ by category/product).
5. **Customer & Operational Diagnostics:** Visual confirmation of uniform customer order/spend distributions (with Chi-square overlay), delivery volume by zone, and explicit summary of what the data *cannot* support.

### Workstream 4 — Initial BI Visualization & Dashboard Blueprint (`docs/PHASE_1_EDA_AND_BI_BLUEPRINT.md`)
Design the revised, data-backed **5-Page Power BI Blueprint** (updating `PROJECT.md`'s 6-page proposal by removing unsupported Inventory/Procurement consumption & Delivery SLA/duration visuals):
- **Page 1: Executive Overview** (Canonical KPIs: Completed Orders, Net Merchandise Revenue, Gross Billed Amount, AOV, Total Discounts, Daily/Monthly Trend with partial months annotated, Branch Mix).
- **Page 2: Branch & Channel Performance** (`dine_in` vs `delivery`, Branch revenue/AOV/channel mix, Delivery Zone volume).
- **Page 3: Menu & Product Analytics** (Category share, Top/Bottom 20 products by units & net item subtotal, Item Discount impact, Product × Branch heatmap).
- **Page 4: Payments, Coupons & Customer Ratings** (Payment method mix, Coupon code usage & discount value, Product ratings 3–5★ by category/product — explicitly noting uniform synthetic distributions & caveats).
- **Page 5: Data Quality & Pipeline Reconciliation** (Built-in transparency page showing raw-to-analytics counts, flagged anomalies, and explicitly documenting unsupported domains like delivery SLA and inventory).

---

## 3. Phase 1 Definition of Done & Exit Gate
- [ ] `excel/FoodPulse_Data_Profiling.xlsx` generated cleanly with working Excel validation formulas reconciling to `0.00` BDT variance against Python full-table totals.
- [ ] `notebooks/01_business_eda.ipynb` executed end-to-end with saved outputs and clean business charts in `reports/phase_1/figures/`.
- [ ] `docs/PHASE_1_EDA_AND_BI_BLUEPRINT.md` completed with confirmed business question list, statistical findings, and revised 5-page Power BI specification.
- [ ] Unit tests added in `tests/eda/` and passing alongside `tests/profiling/`.
- [ ] Raw source CSVs verified unchanged; zero PII exported; stop for approval before Phase 2 (PostgreSQL).
