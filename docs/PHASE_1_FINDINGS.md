# FoodPulse — Phase 1 Business Findings & Analytical Insights

**Analysis Basis:** Full-table Python EDA (`src/foodpulse/eda/extracts.py`), executed notebook ([01_business_eda.ipynb](../notebooks/01_business_eda.ipynb)), 8 visual charts (`reports/phase_1/figures/`), and reconciled Excel workbook ([FoodPulse_Data_Profiling.xlsx](../excel/FoodPulse_Data_Profiling.xlsx)).  
**Dataset Disclaimer:** Simulated operational dataset (**Juice Corner BD**, currency: BDT `৳`, window: `2026-01-11` to `2026-06-21`). Observational patterns do **not** imply causation and do not represent real-world restaurant market performance.

---

## Finding 1 — Order Trends, Partial-Month Artifacts & Flat 24-Hour Demand

- **Business Question:** How do order volume and Net Merchandise Revenue change across months, days, days of week, and hours of day?
- **Metric Definition:** Completed Orders (`COUNT(DISTINCT id) WHERE status='completed'`), Daily-Normalized Run Rate (`Net Merchandise Revenue / active_days`), and Complete-Month MoM Growth (`(Rev_t − Rev_{t-1}) / Rev_{t-1}` across `Feb–May 2026` only).
- **Calculation Logic (SQL / Python):** `orders` filtered to `status = 'completed'`, grouped by `year_month`, `order_date`, `day_of_week`, and `EXTRACT(HOUR FROM placed_at)`.
- **Supporting Evidence ([01_daily_monthly_revenue_trend.png](../reports/phase_1/figures/01_daily_monthly_revenue_trend.png), [02_hourly_dow_demand_heatmap.png](../reports/phase_1/figures/02_hourly_dow_demand_heatmap.png)):**
  - Across **4 complete calendar months**, raw monthly Net Merchandise Revenue fluctuates purely with calendar length: Feb (`28d`: `184.45M BDT`, `173,600` orders), Mar (`31d`: `204.93M BDT`, `+11.10%` MoM), Apr (`30d`: `198.10M BDT`, `-3.33%` MoM), May (`31d`: `203.88M BDT`, `+2.92%` MoM).
  - Once normalized per active day, demand is **remarkably stationary**: Feb `6,200.0/day` (`6.59M BDT/day`), Mar `6,215.9/day` (`6.61M BDT/day`, `+0.35%`), Apr `6,217.5/day` (`6.60M BDT/day`, `-0.11%`), May `6,195.4/day` (`6.58M BDT/day`, `-0.40%`).
  - Jan (`128,830` orders) and Jun (`126,247` orders) span only **21 days each**; treating them as full months would create false `-30%` cliff drops.
  - **Hourly & Day-of-Week Finding:** Orders occur across **all 24 hours (`0:00`–`23:59`)** with nearly flat volume (`41,298` at 09:00 to `42,208` at 17:00 — `<2.2%` spread) and flat weekday distribution (`142,461` Sun to `143,371` Fri — `<0.7%` spread), contradicting `operating_hours.csv`.
- **Business Interpretation:** Under-the-hood demand is synthetically stationary across dates, weekdays, and hours; apparent monthly jumps (`+11.1%` in March) are calendar-day effects (`31` vs `28` days), not demand surges.
- **Limitations:** Only 162 days (`<1` year) and timezone-naive timestamps; YoY, seasonality, and staffing-peak optimization are not supported.
- **Potential Business Action:** Always present **daily-averaged run rates** alongside monthly totals and enforce `is_complete_order_month = TRUE` filters on MoM KPI cards in PostgreSQL views and Power BI.

---

## Finding 2 — Canonical Financial Bridge (Gross Item Value to Gross Customer Billed)

- **Business Question:** How do item discounts, coupon discounts, delivery fees, and VAT bridge Gross Item Value to final collected customer payments?
- **Metric Definition:** Non-interchangeable canonical definitions from [FINANCIAL_METRIC_RECONCILIATION.md](FINANCIAL_METRIC_RECONCILIATION.md).
- **Calculation Logic:** Completed-order grain (`999,950` rows) reconciled 1:1 against item-grain `order_items` (`2,498,536` completed lines) and `payments` (`status='paid'`).
- **Supporting Evidence ([03_revenue_waterfall_discounts.png](../reports/phase_1/figures/03_revenue_waterfall_discounts.png)):**
  - **Gross Item Value:** `1,141,327,650.00 BDT` (`100.0%`)
  - **Less Item-Level Discounts (`discount_amount`):** `-52,373,730.00 BDT` (`-4.59%`) → **Order Subtotal:** `1,088,953,920.00 BDT`
  - **Less Coupon Discounts (`coupon_discount`):** `-26,466,066.00 BDT` (`-2.32%`) → **Net Merchandise Revenue:** **`1,062,487,854.00 BDT`** (AOV `1,062.54 BDT`)
  - **Plus Delivery Fees (`delivery_fee`):** `+31,948,000.00 BDT` → **Net Operating Revenue:** **`1,094,435,854.00 BDT`**
  - **Plus VAT Tax (`5.0%`):** `+53,124,392.47 BDT` → **Gross Customer Billed Amount:** **`1,147,560,246.47 BDT`** (AOV `1,147.62 BDT`)
  - **Total Combined Discounts:** `78,839,796.00 BDT` (`6.91%` of Gross Item Value; item discounts are `2.0×` larger than coupon discounts).
- **Business Interpretation:** Every single taka reconciles across orders, items, and paid payments with `0.00` variance. Item-level catalog discounts (`4.59%`) erode roughly twice as much gross merchandise value as coupon campaigns (`2.32%`).
- **Limitations:** No unit COGS, rider payout, or branch OPEX tables exist; Gross Margin / Net Profit cannot be calculated.
- **Potential Business Action:** Enforce distinct semantic measures (`Net Merchandise Revenue`, `Net Operating Revenue`, `Gross Customer Billed`) in Phase 4 SQL and Phase 5 DAX so VAT (`53.12M BDT`) and item discounts (`52.37M BDT`) are never misclassified.

---

## Finding 3 — Discount Stacking & Selection Bias vs. Coupon Cost Concentration

- **Business Question:** How are item discounts and coupons distributed across orders, and which coupon codes drive the highest discount cost?
- **Metric Definition:** Non-overlapping 4-tier discount matrix (`Both`, `Item Only`, `Coupon Only`, `No Discount`) and Coupon Cost (`SUM(orders.coupon_discount) GROUP BY coupon_id`).
- **Calculation Logic:** Order grain (`status='completed'`), joined to `coupons` for code metadata only (excluding stale `coupons.used_count`).
- **Supporting Evidence ([06_coupon_discount_analysis.png](../reports/phase_1/figures/06_coupon_discount_analysis.png)):**
  - `83.50%` of completed orders receive at least one discount: **Item Only** `44.84%` (`448,410`), **Both Item + Coupon** `28.78%` (`287,784`), **Coupon Only** `9.87%` (`98,724`), **No Discount** `16.50%` (`165,032`).
  - **Critical Observational Warning (Selection Bias):** Orders with item discounts show a much larger average gross basket (`1,265–1,308 BDT`) than `No Discount` orders (`725 BDT`). This is **NOT causal promotional lift** — it is a **mechanical selection artifact**: `9` of `20` menu items (including the most expensive items at `280–320 BDT`) carry automatic item discounts, so larger multi-item baskets have a mathematically higher probability of containing ≥1 discounted product.
  - All `6` coupon codes have nearly identical redemption volumes (`64,096`–`64,776` redemptions each), yet **`VIP100` (`6.41M BDT`, `100 BDT/use`)** and **`JUICE20` (`6.17M BDT`, `95.64 BDT/use`)** generate **`47.5%`** (`12.58M` of `26.47M BDT`) of total coupon cost.
  - Governance gap: `FREEDEL` was redeemed on **`28,994` `dine_in` orders** (`45.0%` of its usage, `1.45M BDT` given away on orders with `0` delivery fee), and all 5 capped coupons exceeded `usage_limit` (`100–500`) by >100×.
- **Business Interpretation:** Coupon cost concentration is driven by per-order discount depth (`VIP100`/`JUICE20`), and checkout validation failed to enforce channel eligibility (`FREEDEL` on dine-in) and global redemption caps.
- **Limitations:** Observational data cannot estimate incremental sales lift or ROI of promotions.
- **Potential Business Action:** In a production POS, enforce server-side coupon eligibility (`order_type='delivery'` for `FREEDEL`), atomic `usage_limit` enforcement, and review `VIP100`/`JUICE20` margin impact before running experiments.

---

## Finding 4 — Branch & Channel Performance (Statistical Parity Across Branches)

- **Business Question:** Which branches and order channels (`delivery` vs. `dine_in`) lead in order volume, revenue, and AOV?
- **Metric Definition:** Completed Orders, Net Merchandise Revenue, Gross Billed Amount, and AOV by `branch_name` and `order_type`.
- **Calculation Logic:** Order grain (`status='completed'`), plus Chi-Square test on branch order counts and One-Way ANOVA on branch Net Merchandise order values.
- **Supporting Evidence ([04_branch_channel_performance.png](../reports/phase_1/figures/04_branch_channel_performance.png)):**
  - **Branch Totals:** Dhanmondi (`333,861` orders, `354.79M BDT` Net Merch, `33.39%`), Banani (`332,722`, `353.89M BDT`, `33.31%`), Gulshan (`333,367`, `353.81M BDT`, `33.30%`).
  - **Statistical Tests:** Branch order volume Chi-Square $\chi^2 = 1.9575$ (`p = 0.3758`) and Net Merchandise AOV ANOVA $F = 1.3245$ (`p = 0.2659`) confirm **no statistically significant performance difference across the 3 branches**.
  - **Channel Mix:** Delivery accounts for **`55.03%`** of completed orders (`550,233`) and **`55.02%`** of Net Merchandise Revenue (`584.13M BDT`), while Dine-In accounts for **`44.97%`** (`449,717` orders, `478.36M BDT`).
  - **Channel AOV Distinction:** Net Merchandise AOV is virtually identical between channels (`delivery`: `1,061.60 BDT` vs. `dine_in`: `1,063.69 BDT`), while **Gross Billed AOV** is **`+56.0 BDT` higher for delivery** (`1,172.74` vs. `1,116.88 BDT`) solely due to `delivery_fee` (`58.06 BDT` avg).
- **Business Interpretation:** Do not over-interpret tiny `0.08%` branch rank differences as "Dhanmondi outperforming Gulshan"; statistical testing shows uniform branch parity. Delivery drives the majority of revenue (`55%`) and incremental fee income (`31.95M BDT`).
- **Limitations:** Single simulated brand with 3 branches; branch-level operating costs/seating capacity utilization are unavailable.
- **Potential Business Action:** Present branch parity transparently in BI dashboards and always compare channel AOV on **both** Net Merchandise and Gross Billed bases so delivery fees do not distort basket-size comparisons.

---

## Finding 5 — Menu, Category & Product Performance (Price-Driven Revenue Hierarchy)

- **Business Question:** Which categories and menu items drive the largest shares of units sold and net item sales?
- **Metric Definition:** `SUM(order_items.quantity)` and `SUM(order_items.subtotal)` at **strict item grain** (`fact_order_item`, `2,498,536` completed lines).
- **Calculation Logic:** Chunked aggregation of `order_items` filtered to `orders.status = 'completed'`, joined `N:1` to `products` and `categories` (never summing `orders.total_amount`).
- **Supporting Evidence ([05_category_product_pareto.png](../reports/phase_1/figures/05_category_product_pareto.png)):**
  - **Units Sold Uniformity:** All `5` categories (`4` products each) sell virtually identical volume (`996,290`–`1,000,561` units, **`19.95%`–`20.03%`** share each), and all `20` products sell `248,403`–`250,943` units each (`~5.0%` each).
  - **Revenue Concentration Driven Entirely by Price Tier:**
    - Top Categories by Net Item Subtotal: **Smoothies** (`257.50M BDT`, `23.65%`), **Healthy Snacks** (`254.89M BDT`, `23.41%`), **Milkshakes** (`216.72M BDT`, `19.90%`), **Mocktails** (`182.63M BDT`, `16.77%`), **Fresh Juices** (`177.22M BDT`, `16.27%`).
    - Top 3 Products: **Caesar Salad with Chicken** (`72.28M BDT`, `6.64%`, `320→290 BDT`), **Club Sandwich Deluxe** (`69.87M BDT`, `6.42%`, `300→280 BDT`), **Berry Blast Smoothie** (`67.46M BDT`, `6.19%`, `300→270 BDT`).
    - Bottom 3 Products: **Watermelon Cooler** (`37.59M BDT`, `3.45%`, `150 BDT`), **Pure Mango Splash** (`39.90M BDT`, `3.66%`, `180→160 BDT`), **Blue Lagoon Mocktail** (`39.97M BDT`, `3.67%`, `180→160 BDT`).
- **Business Interpretation:** Smoothies and Healthy Snacks generate **47.06%** (`512.38M BDT`) of net item sales despite equal unit volume, purely because their catalog price points (`200–320 BDT`) are significantly higher than Fresh Juices and Mocktails (`150–220 BDT`).
- **Limitations:** Order-level coupon discounts (`26.47M BDT`) are not allocated to individual items; product-level gross margins are unknown without COGS.
- **Potential Business Action:** Pair unit-volume and net-item-revenue views side by side in Power BI to separate price-tier effects from unit demand, and review discount necessity on top-grossing items (`Caesar Salad`, `Berry Blast Smoothie` carry `9.4%–10.0%` automatic item discounts).

---

## Finding 6 — Payment Method Distribution & Delivery Fee Mismatch Investigation

- **Business Question:** How are payments distributed across methods/statuses, and why does `orders.delivery_fee` differ from `delivery_zones.delivery_fee`?
- **Metric Definition:** Payment counts/amounts by `method` and `status`; Zone Fee Variance (`SUM(orders.delivery_fee) − SUM(delivery_zones.delivery_fee)` across `550,233` completed delivery orders).
- **Calculation Logic:** `payments` grouped by `(method, status)`; `orders (delivery, completed)` joined `N:1` via `customer_addresses.zone_id` to `delivery_zones`.
- **Supporting Evidence ([07_payment_method_and_delivery_fee.png](../reports/phase_1/figures/07_payment_method_and_delivery_fee.png)):**
  - **Payments:** `999,950` `paid` (`1,147.56M BDT`), `40` `pending` (`45.12k BDT`), `10` `refunded` (`12.65k BDT`), **`0` failed**. All `6` methods (`gateway` `16.71%`, `nagad` `16.70%`, `bkash` `16.66%`, `card` `16.65%`, `cash` `16.64%`, `rocket` `16.64%`) are statistically uniform ($\chi^2 = 2.4853$, `p = 0.7787`).
  - **Delivery Fee Mismatch Root Cause (Objective Investigation):** Every single completed delivery order follows the exact deterministic rule **`orders.delivery_fee = LEAST(delivery_zones.delivery_fee, 60.00 BDT)`**:
    - Zone 1 (`Dhanmondi / Mohammadpur`, tariff `50 BDT`): `106,598 / 106,598` (`100%`) billed `50 BDT` (`0 BDT` variance).
    - Zone 2 (`Gulshan / Banani`, tariff `60 BDT`): `105,429 / 105,429` (`100%`) billed `60 BDT` (`0 BDT` variance).
    - Zone 3 (`Mirpur / Shyamoli`, tariff `80 BDT`): `109,480 / 109,480` (`100%`) billed `60 BDT` (`-2,189,600 BDT` variance).
    - Zone 4 (`Uttara / Airport`, tariff `100 BDT`): `116,971 / 116,971` (`100%`) billed `60 BDT` (`-4,678,840 BDT` variance).
    - Zone 5 (`Motijheel / Old Dhaka`, tariff `70 BDT`): `111,755 / 111,755` (`100%`) billed `60 BDT` (`-1,117,550 BDT` variance).
    - **Total Variance:** `-7,985,990.00 BDT` (`31,948,000.00 BDT` billed vs. `39,933,990.00 BDT` implied by `delivery_zones`).
- **Business Interpretation:** Without assuming which table represents intended business policy, the data shows an exact `60 BDT` checkout cap on outer zones (Zones 3–5). Either a `60 BDT` promotional delivery cap was active while `delivery_zones` retained un-capped base rates, **or** checkout logic failed to apply outer-zone tariffs (`70–100 BDT`).
- **Limitations:** No pricing-policy changelog exists to prove whether `orders.delivery_fee` or `delivery_zones.delivery_fee` was the intended commercial rule.
- **Potential Business Action:** Use `orders.delivery_fee` (`31.95M BDT`) for financial reporting (since it reconciles 100% to `payments.amount`), and escalate the `7.99M BDT` outer-zone tariff discrepancy to business operations for policy sign-off.

---

## Finding 7 — Order Status Distribution, Reviews & Customer Uniformity

- **Business Question:** What do order statuses, customer ratings, and customer order frequency distributions reveal—and what limitations bound them?
- **Metric Definition:** Authoritative `orders.status` counts; product review ratings (`reviews`, excluding `33` non-completed-order reviews); anonymized customer order distribution (`N = 5,000`).
- **Supporting Evidence ([08_reviews_and_customer_uniformity.png](../reports/phase_1/figures/08_reviews_and_customer_uniformity.png)):**
  - **Order Statuses:** `999,950` (`99.995%`) `completed`, `40` (`0.004%`) in-flight (`18` `out_for_delivery` including `6` invalid `dine_in` rows, `11` `in_prep`, `11` `ready`), `10` (`0.001%`) `cancelled` — all `50` non-completed orders occur in the final 13 minutes (`2026-06-21 07:47–07:59`).
  - **Reviews (`748,743` total; `748,710` on completed orders):** Overall mean `4.3334`, with **`0` 1-star or 2-star reviews** (`5★`: `374,282` [`50.0%`], `4★`: `249,793` [`33.4%`], `3★`: `124,668` [`16.6%`], `100%` `is_approved = True`). Branch averages (`4.3322`–`4.3356`) and product averages (`4.3257`–`4.3436`) are completely flat across all entities.
  - **Customer Distribution (`5,000` anonymized customers):** Completed orders/customer `mean = 199.99`, `std = 13.87`, `CV = 6.93%`, Chi-Square $\chi^2 = 4807.96$ (`p = 0.9731`), `5,000/5,000` active in all `6` months and all `3` branches, plus `44,010` orders preceding `customers.created_at`.
- **Business Interpretation:** Review ratings are truncated to `3–5` stars with flat `~4.33` means across every branch and product, and customer order activity is statistically indistinguishable from pure uniform random assignment.
- **Limitations:** Cannot identify dissatisfied products/branches via ratings, and **cannot claim realistic repeat rate, churn, cohort retention, or customer LTV**.
- **Potential Business Action:** Retain descriptive rating counts and customer order histograms strictly with prominent data-limitation callouts; do not build customer churn ML or fake RFM marketing personas in later phases.
