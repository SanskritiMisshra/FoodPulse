# FoodPulse — Business Analytics & KPI Feasibility Analysis (Phase 0.8)

**Machine-Readable Matrix:** [kpi_feasibility_matrix.csv](../reports/phase_0/kpi_feasibility_matrix.csv)  
**Empirical Diagnostic Source:** [deep_audit_metrics.json](../reports/phase_0/exports/deep_audit_metrics.json)

---

## 1. Feasibility Overview (35 Evaluated KPIs Across 10 Domains)

| Feasibility Status | KPI Count | Summary |
|---|---:|---|
| **Fully supported** | **18** | Exact financial/transactional formulas verified with 0 reconciliation discrepancies. |
| **Supported with limitations** | **12** | Structurally computable, but bounded by short time span (162d), low exception variance, missing `resolved_at`, or simulated uniformity. |
| **Requires additional validation** | **1** | `Order Status Transition Durations` (`order_status_history` random 3–10 min intervals contradict `deliveries` 45.0 min durations). |
| **Unsupported** | **4** | `On-Time Delivery Rate (SLA)`, `Delivery Duration / Rider Speed & Delay Analytics`, `Promotional Lift / Causal ROI`, `Inventory Consumption Reconciled to Menu Sales`. |

---

## 2. Critical Financial Semantic Verification (Verified on All 1,000,000 Orders)

Before defining any revenue KPI, we tested exact algebraic equations across all `1,000,000` rows of `orders.csv`, `2,498,660` rows of `order_items.csv`, `1,000,000` rows of `payments.csv`, `386,527` rows of `coupon_redemptions.csv`, and `10` rows of `refunds.csv`.

### Verified Monetary Equations (100.000% Exact Agreement)
1. **Item Line Subtotal:** `order_items.subtotal = (order_items.quantity * order_items.unit_price) - order_items.discount` (`2,498,660 / 2,498,660` exact match, `0` mismatches).
2. **Order Subtotal:** `orders.subtotal = SUM(order_items.subtotal)` (`1,000,000 / 1,000,000` exact match, `0` mismatches).
   - **CRITICAL FINDING:** `orders.subtotal` is **ALREADY net of `orders.discount_amount`** (item-level discounts totaling `52,376,310.00 BDT`).
3. **Order Total Amount:** `orders.total_amount = orders.subtotal - orders.coupon_discount + orders.delivery_fee + orders.tax` (`1,000,000 / 1,000,000` exact match, `0` mismatches).
   - `orders.tax` equals **5.0% VAT** on `(orders.subtotal - orders.coupon_discount)` (matches `settings.tax_percentage = 5.0`).
   - `orders.loyalty_used` does **not** reduce `orders.total_amount` in this dataset (`loyalty_used = 0` or not deducted in Formula C).
4. **Payment Reconciliation:** `payments.amount = orders.total_amount` on **999,950 / 999,950** paid orders (`0` mismatches; `0` cancelled orders have a paid payment; `0` completed orders lack a paid payment).
5. **Coupon Reconciliation:** `orders.coupon_discount = SUM(coupon_redemptions.discount_amount)` on **1,000,000 / 1,000,000** orders (`0` mismatches).

### Verified Platform Financial Totals (BDT `৳`)

| Status Segment | Orders | Gross Item Sales (`qty × price`) | Item Discounts (`discount_amount`) | Order Subtotal (`subtotal`) | Coupon Discounts (`coupon_discount`) | Net Food Revenue (`subtotal - coupon`) | Delivery Fees (`delivery_fee`) | VAT Tax (`tax`, 5%) | Gross Billed Total (`total_amount`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`completed` (Eligible Revenue Base)** | **999,950** | **1,141,327,650.00** | **52,373,730.00** | **1,088,953,920.00** | **26,466,066.00** | **1,062,487,854.00** | **31,948,000.00** | **53,124,392.47** | **1,147,560,246.47** |
| `out_for_delivery` (in-flight) | 18 | 20,130.00 | 1,100.00 | 19,030.00 | 545.50 | 18,484.50 | 710.00 | 924.23 | 20,118.73 |
| `in_prep` (in-flight) | 11 | 12,930.00 | 370.00 | 12,560.00 | 312.00 | 12,248.00 | 420.00 | 612.40 | 13,280.40 |
| `ready` (in-flight) | 11 | 11,480.00 | 480.00 | 11,000.00 | 100.00 | 10,900.00 | 280.00 | 545.00 | 11,725.00 |
| `cancelled` (refunded = `12,653.00`) | 10 | 12,660.00 | 630.00 | 12,030.00 | 370.00 | 11,660.00 | 410.00 | 583.00 | 12,653.00 |
| **All Orders Combined** | **1,000,000** | **1,141,384,850.00** | **52,376,310.00** | **1,089,008,540.00** | **26,467,393.50** | **1,062,541,146.50** | **31,949,820.00** | **53,127,057.10** | **1,147,618,023.60** |

> **Recommended Official Revenue Definitions for FoodPulse:**
> - **Gross Customer Billed Revenue (GMV):** `SUM(orders.total_amount)` WHERE `orders.status = 'completed'` = **`1,147,560,246.47 BDT`** (note: all 10 cancelled orders match the 10 processed refunds of `12,653.00 BDT` exactly!).
> - **Net Merchandise / Food Revenue (excl. VAT & Delivery Fee):** `SUM(orders.subtotal - orders.coupon_discount)` WHERE `orders.status = 'completed'` = **`1,062,487,854.00 BDT`**.
> - **Net Revenue incl. Delivery Fee (excl. pass-through VAT):** `SUM(orders.subtotal - orders.coupon_discount + orders.delivery_fee)` WHERE `orders.status = 'completed'` = **`1,094,435,854.00 BDT`**.

---

## 3. Domain-by-Domain Feasibility Summary (A–J)

### A. Sales & Revenue Analytics — **Mostly Fully Supported**
- **Supported:** Total Orders, Gross Item Sales, Net Food Revenue, Gross Billed Revenue, AOV (`1,147.62 BDT` gross billed / `1,062.54 BDT` net food per completed order), Discounts, Tax, Delivery Fees, Revenue by Branch/Category/Product.
- **Limitations:** Monthly MoM growth is valid **only across Feb–May 2026** (Jan and Jun are 21-day partial months); Refund Amount has only `10` rows (`12,653 BDT`, all on `2026-06-21`).

### B. Order Analytics — **Supported with Specific Caveats**
- **Supported:** Order counts by status, channel (`55.03%` delivery / `44.97%` dine-in), branch, payment method, and date/hour (caveated as timezone-naive).
- **Limitations / Validation Needed:** `6` `dine_in` orders carry `status='out_for_delivery'` (flag in staging). Cancellation rate (`0.001%`, 10 orders) is too small for branch comparisons. `order_status_history` stage transitions (`3–10` min uniform) contradict `deliveries` durations (`45` min constant) and require explicit disclaimer before use.

### C. Branch Analytics — **Fully Supported (Single Brand, 3 Branches)**
- **Supported:** Volume, revenue, AOV, product mix, and review ratings (via `reviews.order_id -> orders.branch_id`) across Dhanmondi, Gulshan, and Banani branches.
- **Caveat:** No `restaurants` table exists (single brand). Simulated order counts are nearly identical across all 3 branches (`333,872` / `333,385` / `332,743`).

### D. Menu & Product Analytics — **Fully Supported**
- **Supported:** Units sold, gross/net item sales, category share across 5 categories / 20 products, and branch product mix strictly at `fact_order_item` grain.
- **Limitation:** No menu price-change history exists (`order_items.unit_price == products.price` on 100% of rows).

### E. Customer Analytics — **Supported with Strong Simulated-Data Caveats**
- **Supported structurally:** `5,000` stable customer IDs (`0%` walk-in nulls), order frequency, RFM scoring, and monthly retention across 5.3 months.
- **Critical Caveat:** **100.0% of customers (`5,000 / 5,000`) are repeat buyers** averaging **200 orders per customer** in 162 days (~1.23 orders/day/customer!). RFM/cohorts can be demonstrated methodologically, but results reflect synthetic uniform sampling rather than realistic churn curves.

### F. Delivery Analytics — **Volume Supported; Duration & SLA UNSUPPORTED**
- **Supported:** Delivery volume by zone (`5` zones), agent (`6` agents), branch, and status (`550,233` delivered, `12` on_way).
- **UNSUPPORTED:**
  - **Delivery Duration, Delay Bottlenecks, Rider Speed Ranking & Delivery-Time ML:** All `550,233` completed deliveries have **exact `45.0` min total duration** (`15.0` assign, `10.0` pickup, `20.0` transit; `0.0` variance).
  - **On-Time Delivery Rate (SLA):** No `promised_at` / `eta_at` column exists on `orders` or `deliveries`; `delivery_zones.estimated_minutes` (`30–50` min) is a static zone parameter, not an order-level SLA promise.

### G. Payment Analytics — **Supported (With Zero-Failure Caveat)**
- **Supported:** Payment volume, method mix (`6` methods, uniformly ~`16.67%` each), and exact 100% payment-to-order reconciliation.
- **Caveat:** `0` failed payments exist (`999,950` paid, `40` pending, `10` refunded), so payment failure rate is structurally `0.00%` and cannot support failure-diagnostics BI.

### H. Promotion & Coupon Analytics — **Usage Supported; Causal Lift UNSUPPORTED**
- **Supported:** Coupon redemption counts (`386,527` orders = `38.65%`), discount distributed (`26,467,393.50 BDT`), and associated order values using `coupon_redemptions`/`orders` (never `coupons.used_count`).
- **UNSUPPORTED:** Causal promotional lift / incremental ROI (no A/B test or counterfactual control).

### I. Inventory & Procurement Analytics — **Consumption Reconciliation UNSUPPORTED**
- **UNSUPPORTED:** Inventory consumption reconciled to menu sales (`stock_movements` has only `46` rows with `0` order outflows vs. `1,000,000` orders).
- **Severely Limited:** `ingredients.current_stock` is a static 20-row global snapshot; `purchase_orders` has only `15` rows (`47` line items). **Exclude Inventory & Procurement from Phase 1 core Power BI pages** (replace or mark as deferred/reference-only).

### J. Customer Experience Analytics — **Supported with Caveats**
- **Supported:** Product ratings (`748,743` reviews, mean `4.3334`, 3–5 stars only, 100% approved), branch-inferred ratings via `order_id`.
- **Limitations:** `0` one-star or two-star reviews exist; `33` reviews belong to non-completed/cancelled orders; `support_tickets` (`3,000` rows) have `100%` null `order_id` and no `resolved_at` timestamp.

Full 35-row specification (formulas, grains, filters, missing dependencies) is stored in [kpi_feasibility_matrix.csv](../reports/phase_0/kpi_feasibility_matrix.csv).
