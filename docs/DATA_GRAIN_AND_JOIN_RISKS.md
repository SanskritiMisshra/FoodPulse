# FoodPulse — Data Granularity & Double-Counting Risk Analysis (Phase 0.9)

**Empirical Evidence Source:** `reports/phase_0/exports/deep_audit_metrics.json`, `reports/phase_0/tables/key_validation_summary.csv`, `reports/phase_0/relationship_validation.csv`

---

## 1. Verified Grain of Every Transactional & Event Table

Every transactional table in the Juice Corner source database was empirically tested for primary-key uniqueness (`0` duplicates, `0` nulls across all 44 tables) and child-to-parent cardinality.

| Source Table | Row Count | Verified Grain | Business / Natural Key | Relationship to `orders` | Measures Safely Aggregatable at This Grain |
|---|---:|---|---|---|---|
| `orders` | 1,000,000 | **One row per order** | `order_number` (PK: `id`) | Root (`1`) | `subtotal`, `discount_amount`, `coupon_discount`, `delivery_fee`, `tax`, `total_amount`, `loyalty_earned`, `loyalty_used`, order count |
| `order_items` | 2,498,660 | **One row per product line within an order** | `(order_id, product_id)` / PK `id` | `N:1` (avg **2.499** items/order) | `quantity`, `quantity * unit_price` (gross item sales), `discount`, `subtotal` |
| `order_status_history` | 6,550,136 | **One row per order status transition event** | PK `id` (seq: `order_id, created_at`) | `N:1` (avg **6.550** events/order) | Event count, stage-transition duration (derived via `LEAD`) — **NOT monetary totals** |
| `payments` | 1,000,000 | **One row per payment transaction / attempt** | PK `id` (`transaction_id` nullable/deg.) | Schema allows `N:1`; observed `1:1` (`max=1`) | `amount`, payment counts by `method`/`status` — **design as `N:1` anyway for safety** |
| `refunds` | 10 | **One row per refund request/event** | PK `id` | `N:1` to `orders` and `payments` (observed `1:1` on 10 rows) | `amount`, refund count |
| `deliveries` | 550,245 | **One row per delivery dispatch** | `order_id` (`UNIQUE`, PK `id`) | `0..1 : 1` (delivery orders only) | Delivery count by status/agent/zone *(note: durations are hardcoded constants)* |
| `delivery_tracking` | 1,650,735 | **One row per GPS ping per delivery** | PK `id` (`delivery_id, recorded_at`) | `N:1` to `deliveries` (exact **3.00** pings/delivery) | Ping count only — **NEVER join directly to `orders` or `deliveries` financial sums** |
| `coupon_redemptions` | 386,527 | **One row per coupon redemption event** | PK `id` | Schema allows `N:1`; observed `1:1` on coupon orders | `discount_amount`, redemption count |
| `reviews` | 748,743 | **One row per customer product review** | PK `id` | `N:1` (**163,314 orders** have >1 review!) | `rating` (`AVG`, distribution), review count |
| `support_tickets` | 3,000 | **One row per support ticket** | `ticket_number` (PK `id`) | `order_id` is **100% NULL** (unlinked) | Ticket counts by status/priority |
| `loyalty_transactions` | 5,000 | **One row per loyalty ledger transaction** | PK `id` | `order_id` is **100% NULL** (unlinked) | `points` by `type` (cannot roll up to orders) |
| `stock_movements` | 46 | **One row per inventory adjustment/receipt** | PK `id` | Unlinked (`0` order references) | `quantity` by `type` (within same unit only; sparse) |
| `purchase_orders` | 15 | **One row per supplier PO header** | `po_number` (PK `id`) | None (procurement grain) | `total_amount` (PO spend) |
| `purchase_order_items` | 47 | **One row per ingredient line on a PO** | PK `id` | `N:1` to `purchase_orders` (avg 3.13 lines/PO) | `quantity`, `subtotal` |

---

## 2. Empirical Double-Counting Demonstration (Measured on Actual Data)

To prove the real financial impact of mixing grains, our audit framework executed naive joins against the actual `1,000,000` rows in `orders.csv` (`true SUM(orders.total_amount) = 1,147,618,023.60 BDT`).

| Naive Analytical Mistake | Observed Row Multiplier | True `SUM(orders.total_amount)` (BDT) | Naive Inflated Sum (BDT) | Overstatement |
|---|---:|---:|---:|---:|
| **1. Joining `orders` × `order_items` and summing `orders.total_amount`** | **2.995×** (weighted by order value; 2.499× rows) | `1,147,618,023.60` | `3,437,661,043.54` | **+199.5% (+2.29B BDT error)** |
| **2. Joining `orders` × `order_status_history` and summing `orders.total_amount`** | **6.562×** (avg 6.55 events/order) | `1,147,618,023.60` | `7,530,874,287.14` | **+556.2% (+6.38B BDT error)** |
| **3. Joining `orders` × `reviews` and summing `orders.total_amount`** | **>1.0× on 163,314 multi-review orders** (plus drops 251k+ unreviewed orders on `INNER JOIN`) | `1,147,618,023.60` | Distorted (both drops & duplicates) | **Both under-counts & over-counts** |
| **4. Joining `orders` × `deliveries` × `delivery_tracking`** | **3.00×** on delivery orders (550,245 → 1,650,735 rows) | Delivery subset | **3.00× delivery revenue** | **+200.0% error on delivery subset** |
| **5. Joining `orders` × `payments` (schema-level trap)** | **1.000×** currently (`max=1` observed), but DDL allows `1:N` retries | `1,147,618,023.60` | `1,147,618,023.60` (currently) | **Silent future risk if retries occur** |
| **6. Subtracting `orders.discount_amount` from `orders.subtotal`** | N/A (intra-table semantic trap) | `1,147,618,023.60` | Understates by `52,376,310.00` | **-4.56% (-52.38M BDT error)** |

### Additional Grain Traps Investigated
1. **Counting `order_status_history` rows as orders:** `COUNT(*)` returns `6,550,136` instead of `1,000,000` (`6.55×` overcount). Even filtering `status='completed'` works only if each order enters `completed` at most once (verified: `999,956` `completed` events vs `999,950` orders currently in `status='completed'` — **6 orders entered `completed` in status history but have a different final status in `orders`**, proving `order_status_history` cannot replace `orders.status` for completed-order counts!).
2. **Counting `payments` rows as completed orders:** `payments` contains `1,000,000` rows, including `40` `pending` and `10` `refunded` rows. Counting all payments overstates completed paid orders by `50` today and would overcount heavily in any dataset with failed payment retries.
3. **Joining `purchase_orders` × `purchase_order_items`:** Summing `purchase_orders.total_amount` at the PO-item grain multiplies PO spend by ~`3.13×`.
4. **Joining `order_items` × `product_ingredients`:** Each product has ~2.7 recipe ingredients (`54 / 20`). Joining `order_items` directly to `product_ingredients` multiplies `order_items.subtotal` by ~2.7×.
5. **Joining `products` × `product_promotions`:** Some products map to multiple promotions (`13` links across `20` products); joining `order_items` to `product_promotions` duplicates item sales for multi-promo items.

---

## 3. Safe Aggregation & Modeling Rules (Mandatory for Phases 2–5)

1. **Separate Fact Tables by Grain:** Maintain `fact_order`, `fact_order_item`, `fact_payment`, `fact_delivery`, `fact_review`, and (optional Phase 2) `fact_order_status_history` as **independent star-schema fact tables** connected ONLY through conformed dimensions (`dim_date`, `dim_branch`, `dim_customer`, `dim_product`), never by joining two fact tables directly in Power BI visuals.
2. **Pre-Aggregate Before Cross-Grain SQL Joins:** Whenever a SQL query needs both order-level and child-level attributes (e.g., attaching total refunded amount or item count to an order), aggregate the child table inside a CTE (`GROUP BY order_id`) *before* joining to `fact_order`.
3. **Never Store Order-Level Money in `fact_order_item`:** Store only `quantity`, `unit_price`, `item_discount`, `gross_item_sales (= quantity * unit_price)`, and `line_subtotal` in `fact_order_item`. Order-level `coupon_discount`, `delivery_fee`, `tax`, and `total_amount` belong strictly in `fact_order`.
4. **Prevent Discount Double-Subtraction:** Document and enforce the verified algebraic identity:
   - `gross_item_sales = SUM(order_items.quantity * order_items.unit_price)` (`1,141,384,850.00` BDT)
   - `item_discount = SUM(order_items.discount) = SUM(orders.discount_amount)` (`52,376,310.00` BDT)
   - `order_subtotal = SUM(order_items.subtotal) = SUM(orders.subtotal)` (`1,089,008,540.00` BDT) — **already net of `discount_amount`**
   - `net_food_revenue = orders.subtotal - orders.coupon_discount`
   - `total_billed_amount = orders.subtotal - orders.coupon_discount + orders.delivery_fee + orders.tax` (`= orders.total_amount`, 100.000% verified on all 1,000,000 rows).
5. **Validate Post-Join Totals in Every Pipeline Test:** Every SQL view and Power BI measure must reconcile `COUNT(DISTINCT order_id)` and `SUM(total_amount)` back to `staging.orders` with `0.00` variance.
