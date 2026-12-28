# FoodPulse — Phase 3 Staging Rejected & Quarantined Records Register

**Quarantine Table:** `staging.stg_rejected_records`  
**Machine-Readable Summary:** [staging_rejected_summary.csv](../reports/phase_3/staging_rejected_summary.csv)  
**PII Compliance:** All `raw_snapshot` JSONB payloads in `stg_rejected_records` are strictly PII-free (zero customer names, emails, phones, addresses, or password hashes).

---

## 1. Two-Tier Quarantine Policy

| Tier (`rejection_type`) | Trigger Criteria | Routing Behavior | Reconciliation Formula |
|---|---|---|---|
| **`HARD_REJECT`** | NULL PK, duplicate PK, orphan FK, invalid enum, missing required timestamp, negative/NULL required monetary amount, `quantity <= 0`, rating outside `1–5`, or broken `total_amount` / line-subtotal arithmetic (`diff > 0.00`). | **Excluded** from `staging.stg_*` and retained exclusively in `staging.stg_rejected_records` with `rule_code`, `reason`, and PII-free `raw_snapshot`. | `raw_row_count == staged_row_count + hard_rejected_count` |
| **`SOFT_QUARANTINE`** | Structurally & financially valid rows with documented operational/business-logic anomalies whose removal would distort reconciled financial totals. | **Retained** in `staging.stg_*` with explicit `dq_* = TRUE` flags **and** logged row-by-row in `staging.stg_rejected_records` for audit traceability. | Counted in `staged_row_count`; indexed in `stg_rejected_records` |

---

## 2. Production `foodpulse` Quarantine Results (Batch #2)

| Target Table | Rejection Type | Rule Code | Severity | Row Count | Disposition |
|---|---|---|---:|---:|---|
| *All 17 tables* | `HARD_REJECT` | *All structural/FK/math rules* | CRITICAL | **0** | Source dataset passed all Phase 2 PK/FK/CHECK and Phase 3 exact-math gates cleanly. |
| `stg_coupons` | `SOFT_QUARANTINE` | `STALE_COUPON_USED_COUNT` | HIGH | **6** | All 6 coupons (`WELCOME10`, `JUICE20`, `EID50`, `SMOOTHIE15`, `FREEDEL`, `VIP100`) carry stale `used_count` (`sum = 190` vs `386,527` actual redemptions). |
| `stg_orders` | `SOFT_QUARANTINE` | `DINE_IN_OUT_FOR_DELIVERY` | HIGH | **6** | Exact 6 `dine_in` orders (`id`: `999960, 999963, 999971, 999981, 999983, 999997`) have `status = 'out_for_delivery'`, `completed_at IS NULL`, `payments.status = 'pending'`, contradicting `order_status_history`. |
| `stg_reviews` | `SOFT_QUARANTINE` | `REVIEW_ON_NON_COMPLETED_ORDER` | MEDIUM | **33** | Reviews linked to in-flight/cancelled orders (`12` `out_for_delivery`, `9` `in_prep`, `8` `cancelled`, `4` `ready`). |
| **Total in `stg_rejected_records`** | — | — | — | **45** | Verified idempotent across Batch #1 and Batch #2 (`0` duplicate quarantine rows). |

*(High-volume dataset-wide synthetic generator patterns — `5,000` stale `customers.loyalty_balance`, `44,010` pre-signup orders, `28,995` `dine_in` `FREEDEL` orders, `338,231` delivery-fee-cap orders, and `550,233` synthetic constant 45.0-min deliveries — are flagged row-by-row via dedicated `dq_*` boolean columns directly on `stg_customers`, `stg_orders`, `stg_coupon_redemptions`, and `stg_deliveries`, and summarized in `audit.staging_dq_results` to avoid bloating `stg_rejected_records` with ~960k repetitive JSONB blobs.)*

---

## 3. Detailed Row-Level Quarantine Examples (PII-Free)

### A. `stg_coupons` — `STALE_COUPON_USED_COUNT` (6 rows)
| `id` | `coupon_code` | `used_count_raw` | `actual_redemption_count` | Variance |
|---:|---|---:|---:|---:|
| 1 | `WELCOME10` | 35 | 64,536 | -64,501 |
| 2 | `JUICE20` | 45 | 64,547 | -64,502 |
| 3 | `EID50` | 50 | 64,099 | -64,049 |
| 4 | `SMOOTHIE15` | 20 | 64,781 | -64,761 |
| 5 | `FREEDEL` | 30 | 64,460 | -64,430 |
| 6 | `VIP100` | 10 | 64,104 | -64,094 |

### B. `stg_orders` — `DINE_IN_OUT_FOR_DELIVERY` (6 rows)
| `id` | `order_number` | `order_type` | `status` | `placed_at` | `total_amount_bdt` | `dq_status_history_mismatch` |
|---:|---|---|---|---|---:|---|
| 999960 | `ORD-2026-999960` | `dine_in` | `out_for_delivery` | `2026-06-21 07:49:21` | `1,018.50` | `TRUE` |
| 999963 | `ORD-2026-999963` | `dine_in` | `out_for_delivery` | `2026-06-21 07:49:54` | `2,142.00` | `TRUE` |
| 999971 | `ORD-2026-999971` | `dine_in` | `out_for_delivery` | `2026-06-21 07:52:31` | `2,016.00` | `TRUE` |
| 999981 | `ORD-2026-999981` | `dine_in` | `out_for_delivery` | `2026-06-21 07:55:49` | `1,039.50` | `TRUE` |
| 999983 | `ORD-2026-999983` | `dine_in` | `out_for_delivery` | `2026-06-21 07:56:02` | `330.23` | `TRUE` |
| 999997 | `ORD-2026-999997` | `dine_in` | `out_for_delivery` | `2026-06-21 07:58:44` | `882.00` | `TRUE` |

---

## 4. Verification of Active `HARD_REJECT` Enforcement (Automated Sandbox Test)

Because the production Juice Corner source files contain `0` hard-reject violations, `HARD_REJECT` quarantine routing was independently verified via `tests/staging/test_staging_pipeline.py::test_sandbox_quarantine_null_handling_idempotency_and_batch_recovery` in an isolated temporary schema:

- Injected **7 corrupt records** (NULL PK, duplicate PK, orphan branch FK, negative product price, broken order financial formula `999.99`, `quantity = 0`, out-of-range review `rating = 9`).
- Verified **7 / 7** were routed to `stg_rejected_records` (`rejection_type = 'HARD_REJECT'`), excluded from `stg_*`, and maintained exact `raw_row_count == staged_row_count + hard_rejected_count` on every table.
- Verified **0** duplicate quarantine entries on repeated execution.
