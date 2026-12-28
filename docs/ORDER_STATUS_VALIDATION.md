# FoodPulse — Independent Order Status & Lifecycle Validation (Phase 0 Final Review)

**Verification Basis:** Independent full-table scan of `orders.csv` (`1,000,000` rows), `order_status_history.csv` (`6,550,136` rows), `payments.csv` (`1,000,000` rows), and `deliveries.csv` (`550,245` rows).

---

## 1. Distinct Order Status Counts (Verified)

The PostgreSQL ENUM `order_status` defines **9** possible states (`pending`, `confirmed`, `in_prep`, `ready`, `served`, `out_for_delivery`, `delivered`, `completed`, `cancelled`). In actual `orders.csv`, only **5** states appear as current statuses (`pending`, `confirmed`, `served`, and `delivered` have `0` current rows in `orders.csv` because they appear only as intermediate stages in `order_status_history.csv`):

| `orders.status` | Total Orders | Share (%) | Delivery Orders | Dine-In Orders | `completed_at` Populated | Linked `payments.status` | Linked `deliveries.status` |
|---|---:|---:|---:|---:|---:|---|---|
| **`completed`** | **999,950** | **99.9950%** | 550,233 | 449,717 | **999,950 (100%)** | `paid` (999,950) | `delivered` (550,233) / N/A dine-in |
| `out_for_delivery` | 18 | 0.0018% | 12 | **6** *(anomaly)* | 0 (0%) | `pending` (18) | `on_way` (12) / NULL for 6 dine-in |
| `in_prep` | 11 | 0.0011% | 7 | 4 | 0 (0%) | `pending` (11) | NULL (0 delivery rows) |
| `ready` | 11 | 0.0011% | 5 | 6 | 0 (0%) | `pending` (11) | NULL (0 delivery rows) |
| `cancelled` | 10 | 0.0010% | 7 | 3 | 0 (0%) | `refunded` (10) | NULL (0 delivery rows) |
| `pending` / `confirmed` / `served` / `delivered` | 0 | 0.0000% | 0 | 0 | 0 | — | — |
| **Total** | **1,000,000** | **100.0000%** | **550,264** | **449,736** | **999,950** | `paid` 999,950 · `pending` 40 · `refunded` 10 | `delivered` 550,233 · `on_way` 12 |

---

## 2. Verification of `999,950` Completed Orders & Mutual Exclusivity

1. **Is `999,950` completed orders correct? YES — 100% independently confirmed.**
   - Every single one of the `999,950` orders with `orders.status = 'completed'` **simultaneously** satisfies:
     - `orders.completed_at IS NOT NULL` (`999,950 / 999,950`),
     - `payments.status = 'paid'` AND `payments.paid_at IS NOT NULL` (`999,950 / 999,950`),
     - `deliveries.status = 'delivered'` for all delivery orders (`550,233 / 550,233`),
     - `orders.cancellation_reason IS NULL` (`999,950 / 999,950`).
   - Conversely, **zero** of the `50` non-completed orders have `completed_at` populated or `payments.status = 'paid'`.
2. **Are current order states mutually exclusive? YES.**
   - `orders.status` is a single non-null ENUM column per order (`1,000,000` rows, `0` nulls, `0` duplicate PKs), partitioning orders cleanly into three mutually exclusive operational buckets:
     - **Completed & Paid:** `999,950` (`status = 'completed'`, `payments.status = 'paid'`)
     - **In-Flight / Processing (Unpaid):** `40` (`in_prep` `11` + `ready` `11` + `out_for_delivery` `18`, all `payments.status = 'pending'`)
     - **Cancelled & Refunded:** `10` (`status = 'cancelled'`, `payments.status = 'refunded'`, all with `cancellation_reason = 'Customer requested cancellation via app'`)

---

## 3. Why Are the Remaining 50 Orders Not Completed?

Independent inspection of timestamps reveals the exact synthetic root cause:
- **Every single one of the 50 non-completed orders** (`orders.id` `999,951` through `1,000,000`) was placed during the **final 13 minutes** of the entire 162-day dataset:
  - Earliest non-completed `placed_at`: `2026-06-21 07:47:02`
  - Latest non-completed `placed_at`: `2026-06-21 07:59:51`
- Every order with `orders.id <= 999,950` (`2026-01-11 08:00:00` through `2026-06-21 07:47:xx`) is `100.00%` `completed`.
- **Implication:** The 50 non-completed orders (including all 10 cancellations and all 10 refunds) are purely a **simulated end-of-extract snapshot tail** covering the last 13 minutes of data generation, not an ongoing historical cancellation/abandonment rate across the 5.3-month window.

---

## 4. Agreement Between `orders.status` and `order_status_history`

We scanned all **6,550,136** rows of `order_status_history.csv`, ordering each order's event trail by `(created_at, id)` to compare the terminal history status against `orders.status`:

| Comparison Metric | Count | Share (%) |
|---|---:|---:|
| Orders with ≥1 history event | `1,000,000` | `100.0000%` (`0` missing) |
| **`orders.status == latest(order_status_history.status)` (Exact Agreement)** | **`999,994`** | **`99.9994%`** |
| **Disagreement (`orders.status != latest(order_status_history.status)`)** | **`6`** | **`0.0006%`** |

### Exact Root Cause of the 6 Disagreements (Verified)
All **6** mismatched orders are the **exact same 6 `dine_in` orders** flagged earlier for carrying the invalid `orders.status = 'out_for_delivery'` (`orders.id`: `999960`, `999963`, `999971`, `999981`, `999983`, `999997`, all placed `2026-06-21 07:49–07:58`):
- On `orders.csv`: `order_type = 'dine_in'`, `status = 'out_for_delivery'`, `completed_at = NULL`, `payments.status = 'pending'`, no `deliveries` row.
- On `order_status_history.csv`: Each has all **6** standard dine-in lifecycle events (`pending → confirmed → in_prep → ready → served → completed`), making `latest(order_status_history.status) = 'completed'`.
- **Observed Event Counts by Channel & Status:**
  - `delivery` `completed` (`550,233`): exact **7** events (`pending → confirmed → in_prep → ready → out_for_delivery → delivered → completed`)
  - `dine_in` `completed` (`449,717`): exact **6** events (`pending → confirmed → in_prep → ready → served → completed`)
  - `delivery` `out_for_delivery` (`12`): exact **5** events (`pending → confirmed → in_prep → ready → out_for_delivery`)
  - `ready` (`11`): exact **4** events (`pending → confirmed → in_prep → ready`)
  - `in_prep` (`11`): exact **3** events (`pending → confirmed → in_prep`)
  - `cancelled` (`10`): exact **3** events (`pending → confirmed → cancelled`)
  - `dine_in` `out_for_delivery` (**6 anomalies**): **6** events ending in `completed` (generator bug).

### Authoritative Decision for Downstream Phases
- **Use `orders.status = 'completed'` (reconciled 1:1 with `orders.completed_at IS NOT NULL` and `payments.status = 'paid'`) as the single source of truth for Completed Orders (`999,950`).**
- **Do NOT derive completed-order counts from `order_status_history`**, which would overcount completed orders by `6` (`999,956` vs `999,950`) due to the 6 unpaid `dine_in` anomaly rows.
- Flag those `6` rows in `staging.orders` via `dq_invalid_channel_status = TRUE` without deleting raw records.
