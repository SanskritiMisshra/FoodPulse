# FoodPulse — Phase 5 Power BI Validation Report

**Validation Executed (UTC):** `2026-12-28T14:54:07Z`  
**Live Analysis Services Port:** `localhost:54030` (cold-reopened `FoodPulse.pbip` + `105.77 MiB` `cache.abf`)  
**PostgreSQL Verification Role:** `foodpulse_bi_ro` (`analytics` schema only)  
**Machine-Readable Evidence:**
- [powerbi_dax_validation.csv](file:///d:/FoodPulse/reports/phase_5/powerbi_dax_validation.csv)
- [phase_5_summary.json](file:///d:/FoodPulse/reports/phase_5/phase_5_summary.json)

---

## 1. Overall Reconciliation Result

| Metric | Result |
|---|---|
| **Total Independent Live Checks Executed** | **`330`** |
| **Passed** | **`330` (`100.00%`)** |
| **Failed** | **`0`** |
| **DAX Measures Executed Live** | **`55 / 55`** (`45` core + `10` redesign additive) |
| **Imported Tables Verified** | **`13 / 13`** warehouse tables (`5,247,403` fact rows + `5,476` dim rows) + `2` static tables (`_Measures`, `_WaterfallStep`) |
| **Financial Cent-Level Variance** | **`0.00` BDT across every monetary benchmark** |

---

## 2. Executive Financial Benchmark Reconciliation (Live DAX vs. PostgreSQL)

| Measure | Live Power BI DAX | PostgreSQL (`analytics.*`) | Variance | Status |
|---|---:|---:|---:|---|
| Completed Orders | `999,950` | `999,950` | `0` | **PASS** |
| Total Orders (All) | `1,000,000` | `1,000,000` | `0` | **PASS** |
| In-Flight Orders | `40` | `40` | `0` | **PASS** |
| Cancelled Orders | `10` | `10` | `0` | **PASS** |
| Gross Item Value (Completed) | `1,141,327,650.00` | `1,141,327,650.00` | `0.00` | **PASS** |
| Item Discounts (Completed) | `52,373,730.00` | `52,373,730.00` | `0.00` | **PASS** |
| Order Subtotal (Completed) | `1,088,953,920.00` | `1,088,953,920.00` | `0.00` | **PASS** |
| Coupon Discounts (Completed) | `26,466,066.00` | `26,466,066.00` | `0.00` | **PASS** |
| **Net Merchandise Revenue (Completed)** | **`1,062,487,854.00`** | **`1,062,487,854.00`** | **`0.00`** | **PASS** |
| Delivery Fees (Completed) | `31,948,000.00` | `31,948,000.00` | `0.00` | **PASS** |
| **Net Operating Revenue (Completed)** | **`1,094,435,854.00`** | **`1,094,435,854.00`** | **`0.00`** | **PASS** |
| Stored VAT (5%, Verbatim) | `53,124,392.47` | `53,124,392.47` | `0.00` | **PASS** |
| **Gross Customer Billed (Completed)** | **`1,147,560,246.47`** | **`1,147,560,246.47`** | **`0.00`** | **PASS** |
| Paid Payment Amount | `1,147,560,246.47` | `1,147,560,246.47` | `0.00` | **PASS** |
| Pending Payment Amount | `45,124.13` | `45,124.13` | `0.00` | **PASS** |
| Refunded Payment Amount | `12,653.00` | `12,653.00` | `0.00` | **PASS** |
| Processed Refund Amount | `12,653.00` | `12,653.00` | `0.00` | **PASS** |
| All-Orders Gross Billed | `1,147,618,023.60` | `1,147,618,023.60` | `0.00` | **PASS** |
| All-Orders Item Discounts | `52,376,310.00` | `52,376,310.00` | `0.00` | **PASS** |
| All-Orders Coupon Discounts | `26,467,393.50` | `26,467,393.50` | `0.00` | **PASS** |
| Completed Units Sold (`fact_order_item`) | `4,995,130` | `4,995,130` | `0` | **PASS** |
| Product Line Subtotal (`fact_order_item`) | `1,088,953,920.00` | `1,088,953,920.00` | `0.00` | **PASS** |
| Average Order Value (Net Merchandise) | `1,062.5410` | `1,062.5410` | `0.0000` | **PASS** |
| `FREEDEL` Dine-In Leakage (Completed) | `1,449,700.00` | `1,449,700.00` | `0.00` | **PASS** |
| Completed-Order Reviews | `748,710` | `748,710` | `0` | **PASS** |
| Average Review Rating (Completed) | `4.3334` | `4.3334` | `0.0000` | **PASS** |
| Low-Star Reviews (1–2★ Floor) | `0` | `0` | `0` | **PASS** |

*Display rounding note:* KPI cards display `৳1.06bn`, `৳1.09bn`, `৳1.15bn`, `৳1,062.54` for executive readability while underlying VertiPaq `Currency.Type` values and table visuals maintain exact cent-level precision (`0.00` BDT variance).

---

## 3. Financial Waterfall Bridge Proof (`Waterfall Component (BDT)`)

| Step | Label | Live DAX (BDT) | PostgreSQL (BDT) | Status |
|---:|---|---:|---:|---|
| 1 | Gross Item Value | `+1,141,327,650.00` | `+1,141,327,650.00` | **PASS** |
| 2 | Item Discounts | `-52,373,730.00` | `-52,373,730.00` | **PASS** |
| 3 | Coupon Discounts | `-26,466,066.00` | `-26,466,066.00` | **PASS** |
| 4 | Delivery Fees | `+31,948,000.00` | `+31,948,000.00` | **PASS** |
| 5 | Stored VAT (5%) | `+53,124,392.47` | `+53,124,392.47` | **PASS** |
| **Total** | **Sum(Steps 1..5) = Gross Customer Billed** | **`1,147,560,246.47`** | **`1,147,560,246.47`** | **PASS (`0.00`)** |

---

## 4. Partial-Month Guarded MoM Growth Proof

| Month | Complete Month? | Completed Orders | Net Merchandise Revenue (BDT) | Live DAX MoM % | PG `vw_monthly_revenue` | Status |
|---|---|---:|---:|---:|---:|---|
| `2026-01` | `False` (21d) | `128,830` | `136,674,559.50` | `BLANK` | `NULL` | **PASS** |
| `2026-02` | `True` (28d) | `173,600` | `184,449,533.00` | `BLANK` | `NULL` | **PASS** |
| `2026-03` | `True` (31d) | `192,692` | `204,929,088.00` | `+11.10%` | `+11.10%` | **PASS** |
| `2026-04` | `True` (30d) | `186,524` | `198,095,667.00` | `-3.33%` | `-3.33%` | **PASS** |
| `2026-05` | `True` (31d) | `192,057` | `203,877,750.00` | `+2.92%` | `+2.92%` | **PASS** |
| `2026-06` | `False` (21d) | `126,247` | `134,461,256.50` | `BLANK` | `NULL` | **PASS** |

---

## 5. Multi-Dimensional Slicer & Cross-Filter Verification
- **Conformed 4-Fact Cross-Filter (`Dhanmondi Branch` × `2026-03`):** `9 / 9` measures across `fact_order`, `fact_order_item`, `fact_payment`, and `fact_review` reconciled `0.00` BDT / `0` rows.
- **Degenerate Order-Channel Cross-Filter (`Dhanmondi Branch` × `2026-03` × `delivery`):** `5 / 5` `fact_order` measures reconciled `0.00` BDT.
- **Category Hierarchy Cross-Filter (`Fresh Juices` × `Gulshan Branch` × `2026-04`):** `4 / 4` item & review measures reconciled `0.00` BDT / `0.0000` rating.
- **Complete-Months-Only Slicer (`Feb–May 2026`):** `4 / 4` volume & revenue measures reconciled `0.00` BDT.
- **All 20 Products, All 3 Branches, All 6 Payment Methods × Statuses, All 6 Coupons × Channels (`FREEDEL` `delivery` vs `dine_in`), and Rating Distribution (`3★/4★/5★`, `0` 1–2★):** `100% PASS`.

---

## 6. Live Issues Caught & Resolved During Phase 5 Testing
1. **`MoM Net Merchandise Growth %` DAX boolean bug:** `MIN(dim_date[is_complete_order_month])` raised a VertiPaq runtime error on boolean type → replaced with `MINX(dim_date, INT(dim_date[is_complete_order_month])) = 1` and verified `PASS` across all 6 months.
2. **`Low-Star Reviews (1-2 Star)` card blank display:** Returned `BLANK` instead of `0` → updated with `+ 0` so Page 6 explicitly displays `0`.
3. **PBIR v2.0 `actionButton` & `shape` default state selectors:** Initial preview rendered default teal fill / blank button text → split toggle-level `show` and state-level `"selector": {"id": "default"}` properties, producing the Deep Navy sidebar, white active pill, and semantic KPI accent bars.
4. **Custom visualType typo on Pages 4 & 6:** Visual screenshot inspection caught `"stackedBarChart"` rendering as a missing custom visual on `Order Channel Mix by Branch` (Page 4) and `Rating Distribution by Product` (Page 6) → corrected to Power BI's native `"barChart"` and re-verified visually with `0` errors across all 6 pages.
5. **Exact integer display on `Completed Orders` & `AOV`:** Changed KPI card display units to `1` (`None`) on Executive Overview and Branch Performance so `Completed Orders` displays exact **`999,950`** and `Average Order Value` displays **`৳1,062.54`** rather than rounded `1M` / `৳1.06K`.

---

## 7. Genuine Desktop Screenshot Visual Inspection (6 / 6 Verified)
All 6 screenshots were captured directly from the live cold-reopened Power BI Desktop window (`1938×1038`) and individually inspected:
1. [01_executive_overview.png](file:///d:/FoodPulse/reports/phase_5/screenshots/01_executive_overview.png) — Verified (`999,950` completed orders, partial-month banner, 6 KPIs, 5 visuals, zero errors).
2. [02_sales_revenue_analytics.png](file:///d:/FoodPulse/reports/phase_5/screenshots/02_sales_revenue_analytics.png) — Verified (8 KPIs, dynamic 5-step waterfall, daily/monthly/branch/channel visuals, zero errors).
3. [03_product_category_analytics.png](file:///d:/FoodPulse/reports/phase_5/screenshots/03_product_category_analytics.png) — Verified (item-grain Line Subtotal, 20 products, 5 categories, ranked matrix, zero errors).
4. [04_branch_performance.png](file:///d:/FoodPulse/reports/phase_5/screenshots/04_branch_performance.png) — Verified (3 Dhaka branches, stacked `barChart` channel mix, zero multi-fact fan-out, zero errors).
5. [05_payment_coupon_analytics.png](file:///d:/FoodPulse/reports/phase_5/screenshots/05_payment_coupon_analytics.png) — Verified (settlement vs revenue separation, `FREEDEL` `delivery` vs `dine_in` split, zero errors).
6. [06_customer_feedback.png](file:///d:/FoodPulse/reports/phase_5/screenshots/06_customer_feedback.png) — Verified (`0` 1–2★ synthetic floor disclosure, 5★/4★/3★ breakdown, stacked product rating `barChart`, zero errors).
