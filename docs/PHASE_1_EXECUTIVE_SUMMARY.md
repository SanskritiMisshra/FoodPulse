# FoodPulse — Phase 1 Executive Summary & BI Visualization Blueprint

**Phase Status:** Completed & Verified (2026-12-27)  
**Scope:** Exploratory Data Analysis (Python), Formula-Driven Excel Business Analysis, Statistical Validation, and Initial Power BI Planning (**PostgreSQL, ETL, ML, and Power BI building NOT started**).  
**Dataset Note:** Simulated operational dataset (**Juice Corner BD**, 3 Dhaka branches, BDT `৳`, `2026-01-11` to `2026-06-21`, zero PII exported).

---

## 1. Headline Verified Business Metrics (`999,950` Completed Orders)

| Metric | Verified Total (BDT `৳`) | Per Completed Order | Key Takeaway |
|---|---:|---:|---|
| **Completed Orders** | **`999,950`** (`99.995%`) | — | `55.03%` Delivery (`550,233`) · `44.97%` Dine-In (`449,717`); `50` tail orders unpaid/cancelled |
| **Gross Item Value** | `1,141,327,650.00` | `1,141.38` | `2,498,536` completed item lines (~`2.50` lines/order) |
| **Total Combined Discounts** | `-78,839,796.00` | `-78.84` | `6.91%` of Gross Item Value (`52.37M` item discounts + `26.47M` coupon discounts — non-overlapping) |
| **Net Merchandise Revenue** | **`1,062,487,854.00`** | **`1,062.54`** | Core food & beverage revenue net of all discounts (excl. delivery fee & VAT) |
| **Delivery Fees Billed** | `31,948,000.00` | `58.06` *(per delivery)* | Strictly `50` or `60 BDT` (`-7.99M BDT` below un-capped `delivery_zones` tariffs in Zones 3–5) |
| **Net Operating Revenue** | **`1,094,435,854.00`** | **`1,094.49`** | Net Merchandise Revenue + Delivery Fees (excl. pass-through VAT) |
| **VAT Collected (`5.0%`)** | `53,124,392.47` | `53.13` | Pass-through government VAT on Net Merchandise Revenue |
| **Gross Customer Billed** | **`1,147,560,246.47`** | **`1,147.62`** | Reconciles `100.00%` (`0.00` diff) to `payments` (`status='paid'`) |

---

## 2. Top Five Analytical Insights for Stakeholders

1. **Daily Demand Is Stationary; Apparent Monthly Drops Are Calendar Truncation Artifacts:** Across the `4` complete months (`Feb–May 2026`), average daily Net Merchandise Revenue stays flat at `6.58M–6.61M BDT/day` (`6,195–6,217` orders/day). Raw monthly drops in `Jan` (`136.7M`) and `Jun` (`134.5M`) occur solely because both boundary months contain only `21` active days. Hourly volume is also flat across all `24` hours (`41.3k–42.2k/hour`).
2. **Menu Revenue Concentration Is Driven by Price Tier, Not Unit Popularity:** Every category (`4` products each) holds an identical `~20.0%` share of units sold, yet **Smoothies (`23.65%`)** and **Healthy Snacks (`23.41%`)** generate **`47.06%`** of net item sales (`512.38M BDT`) due to higher catalog prices (`200–320 BDT`) versus Fresh Juices (`16.27%`) and Mocktails (`16.77%`).
3. **Delivery Fee Cap Creates a `7.99M BDT` Tariff Gap in Outer Zones:** Objective comparison proves `orders.delivery_fee = LEAST(delivery_zones.delivery_fee, 60 BDT)` across all `550,233` deliveries—matching Zones 1–2 (`50`/`60 BDT`) `100%` while billing `60 BDT` on `100%` of orders in Zones 3–5 (`70`/`80`/`100 BDT` zone tariffs). Business ops should confirm whether this `60 BDT` ceiling is intentional or a pricing defect.
4. **Discounts Have Mechanical Selection Bias & Coupon Governance Gaps:** Larger baskets appear to correlate with item discounts (`1,265` vs `725 BDT`) purely because `9` of `20` products (including the priciest items) carry automatic discounts—NOT causal lift. Two coupon codes (`VIP100`, `JUICE20`) drive `47.5%` (`12.58M BDT`) of coupon cost, and `FREEDEL` was redeemed on `28,994` dine-in orders (`1.45M BDT`).
5. **Statistical Parity Across Branches, Payments, Customers & Reviews Must Be Disclosed:** Chi-Square / ANOVA tests confirm uniform simulated parity across the 3 branches (`p = 0.376` volume, `p = 0.266` AOV), 6 payment methods (`p = 0.779`, `0` failed), `5,000` customers (`p = 0.973`, `100%` active all `6` months, `44,010` pre-signup orders), and truncated `3–5★` reviews (`mean = 4.3334`, `0` 1–2★ ratings).

---

## 3. Revised 5-Page Power BI Visualization Blueprint (Planned for Phase 5)

Based on Phase 0 & Phase 1 evidence, FoodPulse replaces `PROJECT.md`'s unsupported 6-page outline (removing Inventory Consumption and Delivery SLA/duration visuals) with an honest, high-credibility **5-Page Executive BI Architecture**:

| Page | Title | Core Visuals & Verified Data Sources | Built-In Guardrails |
|---:|---|---|---|
| **1** | **Executive Overview** | KPI cards (Completed Orders, Net Merchandise Revenue, Net Operating Revenue, Gross Billed, AOV, Total Discounts); Financial Waterfall; Daily & Monthly Revenue Trend (`fact_order`, `dim_date`) | Explicit toggle/badge flagging partial `Jan`/`Jun` months; never mixes VAT into Net Merchandise Revenue |
| **2** | **Branch & Channel Performance** | Branch × Channel matrix (Dhanmondi / Gulshan / Banani × `delivery` / `dine_in`); Delivery Zone volume & objective Fee Variance panel (`fact_order`, `dim_branch`, `dim_delivery_zone`) | Displays both Net Merch AOV & Gross Billed AOV so delivery fees don't distort comparisons |
| **3** | **Menu & Product Analytics** | Category revenue vs. unit share split; Top/Bottom 20 Products ranked by Net Item Subtotal with Item-Discount overlay; Branch × Product mix (`fact_order_item`, `dim_product`) | Strict item grain (`fact_order_item` only — zero order-total double counting) |
| **4** | **Payments, Coupons & Product Reviews** | Payment Method mix (`fact_payment`); Coupon Cost & Redemption breakdown (`dim_coupon`, `fact_order`); 4-tier Discount Stacking; Product Rating distribution (`fact_review`) | Excludes stale `coupons.used_count`; labels coupon/discount comparisons strictly observational; flags `3–5★` truncation |
| **5** | **Data Quality, Uniformity & Reconciliation** | Pipeline row-count reconciliation (Raw → Staging → Analytics); Customer order-frequency uniformity chart; Flagged DQ exceptions (`6` dine-in `out_for_delivery`, `33` non-completed reviews, `7.99M` fee cap); Explicit Excluded-Scope notice (Delivery SLA/ML, Inventory Consumption, Customer Churn/LTV) | Demonstrates enterprise transparency for technical reviewers and business stakeholders |

---

## 4. Phase 1 Deliverables & Verification Status
- **Python EDA Package:** `src/foodpulse/eda/{config,extracts,charts,excel_builder,run_phase1}.py`
- **Executed Notebook:** [01_business_eda.ipynb](../notebooks/01_business_eda.ipynb) (`8` code cells executed with `0` errors)
- **Excel Workbook:** [FoodPulse_Data_Profiling.xlsx](../excel/FoodPulse_Data_Profiling.xlsx) (`9` formatted sheets, live formulas, native charts, AutoFilters, row-limit safe)
- **Visualizations:** `8` publication-grade business charts in `reports/phase_1/figures/`
- **Documentation:** [PHASE_1_FINDINGS.md](PHASE_1_FINDINGS.md), [PHASE_1_DATA_DICTIONARY.md](PHASE_1_DATA_DICTIONARY.md), [PHASE_1_KPI_VALIDATION.md](PHASE_1_KPI_VALIDATION.md), [PHASE_1_EXECUTIVE_SUMMARY.md](PHASE_1_EXECUTIVE_SUMMARY.md)
- **Next Step (Waiting for Approval):** Proceed to **Phase 2 (PostgreSQL Foundation — raw/staging/analytics schemas and repeatable `COPY` loaders for the approved core tables)** once you review and approve Phase 1.
