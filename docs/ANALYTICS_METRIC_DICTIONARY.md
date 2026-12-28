# FoodPulse — Analytics Metric Dictionary (`analytics` Schema & BI Views)

**Scope:** Official definitions, exact SQL formulas, grain rules, verified benchmark values, and explicit caveats for every financial, operational, and BI metric exposed by Phase 4.  
**Currency:** BDT (`৳`) · **Default Revenue Scope:** Completed orders (`fact_order.is_completed = TRUE`, `999,950` orders).

---

## 1. Canonical Financial Pipeline Metrics (9 Independent Fields — Exact `NUMERIC(12,2)`)

| # | Metric Name | Authoritative Source Column | Exact Formula / Scope | Verified Completed Value (`999,950` orders) | Accounting & Aggregation Rules |
|---:|---|---|---|---:|---|
| 1 | **Gross Item Value** | `fact_order.gross_item_value_bdt` / `fact_order_item.gross_item_value_bdt` | `SUM(quantity * unit_price_bdt)` where `is_completed = TRUE` | **`1,141,327,650.00`** | Pre-discount menu value before item discounts. Reconciles `0.00` BDT between `fact_order` and `fact_order_item`. |
| 2 | **Item Discounts** | `fact_order.item_discount_bdt` / `fact_order_item.item_discount_bdt` | `SUM(item_discount_bdt)` where `is_completed = TRUE` (`all = 52,376,310.00`) | **`52,373,730.00`** | **Already deducted** from Gross Item Value to form Subtotal. Never subtract a second time! |
| 3 | **Order Subtotal** | `fact_order.subtotal_bdt` / `fact_order_item.line_subtotal_bdt` | `Gross Item Value - Item Discounts` | **`1,088,953,920.00`** | Net item value before order-level coupon discounts. |
| 4 | **Coupon Discounts** | `fact_order.coupon_discount_bdt` | `SUM(coupon_discount_bdt)` where `is_completed = TRUE` (`all = 26,467,393.50`) | **`26,466,066.00`** | Order-level discount separate from item discounts. Includes `FREEDEL` (`50.00 BDT` fixed coupon discount). |
| 5 | **Net Merchandise Revenue** | `fact_order.net_merchandise_revenue_bdt` | `Subtotal - Coupon Discounts` | **`1,062,487,854.00`** | **Primary food/beverage net sales KPI** (excl. delivery fees & VAT). |
| 6 | **Delivery Fees** | `fact_order.delivery_fee_bdt` | `SUM(delivery_fee_bdt)` where `is_completed = TRUE` | **`31,948,000.00`** | Delivery charge collected (`<= 60.00 BDT` cap across Zones 3–5). Separate from `FREEDEL` coupon discounts. |
| 7 | **Net Operating Revenue** | `fact_order.net_operating_revenue_bdt` | `Net Merchandise Revenue + Delivery Fees` | **`1,094,435,854.00`** | Pre-tax total operating revenue (merchandise + delivery fees). |
| 8 | **Stored VAT (5%)** | `fact_order.stored_vat_bdt` | `SUM(stored_vat_bdt)` (verbatim `stg_orders.tax_bdt`) | **`53,124,392.47`** | **MUST use stored `stored_vat_bdt`.** Never compute `ROUND(net_merch * 0.05, 2)` (`1,247` rows use half-to-even banker's rounding `-0.01 BDT`). |
| 9 | **Gross Customer Billed** | `fact_order.gross_customer_billed_bdt` | `Net Operating Revenue + Stored VAT` (`all = 1,147,618,023.60`) | **`1,147,560,246.47`** | Exact total billed to customers; reconciles `0.00` BDT to `fact_payment` where `is_paid = TRUE`. |

---

## 2. Treatment of Non-Completed Orders, Cancellations, Pending Payments & Refunds

| Scope / Category | Order / Txn Count | Billed / Payment Amount (BDT) | Treatment Rule in Analytics Views |
|---|---:|---:|---|
| **Completed / Paid** | `999,950` | `1,147,560,246.47` | Default completed revenue scope (`is_completed = TRUE`; `is_paid = TRUE`). |
| **In-Flight / Pending** | `40` | `45,124.13` | Excluded from completed revenue; surfaced explicitly in `vw_executive_kpi_summary`, `vw_order_volume_and_status`, and `vw_payment_method_analysis`. Includes `6` `dine_in`+`out_for_delivery` anomalous orders (`dq_invalid_channel_status = TRUE`). |
| **Cancelled / Refunded** | `10` | `12,653.00` | Excluded from completed revenue; `refunded_payments_bdt = processed_refunds_bdt = 12,653.00`. **Never subtract refunds from `paid_payments_bdt`** (cancelled orders already carry `payment_status = 'refunded'`). |

---

## 3. BI-Ready Reporting View Dictionary (`9` Views in `analytics`)

| View | Documented Grain | Primary KPIs Exposed | Built-In Guardrails |
|---|---|---|---|
| `analytics.vw_executive_kpi_summary` | `1` overall row | All 9 financial fields, AOV (`1,062.54` net merch / `1,147.62` gross billed), completion (`99.9950%`) & cancellation (`0.0010%`) rates, paid/pending/refunded payments, avg completed-order rating (`4.3334`) | Pre-aggregated CTEs across `fact_order`, `fact_payment`, `fact_review` (zero fan-out). |
| `analytics.vw_daily_revenue` | `1` row / order date (`162` rows) | Daily completed orders (delivery vs dine-in), all 9 financial fields, daily AOV, `is_weekend`, `is_holiday`, `is_complete_order_month` | Role-playing `placed_date_key`. |
| `analytics.vw_monthly_revenue` | `1` row / month (`6` rows) | Monthly totals, `active_days`, `avg_daily_net_merchandise_bdt`, `is_complete_order_month`, `mom_net_merchandise_growth_pct` | **Sets MoM growth to `NULL`** when current or prior month is incomplete (`2026-01`, `2026-02`, `2026-06` = `NULL`; `2026-03` `+11.10%`, `2026-04` `-3.33%`, `2026-05` `+2.92%`). |
| `analytics.vw_order_volume_and_status` | `1` row / `order_type` × `order_status` (`10` rows) | Exact counts & shares of all `1,000,000` orders + `invalid_channel_status_count` (`6`) | Covers 100% of orders (completed + in-flight + cancelled). |
| `analytics.vw_product_category_performance` | `1` row / product (`20` rows) | Completed units, line items, orders with product, gross item value, item discounts, line subtotal, `% of category`, completed-order avg rating | Separate `fact_order_item` and `fact_review` CTEs (zero fan-out; never pulls order-level totals). |
| `analytics.vw_branch_performance` | `1` row / branch (`3` rows) | Completed orders, all 9 financial fields, branch share (`33.39%` Dhanmondi, `33.31%` Banani, `33.30%` Gulshan), AOV, delivery share, cancellation rate, avg rating | Separate `fact_order` and `fact_review` CTEs (zero fan-out). |
| `analytics.vw_payment_method_analysis` | `1` row / `method_code` × `payment_status` (`17` rows) | Txn count, payment amount, processed refund amount & count, `% of paid volume` | Preserves `cash`, `card`, `bkash`, `nagad`, `rocket`, `gateway` and digital grouping. |
| `analytics.vw_coupon_discount_analysis` | `1` row / `coupon_code` × `order_type` (`12` rows) | Actual redemptions, coupon discounts, avg discount, associated order subtotal, net merchandise revenue, delivery fees, `flagged_dine_in_freedel_orders` | Drops stale `coupons.used_count`; cleanly separates `FREEDEL` `delivery` (`1,773,150.00` completed disc + `2,059,650.00` delivery fees) vs `dine_in` (`1,449,700.00` completed disc + `0.00` delivery fees). |
| `analytics.vw_review_analysis` | `1` row / product × `is_completed_order_review` (`38` rows) | Review count, avg rating, 1★–5★ star counts, approved %, comment %, `dq_zero_low_star_synthetic_floor` | Separates `748,710` completed-order reviews from `33` non-completed-order reviews and surfaces `0` 1–2★ floor explicitly. |

---

## 4. Unsupported Metrics Explicitly Excluded from `analytics`

- **Delivery SLA / On-Time Delivery Rate / Rider Ranking:** Excluded (zero-variance synthetic `45.00`-min durations, `0` failures).
- **Customer Retention, Churn Rate, Cohort Curves, Customer LTV:** Excluded (synthetic uniform `~200` orders/customer, `44,010` orders before `customers.created_at`).
- **Loyalty Point Balances / Redemption Rate:** Excluded (stale `loyalty_balance` dropped; `loyalty_used = 0` on all 1M orders).
- **Coupon Usage-Cap Utilization (`used_count / usage_limit`):** Excluded (stale `used_count` dropped).
- **Inventory Consumption / Food Cost / Gross Margin %:** Excluded (sparse `46`-row `stock_movements`, `0` order outflows).
- **Causal Promotion Lift:** Excluded (descriptive discount metrics only; no experimental counterfactual).
