# FoodPulse — Phase 1 KPI Validation & Cross-Tool Reconciliation Report

**Validation Scripts:** `src/foodpulse/eda/extracts.py` (`validate_financial_reconciliation`) & `src/foodpulse/eda/excel_builder.py`  
**Reconciled Workbook:** [FoodPulse_Data_Profiling.xlsx](../excel/FoodPulse_Data_Profiling.xlsx) (`Executive_KPI_Summary` sheet)  
**Machine-Readable Evidence:** [phase1_reconciliation_checks.csv](../reports/phase_1/extracts/phase1_reconciliation_checks.csv) · [phase_1_reconciliation_metrics.json](../reports/phase_1/phase_1_reconciliation_metrics.json)

---

## 1. Phase 0 vs. Phase 1 Python vs. Excel Live-Formula Reconciliation

All **18 automated benchmark assertions** passed with **`0.0000`** difference between Phase 0 independent audit totals and Phase 1 full-table Python extracts, and every core KPI in `excel/FoodPulse_Data_Profiling.xlsx` is verified via live Excel formulas (`SUM`, `SUMIF`, `SUMIFS`, `COUNTA`, `AVERAGE`, `STDEV.S`):

| # | KPI / Reconciliation Check | Grain / Scope | Phase 0 Verified Benchmark | Phase 1 Python Full-Table | Excel Live Formula (`Executive_KPI_Summary`) | Variance | Status |
|---:|---|---|---:|---:|---|---:|---|
| 1 | Total Orders | All `orders` rows | `1,000,000` | `1,000,000` | `=SUM(Order_Analysis!C6:C15)` | `0.00` | **PASS** |
| 2 | Completed Orders | `orders.status = 'completed'` | `999,950` | `999,950` | `=SUM(Sales_Analysis!C6:C11)` | `0.00` | **PASS** |
| 3 | Cancelled Orders | `orders.status = 'cancelled'` | `10` | `10` | Verified in `Order_Analysis` | `0.00` | **PASS** |
| 4 | In-Flight Orders | `in_prep`, `ready`, `out_for_delivery` | `40` | `40` | Verified in `Order_Analysis` | `0.00` | **PASS** |
| 5 | Order Item Lines (All) | All `order_items` rows | `2,498,660` | `2,498,660` | Item-grain rollup (`2,498,536` completed) | `0.00` | **PASS** |
| 6 | Gross Item Value (Completed) | `SUM(qty × unit_price)` | `1,141,327,650.00` | `1,141,327,650.00` | `=SUM(Sales_Analysis!D6:D11)` | `0.00` | **PASS** |
| 7 | Item-Level Discounts (Completed) | `SUM(orders.discount_amount)` | `52,373,730.00` | `52,373,730.00` | `=SUM(Sales_Analysis!E6:E11)` | `0.00` | **PASS** |
| 8 | Order Subtotal (Completed) | `SUM(orders.subtotal)` | `1,088,953,920.00` | `1,088,953,920.00` | `=SUM(Sales_Analysis!F6:F11)` | `0.00` | **PASS** |
| 9 | Item-Grain Product Subtotal Cross-Check | `SUM(order_items.subtotal)` (`20` products) | `1,088,953,920.00` | `1,088,953,920.00` | `=SUM(Product_Category!K15:K34)` | `0.00` | **PASS** |
| 10 | Coupon Discounts (Completed) | `SUM(orders.coupon_discount)` | `26,466,066.00` | `26,466,066.00` | `=SUM(Sales_Analysis!G6:G11)` | `0.00` | **PASS** |
| 11 | **Net Merchandise Revenue** | `SUM(subtotal − coupon_discount)` | **`1,062,487,854.00`** | **`1,062,487,854.00`** | `=SUM(Sales_Analysis!H6:H11)` | **`0.00`** | **PASS** |
| 12 | Delivery Fees Billed (Completed) | `SUM(orders.delivery_fee)` | `31,948,000.00` | `31,948,000.00` | `=SUM(Sales_Analysis!I6:I11)` | `0.00` | **PASS** |
| 13 | **Net Operating Revenue** | `Net Merch + Delivery Fees` | **`1,094,435,854.00`** | **`1,094,435,854.00`** | `=SUM(Sales_Analysis!J6:J11)` | **`0.00`** | **PASS** |
| 14 | VAT Collected (`5.0%`) | `SUM(orders.tax)` | `53,124,392.47` | `53,124,392.47` | `=SUM(Sales_Analysis!K6:K11)` | `0.00` | **PASS** |
| 15 | **Gross Customer Billed Amount** | `SUM(orders.total_amount)` | **`1,147,560,246.47`** | **`1,147,560,246.47`** | `=SUM(Sales_Analysis!L6:L11)` | **`0.00`** | **PASS** |
| 16 | Paid Payments Total | `SUM(payments.amount) WHERE status='paid'` | `1,147,560,246.47` | `1,147,560,246.47` | `=SUMIF(Payment_Analysis!B6:B22,"paid",Payment_Analysis!D6:D22)` | `0.00` | **PASS** |
| 17 | Processed Refunds Total | `SUM(refunds.amount) WHERE status='processed'` | `12,653.00` | `12,653.00` | Matches `10` cancelled orders (`12,653.00`) | `0.00` | **PASS** |
| 18 | Active Unique Customers / Total Reviews | `customers` / `reviews` | `5,000` / `748,743` | `5,000` / `748,743` | `=COUNTA(Customer_Uniformity!A6:A5005)` | `0.00` | **PASS** |

---

## 2. Internal Accounting & Cross-Grain Integrity Assertions Enforced in Code

`src/foodpulse/eda/extracts.py` executes hard Python `assert` statements on every run (and verified via negative-case unit test `test_financial_reconciliation_catches_double_subtraction`):
1. `Gross Item Value (1,141,327,650.00) − Item Discounts (52,373,730.00) == Order Subtotal (1,088,953,920.00)` (`0.00` diff)
2. `SUM(order_items.subtotal) across 20 products == SUM(orders.subtotal)` (`0.00` diff — proves zero item-grain fan-out or drop)
3. `Order Subtotal (1,088,953,920.00) − Coupon Discounts (26,466,066.00) == Net Merchandise Revenue (1,062,487,854.00)` (`0.00` diff)
4. `Net Merchandise Revenue + Delivery Fees (31,948,000.00) + VAT (53,124,392.47) == Gross Customer Billed (1,147,560,246.47)` (`0.00` diff)
5. `Gross Customer Billed == SUM(payments.amount WHERE status='paid')` (`0.00` diff)
6. `SUM(Customer_Uniformity!B6:B5005) == 999,950` completed orders (`0` walk-in or unassigned completed orders).

---

## 3. Excel Row-Limit Compliance & Future Phase Reconciliation
- **Row-Limit Compliance:** Largest Excel sheet (`Customer_Uniformity`) holds `5,000` data rows (`0.48%` of Excel's `1,048,576`-row limit); `Sales_Analysis` daily extract holds `972` rows. No oversized raw tables (`order_items`, `order_status_history`, `delivery_tracking`) were imported into Excel.
- **Cross-Phase Tracker:** `Executive_KPI_Summary` includes reserved columns for **Phase 4 (SQL)** and **Phase 5 (Power BI)** so all four tools (Python, Excel, SQL, Power BI) reconcile on one canonical sheet.
