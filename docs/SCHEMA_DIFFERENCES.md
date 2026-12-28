# FoodPulse — SQL DDL vs. DBML Schema Differences (Phase 0.3)

**Compared Sources:**
- PostgreSQL DDL: `data/raw/extracted/dataset/create_juice_corner_schema_postgreSQL.sql`
- DBML Specification: `data/raw/extracted/dataset/juice_corner_schema.dbml`
- Actual CSV Headers: All 44 `.csv` files under `data/raw/extracted/dataset/`

**Machine-Readable Diff Source:** [schema_inventory.json](../reports/phase_0/schema_inventory.json) (`comparison` object)

---

## 1. High-Level Parity Summary (Verified Findings)

| Comparison Dimension | Result | Details |
|---|---|---|
| **Tables Missing from SQL or DBML** | **0** | Both define the exact same 44 tables. |
| **Columns Missing from SQL or DBML** | **0** | Both define the exact same 371 columns. |
| **Enum Name or Value Differences** | **0** | All 23 ENUM types and allowed values match 100%. |
| **Nullability (`NOT NULL`) Differences** | **0** | Every column's nullability matches between SQL and DBML. |
| **Primary Key Differences** | **0** | All 44 tables use `id` as single-column PK in both files. |
| **Foreign Key Relationship Differences** | **0** | All 60 FK pairs (`table.col -> parent.col`) match between SQL and DBML. |
| **CSV Header vs. SQL DDL Differences** | **0** | Every CSV file matches the SQL table's exact column list and order. |
| **Substantive Semantic Type Differences** | **2** | `activity_logs.old_values` and `activity_logs.new_values` (`JSONB` in SQL vs. `json` in DBML). |
| **Missing Index Difference** | **1** | `auth_tokens(tokenable_type, tokenable_id)` exists in DBML but is missing from SQL DDL. |
| **Syntax / Length Spec Differences** | **110** | `SERIAL` vs `integer [pk, increment]` (44 cols) and `VARCHAR(n)` length limits in SQL vs unbounded `varchar` in DBML (66 cols). |
| **Constraint / Default / Referential Action Differences** | **102** | 53 `ON DELETE` actions, 48 `DEFAULT` expressions (`CURRENT_TIMESTAMP` / trailing decimal zeros), and 1 `CHECK` constraint present only in SQL DDL. |

---

## 2. Detailed Substantive Differences

### A. Index Discrepancy (1 Missing Index in SQL)
| Table | Columns | SQL DDL | DBML | Impact |
|---|---|---|---|---|
| `auth_tokens` | `(tokenable_type, tokenable_id)` | **Missing** | Declared in `indexes {}` | Low for BI (`auth_tokens` is excluded from analytics), but DBML and SQL are out of sync. |

### B. Semantic Data Type Discrepancies (2 Columns)
| Table | Column | SQL DDL | DBML | Impact |
|---|---|---|---|---|
| `activity_logs` | `old_values` | `JSONB` | `json` | PostgreSQL `JSONB` validates/indexes binary JSON; `json` stores raw text. Use `JSONB` if loaded into PostgreSQL. |
| `activity_logs` | `new_values` | `JSONB` | `json` | Same as above. |

### C. CHECK Constraint Omitted from DBML (1 Constraint)
| Table | Column | SQL DDL | DBML | Impact |
|---|---|---|---|---|
| `reviews` | `rating` | `CHECK (rating >= 1 AND rating <= 5)` | `note: '1 to 5'` only (DBML lacks native check syntax) | Must be enforced in staging/warehouse validation rules, not assumed from DBML. |

### D. Referential Actions (`ON DELETE`) Only in SQL (53 FKs)
DBML inline syntax (`ref: > table.id`) omits `ON DELETE CASCADE` (36 FKs) and `ON DELETE SET NULL` (17 FKs). Treat `create_juice_corner_schema_postgreSQL.sql` as authoritative for referential action semantics.

### E. Default Value & Precision Formatting Differences (48 Columns)
- **Timestamp defaults:** SQL specifies `DEFAULT CURRENT_TIMESTAMP` on `created_at`/`updated_at` columns across operational tables; DBML leaves defaults unspecified on timestamp columns.
- **Decimal literal formatting:** SQL uses `0.000` / `0.00` (e.g., `ingredients.current_stock DECIMAL(10,3) DEFAULT 0.000`, `orders.discount_amount DECIMAL(10,2) DEFAULT 0.00`); DBML uses shorthand `default: 0`.

### F. Reserved Identifier Quoting
- `settings."group"` is double-quoted in SQL DDL because `GROUP` is a reserved SQL keyword, whereas DBML writes `group varchar`. Any downstream SQL/warehouse DDL referencing this column must quote `"group"` or rename it in staging (e.g., `setting_group`).

### G. Redundant Unique Indexes in SQL DDL (Informational)
In PostgreSQL, declaring `UNIQUE (...)` inside `CREATE TABLE` automatically creates a unique index. The SQL DDL also runs explicit `CREATE UNIQUE INDEX` statements on the exact same columns for 7 tables (`operating_hours`, `product_ingredients`, `dining_tables`, `favorites`, `referrals`, `cart_items`, `product_promotions`). In Phase 2, avoid duplicating those unique indexes in raw/staging DDL.

---

## 3. Authoritative Source Recommendation
- **Use `create_juice_corner_schema_postgreSQL.sql` as the authoritative structural specification** for data types, `VARCHAR(n)` bounds, `CHECK` constraints, and `ON DELETE` rules, while preserving the helpful domain comments (`note: '...'`) from `juice_corner_schema.dbml` (such as polymorphic key explanations and frozen-price notes) in [DATA_DICTIONARY.md](DATA_DICTIONARY.md).
