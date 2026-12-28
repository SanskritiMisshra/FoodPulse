# FoodPulse — PostgreSQL Database Schema Documentation (Phase 2)

**DDL Scripts:**
- [00_create_schemas_and_audit.sql](../sql/00_create_schemas_and_audit.sql) — 4 schemas (`raw`, `staging`, `analytics`, `audit`), least-privilege grants, audit tables
- [01_create_raw_schema.sql](../sql/01_create_raw_schema.sql) — 23 `raw` ENUMs + 44 `raw` source tables (`371` source columns + `3` lineage columns each)
- [02_add_raw_constraints_and_indexes.sql](../sql/02_add_raw_constraints_and_indexes.sql) — 44 PKs, 22 UNIQUE constraints, 1 CHECK constraint, 60 FKs, 25 targeted non-redundant indexes, `ANALYZE`
- [03_validate_raw_database.sql](../sql/03_validate_raw_database.sql) — Reproducible SQL validation queries

---

## 1. Four-Schema Warehouse Architecture

| Schema | Phase Implemented | Purpose | Current Phase 2 State |
|---|---|---|---|
| **`raw`** | **Phase 2** | Source-faithful landing zone preserving all 44 CSV files verbatim + load lineage (`_batch_id`, `_source_file`, `_loaded_at`) | **Populated (`44` tables, `14,486,962` rows)** |
| **`audit`** | **Phase 2** | Ingestion batch & per-table load telemetry (`audit.etl_load_batches`, `audit.etl_load_table_logs`) | **Populated (`2` batches logged)** |
| **`staging`** | Phase 3 (Pending) | Typed, cleaned, quality-flagged transformations (`dq_invalid_channel_status`, `is_completed_order_review`, PII masking) | Created (empty) |
| **`analytics`** | Phase 4 (Pending) | Conformed Star Schema preserving the approved **7 Essential Dimensions + 4 Essential Facts** | Created (empty) |

---

## 2. Deliberate Schema Deviations & Improvements Over Source DDL

Before executing any SQL, all 371 columns were verified against Phase 0 profiling outputs (`0` `VARCHAR(n)` overflows, `0` invalid ENUMs/booleans/numbers/timestamps). The following deliberate, documented improvements were applied in `raw`:

1. **Schema Namespace (`raw` instead of `juice_corner`):** Aligns with the layered `raw → staging → analytics` warehouse architecture.
2. **Immutable Source IDs (`INTEGER` instead of `SERIAL`):** Avoids mutating sequences during bulk `COPY` and guarantees exact preservation of source primary-key values (`1..6,550,136`).
3. **Strict Financial Precision (`NUMERIC(p,s)` instead of `DECIMAL(p,s)` / zero `FLOAT`):** Standardized all `39` decimal/monetary/coordinate columns to exact PostgreSQL `NUMERIC` (`NUMERIC(12,2)` for totals/subtotals, `NUMERIC(10,2)` for prices/discounts/fees, `NUMERIC(10,3)` for ingredient quantities, `NUMERIC(10,7)` for coordinates). Verified **`0` `REAL`/`DOUBLE PRECISION` columns**.
4. **Reserved Keyword Escaping:** Double-quoted `"group"` in `raw.settings` (to be renamed `setting_group` in Phase 3 `staging`).
5. **Lineage Metadata Columns:** Appended `_batch_id BIGINT`, `_source_file TEXT NOT NULL`, and `_loaded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP` to every `raw` table. `_batch_id` is populated via `ALTER TABLE ... ALTER COLUMN _batch_id SET DEFAULT <batch_id>` right before `COPY`, avoiding post-load `UPDATE` MVCC bloat.
6. **Deferred Post-Load Constraints & Deduplicated Indexes:** PKs, UNIQUEs, CHECK, FKs, and secondary indexes are applied *after* bulk `COPY` (`02_add_raw_constraints_and_indexes.sql`), omitting the `7` redundant unique indexes present in the source DDL and adding the missing DBML index (`idx_auth_tokens_tokenable`) plus `4` workload-driven composite indexes.

---

## 3. Verified Constraint Inventory in `raw` Schema (`pg_constraint`)

| Constraint Type | PostgreSQL `contype` | Total Declared | Validated (`convalidated = true`) | Notes |
|---|---|---:|---:|---|
| **Primary Keys** | `p` | **44** | **44 (100%)** | Single-column `id` on all 44 tables |
| **Foreign Keys** | `f` | **60** | **60 (100%)** | All 57 inline + 3 delayed cyclic FKs validated with 0 orphans |
| **Unique Constraints** | `u` | **22** | **22 (100%)** | Covers all single & composite business keys without duplicate indexes |
| **Check Constraints** | `c` | **1** | **1 (100%)** | `chk_reviews_rating`: `rating >= 1 AND rating <= 5` |
| **Total Enforced Constraints** | — | **127** | **127 (100%)** | All 127 validated on full `14,486,962`-row dataset |

---

## 4. Audit Schema Tables (`audit`)
- `audit.etl_load_batches` — Records `batch_id`, `phase`, `started_at`, `finished_at`, `table_count`, `total_rows`, `duration_sec`, `status`, `notes`.
- `audit.etl_load_table_logs` — Records per-table `batch_id`, `table_name`, `source_file`, `source_bytes`, `expected_rows`, `loaded_rows`, `duration_sec`, `rows_per_sec`, `status`, `error_message`, `loaded_at`.

For the full 44-table, 371-column catalog, see [DATA_DICTIONARY.md](DATA_DICTIONARY.md) and [SCHEMA_ANALYSIS.md](SCHEMA_ANALYSIS.md).
