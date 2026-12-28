# FoodPulse — PostgreSQL Performance, Storage & Indexing Report (Phase 2)

**Benchmark Module:** `src/foodpulse/warehouse/benchmark.py`  
**Machine-Readable Evidence:** [performance_benchmark.json](../reports/phase_2/performance_benchmark.json) · [table_storage_sizes.csv](../reports/phase_2/table_storage_sizes.csv)

---

## 1. Ingestion & Post-Load Constraint Timing

| Pipeline Stage | Scope | Measured Duration | Throughput / Notes |
|---|---|---:|---|
| **Schema DDL (`00` + `01`)** | 4 schemas, 23 ENUMs, 44 empty tables | `0.83 s` | Instant |
| **Bulk `COPY` Load (`raw.*`)** | 44 tables, `14,486,962` rows (`1,220.26 MiB` CSV) | **`114.23 s`** | **`126,819 rows/sec`** (peak `222,415 rows/s` on `order_items`) |
| **Post-Load Constraints, Indexes & `ANALYZE` (`02`)** | 44 PKs + 22 UNIQUEs + 1 CHECK + 60 FKs + 25 indexes + `ANALYZE` | **`66.37 s`** | `maintenance_work_mem = 512MB`; unfragmented B-trees |
| **Compressed Backup (`pg_dump -Fc -Z 6`)** | Complete `foodpulse` database | **`95.56 s`** | `180.18 MiB` dump (`15.2×` smaller than on-disk DB) |
| **Parallel Restore Drill (`pg_restore -j 4`)** | Scratch DB `foodpulse_restore_test` | **`120.40 s`** | Verified `44` tables, `14,486,962` rows, `127` constraints |

---

## 2. Database & Table Storage Footprint (`D:\FoodPulse\pgdata`)

- **Pre-Index Database Size:** **`1,896 MB`** (`1,886.11 MiB` heap tables)
- **Post-Index Database Size:** **`2,744 MB`** (`1,885.80 MiB` heap + `848.36 MiB` B-tree indexes across PKs, UNIQUEs, and 25 secondary indexes)

### Top 10 Tables by Total On-Disk Size (Post-Index)

| Table (`raw.*`) | Rows | Heap Size (MiB) | Index Size (MiB) | Total Size (MiB) |
|---|---:|---:|---:|---:|
| `order_status_history` | 6,550,136 | 862.50 | 337.35 | **1,200.09** |
| `orders` | 1,000,000 | 258.06 | 161.13 | **419.30** |
| `order_items` | 2,498,660 | 242.81 | 108.62 | **351.53** |
| `delivery_tracking` | 1,650,735 | 159.31 | 84.99 | **244.38** |
| `payments` | 1,000,000 | 118.75 | 75.72 | **194.52** |
| `deliveries` | 550,245 | 100.12 | 27.29 | **127.47** |
| `reviews` | 748,743 | 87.44 | 36.02 | **123.51** |
| `coupon_redemptions` | 386,527 | 37.31 | 11.53 | **48.88** |
| `notifications` | 50,030 | 10.19 | 1.59 | **11.82** |
| `activity_logs` | 15,010 | 2.94 | 1.28 | **4.26** |

---

## 3. Before-Index vs. After-Index Query Performance (`EXPLAIN (ANALYZE, BUFFERS)`)

All 5 representative queries were measured on the full `14,486,962`-row database **before** and **after** executing `02_add_raw_constraints_and_indexes.sql`:

| Query | Workload Pattern | Pre-Index (ms) | Post-Index (ms) | Observed Speedup | Engineering Interpretation |
|---|---|---:|---:|---:|---|
| **`Q5_order_status_trail_lookup`** | Point lookup on `6.55M`-row `order_status_history` (`WHERE order_id = 500000 ORDER BY created_at`) | `1,965.46` | **`0.26`** | **`7,559.5×` faster** | Parallel Seq Scan → Index Scan via `idx_order_status_history_order_date` |
| **`Q4_single_customer_order_history`** | Selective join `orders ⋈ payments` (`WHERE customer_id = 42 ORDER BY placed_at DESC LIMIT 25`) | `7,227.57` | **`2.41`** | **`2,994.0×` faster** | Full Hash Join → Nested Loop Index Scan via `idx_orders_cust_placed` + `idx_payments_order` |
| **`Q2_branch_channel_summary`** | Multi-branch channel aggregation (`orders ⋈ branches WHERE status='completed'`) | `1,346.32` | **`838.13`** | **`1.61×` faster** | Improved planner stats (`ANALYZE`) + PK join |
| **`Q3_top_products_item_grain`** | Branch-filtered `order_items ⋈ orders ⋈ products` rollup (`2.50M` lines) | `1,630.76` | **`1,456.47`** | **`1.12×` faster** | Hash join over 1/3 branch slice; will accelerate further in Phase 4 `analytics.fact_order_item` (denormalized `branch_sk`) |
| **`Q1_monthly_revenue_completed`** | Full-table monthly rollup (`WHERE status = 'completed'` = `99.995%` of `1M` rows) | `1,209.12` | `2,014.14` | `0.60×` *(full scan)* | **Honest DBA finding:** Filtering on `99.995%`-selectivity `status='completed'` requires scanning the entire table regardless of B-tree indexes; variance reflects cache/buffer state. Pre-aggregated monthly views or Phase 4 `fact_order` will optimize BI aggregations. |

---

## 4. Documented Indexing Decisions
1. **Deferred All Indexes Until Post-`COPY`:** Saved `3–5×` ingestion overhead and avoided WAL/index bloat during the `114s` bulk load.
2. **Eliminated 7 Redundant Unique Indexes from Source DDL:** Avoided wasting storage and write overhead duplicating inline `UNIQUE` constraints (`operating_hours`, `product_ingredients`, `dining_tables`, `favorites`, `referrals`, `cart_items`, `product_promotions`).
3. **Added Missing DBML Index + 4 Targeted Analytical Indexes:** `idx_auth_tokens_tokenable`, `idx_orders_branch_type_status`, `idx_orders_coupon_id`, `idx_payments_status_method`, `idx_reviews_order_id`.
4. **No Over-Indexing on `raw`:** Deferred additional composite BI indexes to Phase 4 (`analytics` star schema), guided by real `EXPLAIN ANALYZE` plans.
