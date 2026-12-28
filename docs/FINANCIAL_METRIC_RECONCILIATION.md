# FoodPulse — Independent Financial Metric Reconciliation (Phase 0 Final Review)

**Verification Basis:** Independent direct calculation on immutable raw CSVs (`orders.csv`, `order_items.csv`, `payments.csv`, `refunds.csv`, `coupon_redemptions.csv`, `delivery_zones.csv`, `customer_addresses.csv`, `settings.csv`).  
**Currency:** Bangladeshi Taka (**BDT `৳`** per `settings.csv`, `currency_symbol = ৳`, `tax_percentage = 5.0%`).  
**Dataset Caveat:** Simulated operational dataset (**Juice Corner BD**); totals do not represent real-world restaurant financials.

---

## 1. Exact Source Field Definitions (Verified Against Actual Data)

| Table.Column | Exact Verified Business Meaning | Verified Relationship / Domain Rule |
|---|---|---|
| `order_items.quantity` | Units of a product on an order line (`> 0` on 100% of `2,498,660` rows) | Multiplies `unit_price` to form Gross Item Value |
| `order_items.unit_price` | Catalog unit price frozen at order time (matches `products.price` on 100% of rows) | Non-negative (`0` negative rows) |
| `order_items.discount` | Item-level discount deducted on that order line | `order_items.subtotal = (quantity × unit_price) − discount` (**2,498,660 / 2,498,660 exact**) |
| `order_items.subtotal` | Post-item-discount line merchandise value | Sums to `orders.subtotal` (**1,000,000 / 1,000,000 exact**) |
| `orders.discount_amount` | Total item-level discounts on the order (`= SUM(order_items.discount)`) | **Already deducted from `orders.subtotal`** (**1,000,000 / 1,000,000 exact**) |
| `orders.subtotal` | Post-item-discount, pre-coupon merchandise value (`= SUM(order_items.subtotal)`) | Equals `Gross Item Value − orders.discount_amount` (**1,000,000 / 1,000,000 exact**) |
| `orders.coupon_discount` | Order-level coupon discount (`= SUM(coupon_redemptions.discount_amount)`) | **Separate, non-overlapping** from `orders.discount_amount`; deducted *after* `orders.subtotal` (**1,000,000 / 1,000,000 exact**) |
| `orders.delivery_fee` | Delivery charge billed to the customer (`0.00` for all `449,736` dine-in orders; strictly `50.00` [`106,602` rows] or `60.00` [`443,662` rows] for all `550,264` delivery orders) | **Note:** Matches `delivery_zones.delivery_fee` (`50–100 BDT`) on only `212,033 / 550,264` (`38.53%`) delivery orders; always use `orders.delivery_fee` (not `delivery_zones.delivery_fee`) for billed fee reporting |
| `orders.tax` | 5.0% government VAT applied to post-coupon merchandise value `(orders.subtotal − orders.coupon_discount)` | `999,540 / 1,000,000` exact match to `round((subtotal - coupon_discount) * 0.05, 2)`; `1,000,000 / 1,000,000` within `0.01 BDT` (460 half-cent rounding differences) |
| `orders.total_amount` | Final customer-billed checkout amount including delivery fee and VAT | `orders.subtotal − orders.coupon_discount + orders.delivery_fee + orders.tax` (**1,000,000 / 1,000,000 exact, max diff = `0.0000`**) |
| `orders.loyalty_used` | Loyalty points redeemed on order | **`0` across all 1,000,000 rows** (never affects `total_amount`) |
| `payments.amount` | Transaction amount linked 1:1 to `orders.id` | Equals `orders.total_amount` on **1,000,000 / 1,000,000** rows |
| `refunds.amount` | Processed refund amount linked 1:1 to cancelled orders & refunded payments (`10` rows total) | Equals `orders.total_amount` and `payments.amount` on **10 / 10** refunded orders |

### Verification: Are `orders.discount_amount` and `orders.coupon_discount` Separate or Overlapping?
**Verified Finding: They are 100% separate, non-overlapping discount layers.**
- `orders.discount_amount` is the sum of **item-level** discounts (`order_items.discount`), already baked into `orders.subtotal`.
- `orders.coupon_discount` is the **order-level** coupon discount (`coupon_redemptions.discount_amount`), applied on top of `orders.subtotal`.
- Across all `1,000,000` orders:
  - **Both** item discount and coupon discount > 0: **287,801** orders (`28.78%`)
  - **Only** item discount > 0: **448,431** orders (`44.84%`)
  - **Only** coupon discount > 0: **98,726** orders (`9.87%`)
  - **Neither** discount > 0: **165,042** orders (`16.50%`)
- **Total Combined Customer Discounts** = `orders.discount_amount + orders.coupon_discount`.
- **Mandatory Guardrail:** Never compute `orders.subtotal - orders.discount_amount`; doing so double-subtracts `52,376,310.00 BDT` (`4.56%` of total billed value).

---

## 2. Canonical Financial Metric Definitions (Non-Interchangeable Terms)

FoodPulse enforces strict separation between financial terms. Never use **Gross Item Value**, **Net Merchandise Revenue**, **Net Operating Revenue**, and **Gross Customer Billed Amount** interchangeably:

| Canonical Metric Name | Grain | Exact Formula | Aggregation Scope / Filters | Treatment of Cancelled Orders, Refunds, Tax & Delivery Fees | Status |
|---|---|---|---|---|---|
| **Gross Item Value (Pre-Discount Merchandise Sales)** | `fact_order_item` | `SUM(quantity * unit_price)` | `orders.status = 'completed'` | Excludes cancelled & in-flight orders; excludes tax & delivery fee; before item & coupon discounts | **Fully supported** |
| **Total Discounts** | `fact_order` | `SUM(discount_amount + coupon_discount)` | `orders.status = 'completed'` | Splits into Item Discounts (`discount_amount`) + Coupon Discounts (`coupon_discount`) | **Fully supported** |
| **Net Merchandise Revenue (Excl. Delivery Fee & VAT)** | `fact_order` | `SUM(subtotal - coupon_discount)` | `orders.status = 'completed'` | Excludes cancelled (`10`) & in-flight (`40`) orders; excludes pass-through VAT (`tax`) and `delivery_fee`; net of all discounts; `0` refunds exist on completed orders | **Fully supported** |
| **Net Operating Revenue (Incl. Delivery Fee, Excl. VAT)** | `fact_order` | `SUM(subtotal - coupon_discount + delivery_fee)` | `orders.status = 'completed'` | Same as Net Merchandise Revenue plus `delivery_fee`; excludes pass-through VAT (`tax`) | **Fully supported** |
| **Gross Customer Billed Amount (Completed Checkout Total)** | `fact_order` | `SUM(total_amount)` | `orders.status = 'completed'` | Includes `delivery_fee` and `tax`; excludes cancelled (`10`) & in-flight (`40`) orders; reconciles `100.00%` to `SUM(payments.amount) WHERE status = 'paid'` | **Fully supported** |
| **Net Collected Cash (Payments Less Processed Refunds)** | `fact_payment` | `SUM(CASE WHEN status='paid' THEN amount ELSE 0 END)` *(note: refunded orders have `status='refunded'`, not `'paid'`)* | All `payments` rows | Equals Completed Checkout Total (`1,147,560,246.47 BDT`) because all `10` refunded orders (`12,653.00 BDT`) already have `payments.status = 'refunded'` (never subtract refunds a second time from `paid` payments!) | **Fully supported** |
| **AOV (Average Order Value — Billed / Net Merchandise)** | `fact_order` | `Gross Customer Billed Amount / COUNT(DISTINCT completed order_id)` (or Net Merchandise variant, always labeled) | `orders.status = 'completed'` | Must explicitly state whether billed (`1,147.62 BDT`) or net merchandise (`1,062.54 BDT`) | **Fully supported** |
| **Gross Margin / Contribution Profit / Net Profit** | N/A | Requires reliable COGS, rider payout cost, and operating expenses | N/A | `ingredients.cost_per_unit` exists for 20 ingredients, but `stock_movements` has 0 order outflows and no rider/overhead cost tables exist | **Unsupported** |

### Explicit Policy on Cancelled Orders, Refunds, Taxes, and Delivery Fees
- **Cancelled orders (`10` rows, `12,653.00 BDT`):** Excluded from all recognized revenue KPIs (`orders.status = 'completed'`). Every cancelled order (`10/10`) has `payments.status = 'refunded'` and a matching `refunds` row (`status = 'processed'`, `refunds.amount = orders.total_amount`).
- **In-flight orders (`40` rows, `45,124.13 BDT`):** Orders in `in_prep` (`11`), `ready` (`11`), or `out_for_delivery` (`18`) all have `payments.status = 'pending'` and `completed_at IS NULL`. Excluded from recognized revenue (reported separately as Pending/In-Flight Pipeline Value if needed).
- **Refunds (`10` rows, `12,653.00 BDT`):** Because `0` completed orders have a refund and all `10` refunds map 1:1 to `cancelled` orders whose `payments.status = 'refunded'`, filtering revenue to `orders.status = 'completed'` (or `payments.status = 'paid'`) **already excludes 100% of refunded value**. Never subtract `SUM(refunds.amount)` a second time from completed-order revenue.
- **Taxes (`5.0%` VAT):** Pass-through government tax; excluded from **Net Merchandise Revenue** and **Net Operating Revenue**, included only in **Gross Customer Billed Amount** (and reported separately as **VAT Collected**).
- **Delivery fees:** Excluded from **Net Merchandise Revenue**, included in **Net Operating Revenue** and **Gross Customer Billed Amount**, and tracked separately as **Delivery Fee Revenue**.

---

## 3. Six Anonymized Row-Level Arithmetic Examples (Verified Directly from Raw CSVs)

All examples below were extracted verbatim from `orders.csv`, `order_items.csv`, `payments.csv`, `coupon_redemptions.csv`, and `refunds.csv` with customer/order identifiers anonymized (`ORD-EX-01`..`ORD-EX-06`):

| Anon ID | Type & Status | Order Items (`qty × price − item_disc = line_sub`) | Gross Item Value | `discount_amount` | `subtotal` | `coupon_discount` | Net Merchandise (`sub − coupon`) | `delivery_fee` | `tax` (5% of Net Merch) | `total_amount` | Payment & Refund Reconciliation |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **`ORD-EX-01`** | `delivery` / `completed` | Item A: `3×150 − 0 = 450`; Item B: `1×200 − 20 = 180` | `650.00` | `20.00` | `630.00` | `50.00` (`FREEDEL`) | `580.00` | `60.00` | `29.00` (`580×0.05`) | **`669.00`** (`580+60+29`) | Paid `669.00` (`rocket`); CouponRedemp `50.00`; Refund `0.00` |
| **`ORD-EX-02`** | `dine_in` / `completed` | Item A: `1×280 − 30 = 250`; Item B: `1×300 − 20 = 280`; Item C: `1×250 − 20 = 230` | `830.00` | `70.00` | `760.00` | `0.00` | `760.00` | `0.00` | `38.00` (`760×0.05`) | **`798.00`** (`760+0+38`) | Paid `798.00` (`rocket`); CouponRedemp `0.00`; Refund `0.00` |
| **`ORD-EX-03`** | `delivery` / `completed` | Item A: `3×250 − 0 = 750`; Item B: `1×220 − 0 = 220`; Item C: `3×150 − 0 = 450` | `1,420.00` | `0.00` | `1,420.00` | `0.00` | `1,420.00` | `60.00` | `71.00` (`1420×0.05`) | **`1,551.00`** (`1420+60+71`) | Paid `1,551.00` (`bkash`); CouponRedemp `0.00`; Refund `0.00` |
| **`ORD-EX-04`** | `dine_in` / `completed` | Item A: `2×150 − 0 = 300`; Item B: `1×250 − 0 = 250` | `550.00` | `0.00` | `550.00` | `70.00` (`SMOOTHIE15`) | `480.00` | `0.00` | `24.00` (`480×0.05`) | **`504.00`** (`480+0+24`) | Paid `504.00` (`rocket`); CouponRedemp `70.00`; Refund `0.00` |
| **`ORD-EX-05`** | `dine_in` / **`cancelled`** | Item A: `3×300 − 90 = 810` | `900.00` | `90.00` | `810.00` | `50.00` (`FREEDEL`) | `760.00` | `0.00` | `38.00` (`760×0.05`) | **`798.00`** (`760+0+38`) | Payment `refunded` `798.00` (`nagad`); Refund `processed` **`798.00`** *(Note: `FREEDEL` coupon applied on a dine-in order)* |
| **`ORD-EX-06`** | `delivery` / **`out_for_delivery`** | Item A: `2×250 − 40 = 460`; Item B: `1×320 − 30 = 290` | `820.00` | `70.00` | `750.00` | `0.00` | `750.00` | `60.00` | `37.50` (`750×0.05`) | **`847.50`** (`750+60+37.50`) | Payment `pending` `847.50` (`card`); Refund `0.00` (excluded from recognized revenue) |

---

## 4. Aggregate Reconciliation Results (All 1,000,000 Orders — BDT `৳`)

| Reconciliation Scope | Orders | Gross Item Value | Item Discounts (`discount_amount`) | Order Subtotal (`subtotal`) | Coupon Discounts (`coupon_discount`) | Net Merchandise Revenue | Delivery Fees (`delivery_fee`) | VAT Collected (`tax`) | Gross Customer Billed (`total_amount`) | Matching Payments (`payments.amount`) | Processed Refunds (`refunds.amount`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Completed / Recognized (`status='completed'`)** | **999,950** | **1,141,327,650.00** | **52,373,730.00** | **1,088,953,920.00** | **26,466,066.00** | **1,062,487,854.00** | **31,948,000.00** | **53,124,392.47** | **1,147,560,246.47** | **1,147,560,246.47** (`paid`) | **0.00** |
| In-Flight / Pending (`in_prep`, `ready`, `out_for_delivery`) | 40 | 44,540.00 | 1,950.00 | 42,590.00 | 957.50 | 41,632.50 | 1,410.00 | 2,081.63 | 45,124.13 | 45,124.13 (`pending`) | 0.00 |
| Cancelled & Refunded (`status='cancelled'`) | 10 | 12,660.00 | 630.00 | 12,030.00 | 370.00 | 11,660.00 | 410.00 | 583.00 | 12,653.00 | 12,653.00 (`refunded`) | 12,653.00 |
| **Grand Total (All Orders)** | **1,000,000** | **1,141,384,850.00** | **52,376,310.00** | **1,089,008,540.00** | **26,467,393.50** | **1,062,541,146.50** | **31,949,820.00** | **53,127,057.10** | **1,147,618,023.60** | **1,147,618,023.60** | **12,653.00** |

### Explanation of All Observed Minor Differences
1. **Tax 1-Cent Rounding (`460` of `1,000,000` rows, `0.046%`):** `orders.tax` equals `round((subtotal - coupon_discount) * 0.05, 2)` within `0.01 BDT` on `100%` of rows (`max diff = 0.01 BDT`). The `460` 1-cent differences reflect standard `round-half-up` vs IEEE `round-half-to-even` on `.xx5` tax amounts (aggregate residual across 1M orders is only `-0.23 BDT` on `53.13M BDT` of VAT).
2. **`orders.delivery_fee` vs. `delivery_zones.delivery_fee` (`338,231` delivery orders differ):** `orders.delivery_fee` takes only `50.00` (`106,602` rows) or `60.00` (`443,662` rows) instead of zone fees up to `100.00 BDT`. Always measure actual delivery fee revenue from `orders.delivery_fee`, not `delivery_zones.delivery_fee`.
3. **Promo/Coupon Business Rule Edge Cases:** As seen in `ORD-EX-05`, coupon `FREEDEL` can appear on `dine_in` orders (`delivery_fee = 0`), and redemptions exceed `coupons.usage_limit`. Financial totals remain 100% internally reconciled despite lax coupon eligibility enforcement in the simulator.
4. **Zero Unexplained Variance:** Across all `1,000,000` orders, `2,498,660` order items, `1,000,000` payments, `386,527` coupon redemptions, and `10` refunds, every financial cross-table reconciliation passes with **`0.0000` variance**.
