# FoodPulse — Temporal & Data Coverage Analysis (Phase 0.10)

**Machine-Readable Outputs:** [monthly_record_coverage.csv](../reports/phase_0/monthly_record_coverage.csv) · [daily_orders_coverage.csv](../reports/phase_0/exports/daily_orders_coverage.csv)  
**Generated Charts:**
- [monthly_records_by_table.png](../reports/phase_0/figures/monthly_records_by_table.png)
- [orders_by_date.png](../reports/phase_0/figures/orders_by_date.png)
- [missing_timestamps_by_table.png](../reports/phase_0/figures/missing_timestamps_by_table.png)
- [activity_gaps_and_coverage.png](../reports/phase_0/figures/activity_gaps_and_coverage.png)

---

## 1. Core Transactional Time Window (Verified Findings)

| Metric (`orders.placed_at`) | Verified Value |
|---|---|
| **Earliest Timestamp** | `2026-01-11` (`2026-01-11 00:00:...`) |
| **Latest Timestamp** | `2026-06-21` |
| **Total Calendar Span** | **162 calendar days** (~5.3 months) |
| **Distinct Active Days** | **162 / 162 days (100% continuous — 0 gap days)** |
| **Full Complete Calendar Months** | **4 full months** (`2026-02`, `2026-03`, `2026-04`, `2026-05`) |
| **Partial Boundary Months** | **2 partial months** (`2026-01`: 21 days; `2026-06`: 21 days) |
| **Daily Order Volume** | Min = `2,119`, Median = `6,211.0`, Mean = `6,172.8`, Max = `6,398` |
| **Invalid Timestamps (All 44 Tables)** | **0** |
| **Timezone-Aware Timestamps (All 44 Tables)** | **0** (100% timezone-naive strings; **do not assume UTC** without confirmation — Dhaka/BDT context implies `Asia/Dhaka` UTC+6 is likely, marked *Assumption requiring validation*) |

### Monthly Order Distribution (`orders.placed_at`)

| Year-Month | Order Count | Days Covered | Completeness Status | Avg Orders / Active Day |
|---|---:|---:|---|---:|
| `2026-01` | 128,830 | 21 (Jan 11–31) | **Partial month** (exclude from MoM growth!) | 6,134.8 |
| `2026-02` | 173,600 | 28 (Feb 1–28) | Full month | 6,200.0 |
| `2026-03` | 192,692 | 31 (Mar 1–31) | Full month | 6,215.9 |
| `2026-04` | 186,524 | 30 (Apr 1–30) | Full month | 6,217.5 |
| `2026-05` | 192,057 | 31 (May 1–31) | Full month | 6,195.4 |
| `2026-06` | 126,297 | 21 (Jun 1–21) | **Partial month** (exclude from MoM growth!) | 6,014.1 |
| **Total** | **1,000,000** | **162** | **4 full + 2 partial** | **6,172.8** |

> **Critical Analytical Finding (Verified):** Daily order volume is remarkably stationary (~6,200 orders/day across all four full months: Feb `6,200`, Mar `6,216`, Apr `6,218`, May `6,195`). Apparent drops in `2026-01` (`128.8k`) and `2026-06` (`126.3k`) are **purely calendar truncation artifacts** (21 days instead of 28–31 days), NOT business decline! Month-over-Month (MoM) reporting must exclude or normalize partial boundary months.

---

## 2. Cross-Table Temporal Alignment & Anomalies

| Table.Column | Earliest Date | Latest Date | Span (Days) | Distinct Dates | Null % | Future Dates (> 2026-12-27) | Alignment Notes |
|---|---|---|---:|---:|---:|---:|---|
| `orders.placed_at` | 2026-01-11 | 2026-06-21 | 162 | 162 | 0.00% | 0 | Primary transactional timeline |
| `orders.completed_at` | 2026-01-11 | 2026-06-21 | 162 | 162 | 0.01% | 0 | Null only on 50 non-completed orders (`completed_at >= placed_at` on 100% of rows) |
| `order_status_history.created_at` | 2026-01-11 | 2026-06-21 | 162 | 162 | 0.00% | 0 | Aligned to `orders`; stage intervals are uniform random 3–10 min |
| `payments.created_at` / `paid_at` | 2026-01-11 | 2026-06-21 | 162 | 162 | 0.00% / 0.01% | 0 | Aligned to `orders` (`paid_at` null on 40 pending + 10 refunded or pending) |
| `deliveries.assigned_at` / `picked_up_at` / `delivered_at` | 2026-01-11 | 2026-06-21 | 162 | 162 | 0.00% | 0 | **Hardcoded constant offsets** (`+15`, `+10`, `+20` min = `45.0` min exact) |
| `delivery_tracking.recorded_at` | 2026-01-11 | 2026-06-21 | 162 | 162 | 0.00% | 0 | Aligned to `deliveries` (3 pings per delivery) |
| `reviews.created_at` | 2026-01-11 | 2026-06-21 | 162 | 162 | 0.00% | 0 | Aligned to `orders` |
| `coupon_redemptions.redeemed_at` | 2026-01-11 | 2026-06-21 | 162 | 162 | 0.00% | 0 | Aligned to `orders` |
| `refunds.created_at` / `processed_at` | 2026-06-21 | 2026-06-21 | **1** | **1** | 0.00% | 0 | **Anomaly:** All 10 refunds clustered on a single final day (`2026-06-21`) |
| `loyalty_transactions.created_at` | 2026-01-01 | 2026-02-01 | **31** | 32 | 0.00% | 0 | **Misaligned:** Stops 4.5 months before `orders` ends; `order_id` 100% null |
| `notifications.sent_at` / `read_at` | 2026-01-11 | 2026-05-01 | 111 | **10 / 9** | 0.00% / 0.06% | 0 | **Clustered:** 50,030 notifications occur on only 10 distinct dates |
| `support_tickets.created_at` | 2026-02-20 | 2026-06-11 | 111 | 112 | 0.00% | 0 | Partial window relative to orders; `order_id` 100% null |
| `stock_movements.created_at` | 2026-01-20 | 2026-06-08 | 140 | **25** | 0.00% | 0 | Only 46 rows across 25 dates (sparse) |
| `purchase_orders.order_date` | 2026-01-18 | 2026-05-18 | 121 | **14** | 0.00% | 0 | Only 15 rows across 14 dates (`received_date` 40% null) |
| `banners.end_date` / `coupons.end_date` / `promotions.end_date` | 2026-03-25 | **2026-12-31** | — | — | 0.00% | **5 total** | Valid scheduled campaign expiration dates (`2026-12-31`), not data corruption |
| `users.last_login_at` | 2026-07-05 | 2026-07-06 | 2 | 2 | 0.00% | 0 | Post-order snapshot near Kaggle dataset creation (`2026-07-09`) |

---

## 3. Temporal Capability Verdict

| Analytical Capability | Status | Evidence & Reasoning |
|---|---|---|
| **Daily Reporting** | **Supported** | 162 consecutive days with 0 gap days (`2026-01-11` to `2026-06-21`). |
| **Weekly Reporting** | **Supported** | ~23 consecutive weeks (exclude partial first/last weeks for WoW growth). |
| **Monthly Reporting & MoM Growth** | **Supported with limitations** | Only **4 complete months** (Feb–May 2026); Jan & Jun are 21-day partial months and must be excluded or daily-normalized for MoM comparisons. |
| **Seasonal Analysis** | **Unsupported** | 5.3 months (<1 full annual cycle) cannot capture annual seasonality. |
| **Year-over-Year (YoY) Analysis** | **Unsupported** | Single calendar year (`2026` only); zero prior-year history. |
| **Demand Forecasting (ML / Time Series)** | **Not Recommended / Severely Limited** | Only 162 days (<1 year, no seasonality) and flat synthetic daily demand (~6,200/day, narrow IQR). A naive 7-day moving average or flat mean baseline would likely tie or beat complex forecasting models. Do not force forecasting ML in Phase 6 unless strictly framed as a naive-baseline benchmark demonstrating stationarity. |
| **Delivery-Time Forecasting / Prediction** | **Unsupported** | **Zero variance:** all 550,233 completed deliveries take exactly `45.0` minutes (`placed_at → delivered_at`). Training a predictive model on a constant target is invalid. |
