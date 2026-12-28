# FoodPulse — PostgreSQL to Power BI DAX Source Mapping

This document establishes 1:1 analytical lineage between PostgreSQL `analytics.*` objects (Phase 4) and every Power BI DAX measure and dashboard visual (Phase 5).

---

## 1. Measure-to-PostgreSQL Authoritative Mapping

| Power BI Measure | Primary Star-Schema Table & Column | Equivalent PostgreSQL BI View (`analytics.*`) | Grain |
|---|---|---|---|
| `Completed Orders` | `fact_order[is_completed]` | `vw_executive_kpi_summary.completed_orders` | Order |
| `Total Orders (All)` | `fact_order[order_id]` | `vw_executive_kpi_summary.total_orders_all` | Order |
| `In-Flight Orders` | `fact_order[is_in_flight]` | `vw_executive_kpi_summary.in_flight_orders` | Order |
| `Cancelled Orders` | `fact_order[is_cancelled]` | `vw_executive_kpi_summary.cancelled_orders` | Order |
| `Gross Item Value` | `fact_order[gross_item_value_bdt]` | `vw_executive_kpi_summary.completed_gross_item_value_bdt` | Order |
| `Item Discounts` | `fact_order[item_discount_bdt]` | `vw_executive_kpi_summary.completed_item_discounts_bdt` | Order |
| `Order Subtotal` | `fact_order[subtotal_bdt]` | `vw_executive_kpi_summary.completed_subtotal_bdt` | Order |
| `Coupon Discounts` | `fact_order[coupon_discount_bdt]` | `vw_executive_kpi_summary.completed_coupon_discounts_bdt` | Order |
| `Net Merchandise Revenue` | `fact_order[net_merchandise_revenue_bdt]` | `vw_executive_kpi_summary.completed_net_merchandise_revenue_bdt` | Order |
| `Delivery Fees` | `fact_order[delivery_fee_bdt]` | `vw_executive_kpi_summary.completed_delivery_fees_bdt` | Order |
| `Net Operating Revenue` | `fact_order[net_operating_revenue_bdt]` | `vw_executive_kpi_summary.completed_net_operating_revenue_bdt` | Order |
| `VAT` | `fact_order[stored_vat_bdt]` | `vw_executive_kpi_summary.completed_stored_vat_bdt` | Order |
| `Gross Customer Billed` | `fact_order[gross_customer_billed_bdt]` | `vw_executive_kpi_summary.completed_gross_customer_billed_bdt` | Order |
| `All-Orders Gross Billed` | `fact_order[gross_customer_billed_bdt]` | `vw_executive_kpi_summary.all_orders_gross_billed_bdt` | Order |
| `Average Order Value` | `fact_order` (`Net Merch / Completed`) | `vw_executive_kpi_summary.completed_aov_net_merchandise_bdt` | Order |
| `MoM Net Merchandise Growth %` | `fact_order` + `dim_date[is_complete_order_month]` | `vw_monthly_revenue.mom_net_merchandise_growth_pct` | Month |
| `Avg Daily Net Merchandise Revenue` | `fact_order` / distinct `placed_date_key` | `vw_monthly_revenue.avg_daily_net_merchandise_bdt` | Day/Month |
| `Units Sold` | `fact_order_item[quantity]` | `vw_product_category_performance.completed_units_sold` | Order Item |
| `Product Gross Item Value` | `fact_order_item[gross_item_value_bdt]` | `vw_product_category_performance.completed_gross_item_value_bdt` | Order Item |
| `Product Item Discounts` | `fact_order_item[item_discount_bdt]` | `vw_product_category_performance.completed_item_discounts_bdt` | Order Item |
| `Product Line Subtotal` | `fact_order_item[line_subtotal_bdt]` | `vw_product_category_performance.completed_line_subtotal_bdt` | Order Item |
| `Average Selling Price` | `fact_order_item` (`Line Subtotal / Units`) | Derived from `vw_product_category_performance` | Order Item |
| `Product Revenue Rank` | `dim_product[product_name]` + `Product Line Subtotal` | `DENSE_RANK() OVER (ORDER BY completed_line_subtotal_bdt DESC)` | Product |
| `Payment Amount` | `fact_payment[payment_amount_bdt]` | `vw_payment_method_analysis.payment_amount_bdt` | Payment |
| `Paid Payment Amount` | `fact_payment[payment_amount_bdt]` (`is_paid`) | `vw_executive_kpi_summary.paid_payments_bdt` | Payment |
| `Pending Payment Amount` | `fact_payment[payment_amount_bdt]` (`is_pending`) | `vw_executive_kpi_summary.pending_payments_bdt` | Payment |
| `Refunded Payment Amount` | `fact_payment[payment_amount_bdt]` (`is_refunded`) | `vw_executive_kpi_summary.refunded_payments_bdt` | Payment |
| `Refund Amount` | `fact_payment[processed_refund_amount_bdt]` | `vw_executive_kpi_summary.processed_refunds_bdt` | Payment |
| `Coupon Redemptions (Completed)` | `fact_order` (`coupon_sk <> -1`) | `vw_coupon_discount_analysis.completed_redemptions` | Order |
| `FREEDEL Dine-In Leakage (BDT)` | `fact_order[dq_dine_in_freedel_coupon]` | `vw_coupon_discount_analysis` (`coupon_code='FREEDEL' AND order_type='dine_in'`) | Order |
| `Review Count` | `fact_review[is_completed_order_review]` | `vw_executive_kpi_summary.completed_order_reviews` | Review |
| `Average Review Rating` | `fact_review[rating]` (`is_completed_order_review`) | `vw_executive_kpi_summary.avg_completed_order_rating` | Review |
| `Five/Four/Three-Star Reviews` | `fact_review[rating]` (`5`/`4`/`3`) | `vw_review_analysis.rating_5/4/3_star_count` | Review |
| `Low-Star Reviews (1-2 Star)` | `fact_review[rating] IN {1, 2}` | `vw_review_analysis.rating_1_star_count + rating_2_star_count` (`0`) | Review |

---

## 2. Dashboard Page-to-View Reconciliation Map

| Dashboard Page | Primary Validation View(s) in PostgreSQL | Key Reconciliation Assertions |
|---|---|---|
| **1. Executive Overview** | `vw_executive_kpi_summary`, `vw_monthly_revenue`, `vw_branch_performance`, `vw_order_volume_and_status` | Exact `999,950` completed orders, `৳1,062,487,854.00` net merch, `1,000,000` all-orders breakdown |
| **2. Sales & Revenue Analytics** | `vw_daily_revenue`, `vw_monthly_revenue`, `vw_branch_performance` | 5-step waterfall sums to exact `৳1,147,560,246.47`; guarded MoM `BLANK` on Jan/Feb/Jun |
| **3. Product & Category Analytics** | `vw_product_category_performance` | 20 products & 5 categories match exact `4,995,130` units & `৳1,088,953,920.00` line subtotal |
| **4. Branch Performance** | `vw_branch_performance` | Exact 3-branch split (`333,861` / `332,722` / `333,367` completed orders), zero multi-fact fan-out |
| **5. Payment & Coupon Analytics** | `vw_payment_method_analysis`, `vw_coupon_discount_analysis` | Exact `৳1,147,560,246.47` paid / `৳45,124.13` pending / `৳12,653.00` refunded; `FREEDEL` `delivery` vs `dine_in` split |
| **6. Customer Feedback** | `vw_review_analysis`, `vw_branch_performance` | Exact `748,710` completed reviews, `33` non-completed flagged, `0` 1–2★ reviews, avg `4.3334` |
| **7–8. Drill-Through Pages** | `vw_branch_performance`, `vw_product_category_performance`, `vw_review_analysis` | Branch & product detail slices reconcile identically via conformed dimensions |
