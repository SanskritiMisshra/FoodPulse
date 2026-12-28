# FoodPulse — DAX Measure Dictionary

**Total Explicit DAX Measures:** `55` (all `45` core Phase 5 measures + `10` additive enterprise redesign measures, hosted in `_Measures` across 6 Display Folders).  
**Implicit Measures:** Disabled (`discourageImplicitMeasures = true`).  
**Currency Format:** BDT (`"৳"#,0.00;-"৳"#,0.00;"৳"0.00`).  
**Authoritative Scope:** Completed-order scope (`fact_order[is_completed] = TRUE()`, `fact_order_item[is_completed_order] = TRUE()`, `fact_review[is_completed_order_review] = TRUE()`) unless explicitly labeled `(All)`, `In-Flight`, `Cancelled`, `Pending`, or `Refunded`.

---

## 01 Executive KPIs (11 Measures)

| Measure | DAX Expression | Format | Verified Overall Value | Scope & Notes |
|---|---|---|---:|---|
| `Completed Orders` | `CALCULATE(COUNTROWS(fact_order), fact_order[is_completed] = TRUE())` | `#,0` | `999,950` | Authoritative `order_status = "completed"` |
| `Total Orders (All)` | `COUNTROWS(fact_order)` | `#,0` | `1,000,000` | All statuses (`completed` + `in-flight` + `cancelled`) |
| `In-Flight Orders` | `CALCULATE(COUNTROWS(fact_order), fact_order[is_in_flight] = TRUE())` | `#,0` | `40` | Non-terminal statuses (`in_prep`, `ready`, `out_for_delivery`) |
| `Cancelled Orders` | `CALCULATE(COUNTROWS(fact_order), fact_order[is_cancelled] = TRUE())` | `#,0` | `10` | Authoritative `order_status = "cancelled"` |
| `Order Completion Rate` | `DIVIDE([Completed Orders], [Total Orders (All)])` | `0.00%` | `99.9950%` | Share of orders completed |
| `Order Cancellation Rate` | `DIVIDE([Cancelled Orders], [Total Orders (All)])` | `0.0000%` | `0.0010%` | Share of orders cancelled |
| `Average Order Value` | `DIVIDE([Net Merchandise Revenue], [Completed Orders])` | `৳#,0.00` | `৳1,062.54` | Net merchandise AOV (exact `1062.5410`) |
| `Average Order Value (Gross Billed)` | `DIVIDE([Gross Customer Billed], [Completed Orders])` | `৳#,0.00` | `৳1,147.62` | Gross billed AOV incl. delivery fee & VAT (`1147.6176`) |
| `Units Sold` | `CALCULATE(SUM(fact_order_item[quantity]), fact_order_item[is_completed_order] = TRUE())` | `#,0` | `4,995,130` | Completed item units from `fact_order_item` |
| `Delivery Share %` | `DIVIDE(CALCULATE([Completed Orders], fact_order[order_type] = "delivery"), [Completed Orders])` | `0.00%` | `55.03%` | Share of completed orders delivered (`55.0261%`) |
| `Branch Revenue Share %` | `DIVIDE([Net Merchandise Revenue], CALCULATE([Net Merchandise Revenue], ALL(dim_branch)))` | `0.00%` | `100.00%` | Branch contribution share across all 3 branches |

---

## 02 Financial Pipeline (15 Measures)

| Measure | DAX Expression | Format | Verified Overall Value | Scope & Notes |
|---|---|---|---:|---|
| `Gross Item Value` | `CALCULATE(SUM(fact_order[gross_item_value_bdt]), fact_order[is_completed] = TRUE())` | `৳#,0.00` | `৳1,141,327,650.00` | Pre-discount gross menu value (completed) |
| `Item Discounts` | `CALCULATE(SUM(fact_order[item_discount_bdt]), fact_order[is_completed] = TRUE())` | `৳#,0.00` | `৳52,373,730.00` | Catalog item discounts (completed) |
| `Order Subtotal` | `CALCULATE(SUM(fact_order[subtotal_bdt]), fact_order[is_completed] = TRUE())` | `৳#,0.00` | `৳1,088,953,920.00` | `Gross Item Value - Item Discounts` |
| `Coupon Discounts` | `CALCULATE(SUM(fact_order[coupon_discount_bdt]), fact_order[is_completed] = TRUE())` | `৳#,0.00` | `৳26,466,066.00` | Order-level coupon discounts incl. `FREEDEL` ৳50 |
| `Net Merchandise Revenue` | `CALCULATE(SUM(fact_order[net_merchandise_revenue_bdt]), fact_order[is_completed] = TRUE())` | `৳#,0.00` | `৳1,062,487,854.00` | Primary net food/beverage KPI (`Subtotal - Coupon Discounts`) |
| `Delivery Fees` | `CALCULATE(SUM(fact_order[delivery_fee_bdt]), fact_order[is_completed] = TRUE())` | `৳#,0.00` | `৳31,948,000.00` | Collected delivery fees (capped at ৳60 in Zones 3–5) |
| `Net Operating Revenue` | `CALCULATE(SUM(fact_order[net_operating_revenue_bdt]), fact_order[is_completed] = TRUE())` | `৳#,0.00` | `৳1,094,435,854.00` | Pre-tax operating revenue (`Net Merchandise + Delivery Fees`) |
| `VAT` | `CALCULATE(SUM(fact_order[stored_vat_bdt]), fact_order[is_completed] = TRUE())` | `৳#,0.00` | `৳53,124,392.47` | **Authoritative stored 5% VAT** (verbatim; preserves 1,247 `-0.01` BDT banker-rounded rows) |
| `Gross Customer Billed` | `CALCULATE(SUM(fact_order[gross_customer_billed_bdt]), fact_order[is_completed] = TRUE())` | `৳#,0.00` | `৳1,147,560,246.47` | `Net Operating Revenue + VAT` (reconciles `0.00` BDT to `Paid Payment Amount`) |
| `All-Orders Gross Billed` | `SUM(fact_order[gross_customer_billed_bdt])` | `৳#,0.00` | `৳1,147,618,023.60` | All 1,000,000 orders incl. in-flight & cancelled |
| `All-Orders Item Discounts` | `SUM(fact_order[item_discount_bdt])` | `৳#,0.00` | `৳52,376,310.00` | All 1,000,000 orders |
| `All-Orders Coupon Discounts` | `SUM(fact_order[coupon_discount_bdt])` | `৳#,0.00` | `৳26,467,393.50` | All 1,000,000 orders |
| `Avg Daily Net Merchandise Revenue` | `DIVIDE([Net Merchandise Revenue], CALCULATE(DISTINCTCOUNT(fact_order[placed_date_key]), fact_order[is_completed] = TRUE()))` | `৳#,0.00` | `৳6,558,567.00` | Safe daily normalized metric across partial months (`162` active days) |
| `MoM Net Merchandise Growth %` | `VAR IsCurrComplete = HASONEVALUE(dim_date[year_month]) && MINX(dim_date, INT(dim_date[is_complete_order_month])) = 1 VAR PrevRev = CALCULATE([Net Merchandise Revenue], DATEADD(dim_date[full_date], -1, MONTH)) VAR IsPrevComplete = CALCULATE(MINX(dim_date, INT(dim_date[is_complete_order_month])), DATEADD(dim_date[full_date], -1, MONTH)) = 1 RETURN IF(IsCurrComplete && IsPrevComplete && NOT ISBLANK(PrevRev) && PrevRev > 0, DIVIDE([Net Merchandise Revenue] - PrevRev, PrevRev), BLANK())` | `0.00%` | `BLANK` (Overall) | Guarded: `BLANK` on Jan/Feb/Jun; exact `+11.10%` (Mar), `-3.33%` (Apr), `+2.92%` (May) |
| `Waterfall Component (BDT)` | `SWITCH(SELECTEDVALUE(_WaterfallStep[step_order]), 1, [Gross Item Value], 2, -[Item Discounts], 3, -[Coupon Discounts], 4, [Delivery Fees], 5, [VAT], [Gross Customer Billed])` | `৳#,0.00` | `৳1,147,560,246.47` | Exact non-double-counting bridge from Gross Item Value to Gross Customer Billed |

---

## 03 Product & Menu (10 Measures — Strict Item Grain)

| Measure | DAX Expression | Format | Verified Overall Value | Scope & Notes |
|---|---|---|---:|---|
| `Product Gross Item Value` | `CALCULATE(SUM(fact_order_item[gross_item_value_bdt]), fact_order_item[is_completed_order] = TRUE())` | `৳#,0.00` | `৳1,141,327,650.00` | Item-grain gross value; reconciles to order grain |
| `Product Item Discounts` | `CALCULATE(SUM(fact_order_item[item_discount_bdt]), fact_order_item[is_completed_order] = TRUE())` | `৳#,0.00` | `৳52,373,730.00` | Item-grain discounts; reconciles to order grain |
| `Product Line Subtotal` | `CALCULATE(SUM(fact_order_item[line_subtotal_bdt]), fact_order_item[is_completed_order] = TRUE())` | `৳#,0.00` | `৳1,088,953,920.00` | Authoritative item-grain net sales (order-level coupons never allocated to items) |
| `Product Order Lines` | `CALCULATE(COUNTROWS(fact_order_item), fact_order_item[is_completed_order] = TRUE())` | `#,0` | `2,498,536` | Completed order item lines |
| `Category Subtotal Share %` | `DIVIDE([Product Line Subtotal], CALCULATE([Product Line Subtotal], ALL(dim_product)))` | `0.00%` | `100.00%` | Share of total completed line subtotal |
| `Number of Products` | `CALCULATE(DISTINCTCOUNT(fact_order_item[product_sk]), fact_order_item[is_completed_order] = TRUE())` | `#,0` | `20` | Active products sold in filter context |
| `Number of Categories` | `COUNTROWS(FILTER(VALUES(dim_category[category_sk]), [Units Sold] > 0))` | `#,0` | `5` | Active menu categories in filter context |
| `Average Selling Price` | `DIVIDE([Product Line Subtotal], [Units Sold])` | `৳#,0.00` | `৳218.00` | Realized weighted average selling price per unit (`218.0031`) |
| `Category Unit Share %` | `DIVIDE([Units Sold], CALCULATE([Units Sold], ALL(dim_product)))` | `0.00%` | `100.00%` | Share of total completed units sold |
| `Product Revenue Rank` | `IF(HASONEVALUE(dim_product[product_name]), RANKX(ALLSELECTED(dim_product[product_name]), [Product Line Subtotal], , DESC, DENSE), BLANK())` | `#,0` | `1..20` | Dynamic dense rank per product (`1 = Caesar Salad with Chicken`) |

---

## 04 Payments & Refunds (7 Measures — Settlement Grain)

| Measure | DAX Expression | Format | Verified Overall Value | Scope & Notes |
|---|---|---|---:|---|
| `Payment Amount` | `SUM(fact_payment[payment_amount_bdt])` | `৳#,0.00` | `৳1,147,618,023.60` | Total payment volume (all statuses; distinct from revenue) |
| `Paid Payment Amount` | `CALCULATE(SUM(fact_payment[payment_amount_bdt]), fact_payment[is_paid] = TRUE())` | `৳#,0.00` | `৳1,147,560,246.47` | Settled paid payments; reconciles `0.00` BDT to Gross Customer Billed |
| `Pending Payment Amount` | `CALCULATE(SUM(fact_payment[payment_amount_bdt]), fact_payment[is_pending] = TRUE())` | `৳#,0.00` | `৳45,124.13` | `40` unpaid in-flight orders |
| `Refunded Payment Amount` | `CALCULATE(SUM(fact_payment[payment_amount_bdt]), fact_payment[is_refunded] = TRUE())` | `৳#,0.00` | `৳12,653.00` | `10` refunded cancelled orders (never subtracted from Paid) |
| `Refund Amount` | `SUM(fact_payment[processed_refund_amount_bdt])` | `৳#,0.00` | `৳12,653.00` | Pre-aggregated processed refunds from `stg_refunds` |
| `Payment Transactions` | `COUNTROWS(fact_payment)` | `#,0` | `1,000,000` | 1:1 payment transaction count (`0` failed attempts) |
| `Digital Payment Share %` | `DIVIDE(CALCULATE([Paid Payment Amount], dim_payment_method[is_digital_payment] = TRUE()), [Paid Payment Amount])` | `0.00%` | `83.35%` | Card + bKash/Nagad/Rocket + Gateway (`83.3542%`) |

---

## 05 Coupons & Discounts (4 Measures)

| Measure | DAX Expression | Format | Verified Overall Value | Scope & Notes |
|---|---|---|---:|---|
| `Coupon Redemptions (Completed)` | `CALCULATE([Completed Orders], dim_coupon[is_unknown_sentinel] = FALSE())` | `#,0` | `386,508` | Actual completed redemptions (replaces stale `coupons.used_count`) |
| `Coupon Redemptions (All)` | `CALCULATE([Total Orders (All)], dim_coupon[is_unknown_sentinel] = FALSE())` | `#,0` | `386,527` | All-status redemptions |
| `FREEDEL Dine-In Leakage (BDT)` | `CALCULATE([Coupon Discounts], fact_order[dq_dine_in_freedel_coupon] = TRUE())` | `৳#,0.00` | `৳1,449,700.00` | `28,994` completed `dine_in` orders receiving fixed ৳50 `FREEDEL` coupon discount (`৳0.00` delivery fee) |
| `Avg Coupon Discount` | `DIVIDE([Coupon Discounts], [Coupon Redemptions (Completed)])` | `৳#,0.00` | `৳68.47` | Exact `68.4748` BDT per completed coupon order |

---

## 06 Customer Feedback (8 Measures — Review Grain)

| Measure | DAX Expression | Format | Verified Overall Value | Scope & Notes |
|---|---|---|---:|---|
| `Review Count` | `CALCULATE(COUNTROWS(fact_review), fact_review[is_completed_order_review] = TRUE())` | `#,0` | `748,710` | Reviews linked to completed orders |
| `Review Count (All)` | `COUNTROWS(fact_review)` | `#,0` | `748,743` | All product reviews |
| `Non-Completed Order Reviews` | `CALCULATE(COUNTROWS(fact_review), fact_review[dq_non_completed_order_review] = TRUE())` | `#,0` | `33` | Flagged reviews on in-flight/cancelled orders |
| `Average Review Rating` | `CALCULATE(AVERAGE(fact_review[rating]), fact_review[is_completed_order_review] = TRUE())` | `0.0000` | `4.3334` | Simulated `3–5★` floor (`4.333397`) |
| `Low-Star Reviews (1-2 Star)` | `CALCULATE(COUNTROWS(fact_review), fact_review[rating] IN {1, 2}) + 0` | `#,0` | `0` | Explicit transparency counter proving 0 1–2★ reviews exist |
| `Five-Star Reviews` | `CALCULATE(COUNTROWS(fact_review), fact_review[is_completed_order_review] = TRUE(), fact_review[rating] = 5) + 0` | `#,0` | `374,273` | 50.0% of completed reviews |
| `Four-Star Reviews` | `CALCULATE(COUNTROWS(fact_review), fact_review[is_completed_order_review] = TRUE(), fact_review[rating] = 4) + 0` | `#,0` | `249,782` | 33.4% of completed reviews |
| `Three-Star Reviews` | `CALCULATE(COUNTROWS(fact_review), fact_review[is_completed_order_review] = TRUE(), fact_review[rating] = 3) + 0` | `#,0` | `124,655` | 16.6% of completed reviews |

---

## Explicitly Excluded / Prohibited Metrics
Per Phase 0–4 data audits, the following metrics are **strictly excluded** from the semantic model and verified absent by automated `pytest` tests (`tests/bi/test_phase5_bi.py`):
- Delivery duration, SLA on-time rate, fastest/slowest delivery, rider efficiency (constant synthetic 45-minute delivery duration).
- Customer churn, retention, cohort survival, repeat purchase rate, customer LTV, loyalty points redemption (artificially uniform ~200 orders/customer & stale `loyalty_balance`).
- City/restaurant market rankings, demand forecasting, or seasonality claims (single simulated brand, 162-day window).
