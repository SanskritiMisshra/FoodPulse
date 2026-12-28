# FoodPulse — Independent Customer Analytics & Uniformity Validation (Phase 0 Final Review)

**Verification Basis:** Independent statistical validation on `customers.csv` (`5,000` rows) and `orders.csv` (`1,000,000` rows).

---

## 1. Customer Identifier Uniqueness & Coverage (Verified)

| Check | Observed Result | Status |
|---|---|---|
| Total customer accounts (`customers.csv`) | `5,000` | Verified |
| Unique `id` / `phone` / `email` / `referral_code` | `5,000` / `5,000` / `5,000` / `5,000` (`100.00%` unique) | Verified |
| Distinct `customer_id` present in `orders.csv` | `5,000 / 5,000` (`100.00%` of master customers placed orders) | Verified |
| Orders with `customer_id IS NULL` (walk-in) | `0 / 1,000,000` (`0.00%`) | Verified |
| Repeat customers (`>1` order, all statuses & completed) | **`5,000 / 5,000` (`100.00%`)** | Verified |
| Customers active in all 6 calendar months (`Jan–Jun 2026`) | **`5,000 / 5,000` (`100.00%`)** | Verified |
| Customers ordering from all 3 branches | **`5,000 / 5,000` (`100.00%`)** | Verified |

---

## 2. Orders & Spend Per Customer Distribution — Proof of Artificial Uniformity

### Distribution Summary (`N = 5,000` Customers Across `1,000,000` Orders)

| Metric | Min | P5 | P25 | Median | Mean | P75 | P95 | Max | Std Dev | Coeff. of Variation (CV) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Orders per Customer** | `143` | `178` | `190` | `200.0` | `200.00` | `209` | `223` | `257` | `13.87` | `0.0693` (`6.9%`) |
| **Total Billed Spend per Customer (BDT)** | `170,247.90` | `200,268.04` | `216,877.30` | `229,447.52` | `229,523.60` | `241,605.08` | `258,815.09` | `299,422.20` | `18,065.72` | `0.0787` (`7.9%`) |
| **Active Span (Days: Last − First Order)** | `151.4` | — | — | `159.7` | — | — | — | `161.0` | — | — |

### Formal Statistical Test for Uniform Random Assignment
If `1,000,000` orders are assigned **independently and uniformly at random** across `5,000` customer IDs (`Multinomial(N=1,000,000, p=1/5000)`):
- Expected orders per customer: `E[X] = 200.00`
- Theoretical standard deviation: $\sigma_{\text{uniform}} = \sqrt{1{,}000{,}000 \times \frac{1}{5000} \times \frac{4999}{5000}} = 14.1407$
- **Observed standard deviation:** `13.8675` (virtually identical to pure random uniform sampling — real-world e-commerce customer order counts follow heavily right-skewed power-law / Negative Binomial distributions with CV > `1.0`, not `0.069`!)
- **Pearson Chi-Square Goodness-of-Fit Test (`scipy.stats.chisquare`):**
  - $\chi^2 = 4806.71$, `df = 4,999`, **`p-value = 0.9739`**
  - **Conclusion (Verified Finding):** There is **zero statistical evidence against pure i.i.d. Discrete Uniform(`1..5000`) assignment of `customer_id`**. Every customer was sampled with equal probability across the entire 162-day window.

### Temporal & Cross-Table Customer Anomalies Uncovered
1. **Identical Start/End Activity Windows:**
   - Every customer's **first order** occurred within the first 7 days (`2026-01-11 08:00:00` to `2026-01-18 03:24:53`; median `2026-01-11 21:31:11`).
   - Every customer's **last order** occurred within the final 7 days (`2026-06-14 17:32:17` to `2026-06-21 07:59:51`; median `2026-06-20 18:54:19`).
   - Monthly active unique customers: **`5,000`** in Jan, **`5,000`** in Feb, **`5,000`** in Mar, **`5,000`** in Apr, **`5,000`** in May, **`5,000`** in Jun (**`100.0%` monthly retention, `0.0%` churn**).
2. **Pre-Signup Orders (`44,010` Orders Across `3,238` Customers — NEW HIGH-VALUE FINDING):**
   - `customers.created_at` spans `2026-01-01` to `2026-02-01` (`32` dates), whereas `orders.placed_at` begins `2026-01-11` and assigns `customer_id` uniformly without respecting `customers.created_at`.
   - Consequently, **`44,010` orders** (`4.40%` of all orders) across **`3,238` customers (`64.76%` of customers)** have `orders.placed_at < customers.created_at`!
   - **Impact:** Acquisition-date cohort analysis based on `customers.created_at` is **temporally invalid**.
3. **Stale `customers.loyalty_balance` (`0 / 5,000` Match — NEW FINDING):**
   - `customers.loyalty_balance` (`mean = 250.5` points) matches `SUM(orders.loyalty_earned)` (`mean = 2,194.8` points) on **`0 / 5,000` customers (`0.0%`)**, and `loyalty_transactions.order_id` is `100%` NULL. Do **not** use `customers.loyalty_balance` for financial/loyalty reconciliation.

---

## 3. Verdict: Which Customer KPIs Are Useful vs. Unsupported?

| Customer KPI / Analysis | Verdict | Honest Rationale & Presentation Rule |
|---|---|---|
| **Unique Ordering Customers & Monthly Active Customers** | **Supported (Descriptive Only)** | Structurally accurate (`5,000` active customers); must disclose uniform synthetic activity (`100%` active every month). |
| **Orders per Customer & Spend Distribution (Histogram / Quantiles)** | **Supported with Limitations** | Useful in Phase 1 EDA specifically to *demonstrate* synthetic uniformity (`mean=200, std=13.87, CV=0.069`) and prove why retention/LTV modeling should not be forced. |
| **Customer Channel / Coupon / Product Affinity Slicing** | **Supported with Limitations** | Computable via `dim_customer` (anonymized), though uniform sampling means segment differences will be random noise rather than real behavioral personas. |
| **RFM Scoring Framework** | **Methodological Demo Only (Not Recommended for Business Claims)** | Technically computable, but because Recency is `0–7` days for 100% of customers and Frequency/Monetary follow narrow Gaussian-like uniform noise (`CV < 8%`), RFM segments will **not** represent genuine behavioral tiers ("Champions" vs "At-Risk"). Do not present RFM clusters as real customer segments. |
| **Repeat Customer Rate as Business KPI** | **Unsupported / Misleading** | Structurally `100.0%` by construction; meaningless as a loyalty indicator. |
| **Cohort Retention Analysis** | **Unsupported** | Both `customers.created_at` (`44,010` pre-signup orders) and `first_order_date` (`100%` of customers in Jan 2026, `100%` retained every month) produce a trivial `100%` retention matrix with `0%` churn. |
| **Customer Churn Prediction / Churn Rate** | **Unsupported** | `0.0%` observed churn across all 6 months; zero positive churn labels exist. |
| **Customer Lifetime Value (LTV / CLV)** | **Unsupported** | Only 5.3 months of observation, `0%` churn, and artificially uniform ~`229.5k BDT` spend per customer prevent credible LTV estimation. |
