# FoodPulse — End-to-End Food Delivery Analytics & Business Intelligence Platform

**FoodPulse** is a production-oriented data engineering, analytics engineering, and enterprise Business Intelligence platform built on the simulated *Juice Corner BD* restaurant and food-delivery relational database (`44` source tables, `14,486,962` raw records, `3` Dhaka branches, BDT `৳`, `162` active days from `2026-01-11` to `2026-06-21`).

> **Dataset Attribution & Transparency:**  
> Source dataset: [Restaurant & Food Delivery Relational Database](https://www.kaggle.com/datasets/thesohanur/restaurant-and-food-delivery-relational-database) (published by `thesohanur` on Kaggle). Raw CSVs and database dumps are intentionally excluded from this repository. All transactions, customers, and reviews represent a **simulated single-brand platform** (*Juice Corner BD*) — not real-world Zomato, Swiggy, or market-wide restaurant data. Documented synthetic properties (constant 45-minute delivery durations, uniform ~200 orders/customer, 3–5★ review floor, and 21-day partial January/June boundary months) are enforced as strict analytical guardrails across PostgreSQL and Power BI.

---

## Architecture & Data Pipeline

```text
Immutable Raw CSVs (44 tables, 14,486,962 rows, 1.28 GiB — excluded from Git)
   │
   ▼  Phase 0–1: Automated Profiling, Financial Reconciliation, Python EDA & Excel Validation
   │
   ▼  Phase 2: PostgreSQL 17 Bulk COPY Ingestion (`raw.*` — 44 tables, exact NUMERIC typing)
   │
   ▼  Phase 3: Staging Transformations & DQ Quarantine (`staging.*` — 17 tables, 6,195,886 rows)
   │
   ▼  Phase 4: Conformed Star Schema (`analytics.*` — 9 Dims, 4 Facts = 5,247,403 rows, 9 BI Views, `foodpulse_bi_ro`)
   │
   ▼  Phase 5: Power BI Enterprise BI Suite (`powerbi/FoodPulse.pbip` — TMDL v4.0, PBIR v2.0, 55 DAX Measures, 6 Pages + 2 Drill-Through)
```

### Technology Stack
- **Data Engineering & Testing:** Python `3.11+` (verified on `3.14`), Pandas, NumPy, SciPy, `psycopg 3`, `python-dotenv`, `pytest` (`30/30` passing)
- **Analytical Storage:** PostgreSQL 17 (`raw`, `staging`, `analytics`, `audit` schemas; least-privilege `foodpulse_bi_ro` role)
- **Business Intelligence:** Power BI Desktop x64 (`v2.161+`) in **Import Mode** via Git-friendly **Power BI Project (`.pbip` + TMDL v4.0 + PBIR v2.0)** — note: the verified version-controlled Power BI deliverable in this repository is **`powerbi/FoodPulse.pbip`** (not a binary `.pbix`), with local `.pbi/cache.abf` excluded from Git.
- **Initial Validation & EDA:** Jupyter Notebook (`notebooks/01_business_eda.ipynb`), Matplotlib/Seaborn, Microsoft Excel / OpenPyXL (`excel/FoodPulse_Data_Profiling.xlsx`)

---

## Verified Executive Benchmarks (`0.00` BDT Variance: Raw → Staging → Analytics → Power BI)

| KPI (Completed-Order Scope) | Verified Value |
|---|---:|
| **Completed Orders** (`99.995%` of `1,000,000` total) | `999,950` |
| **Gross Item Value** | `৳1,141,327,650.00` |
| **Item Discounts** | `৳52,373,730.00` |
| **Order Subtotal** (`Gross Item Value − Item Discounts`) | `৳1,088,953,920.00` |
| **Coupon Discounts** (incl. `৳1,449,700.00` `FREEDEL` dine-in leakage) | `৳26,466,066.00` |
| **Net Merchandise Revenue** (`Order Subtotal − Coupon Discounts`) | **`৳1,062,487,854.00`** |
| **Delivery Fees** | `৳31,948,000.00` |
| **Net Operating Revenue** (`Net Merchandise + Delivery Fees`) | **`৳1,094,435,854.00`** |
| **Authoritative Stored VAT (5%, Verbatim)** | `৳53,124,392.47` |
| **Gross Customer Billed (= Settled Paid Payments)** | **`৳1,147,560,246.47`** |
| **Completed Units Sold (`fact_order_item`)** | `4,995,130` |
| **Completed-Order Reviews / Avg Rating (3–5★ Floor)** | `748,710` / `4.3334` (`0` at 1–2★) |

---

## Power BI Enterprise Dashboard Screenshots

All six screenshots below were captured directly from the live refreshed Power BI Desktop (`v2.161.851.0`) application connected to PostgreSQL 17 (`foodpulse_bi_ro`, Import Mode) and independently reconciled across **`330 / 330` live ADOMD.NET DAX-vs-PostgreSQL checks (`0` failures)**.

### 1. Executive Overview
![FoodPulse Executive Overview](reports/phase_5/screenshots/01_executive_overview.png)

### 2. Sales & Revenue Analytics
![FoodPulse Sales and Revenue Analytics](reports/phase_5/screenshots/02_sales_revenue_analytics.png)

### 3. Product & Category Analytics
![FoodPulse Product and Category Analytics](reports/phase_5/screenshots/03_product_category_analytics.png)

### 4. Branch Performance
![FoodPulse Branch Performance](reports/phase_5/screenshots/04_branch_performance.png)

### 5. Payment & Coupon Analytics
![FoodPulse Payment and Coupon Analytics](reports/phase_5/screenshots/05_payment_coupon_analytics.png)

### 6. Customer Feedback & Ratings
![FoodPulse Customer Feedback](reports/phase_5/screenshots/06_customer_feedback.png)

---

## Reproducible Setup & Execution Guide

### 1. Python Environment
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

### 2. Acquire the Official Kaggle Dataset (Not Committed to Git)
1. Configure local Kaggle CLI credentials (never commit tokens).
2. Download and extract into `data/raw/extracted/dataset/`:
   ```powershell
   kaggle datasets download -d thesohanur/restaurant-and-food-delivery-relational-database -p data/raw
   Expand-Archive data/raw/restaurant-and-food-delivery-database.zip -DestinationPath data/raw/extracted
   ```

### 3. Configure PostgreSQL 17 & Local Environment
1. Copy `.env.example` to `.env` and populate local role passwords (`foodpulse_admin`, `foodpulse_etl`, `foodpulse_bi_ro`) and local paths. Never commit `.env`.
2. Initialize PostgreSQL 17 and create database `foodpulse` with schemas `raw`, `staging`, `analytics`, and `audit` (see [docs/POSTGRESQL_SETUP.md](docs/POSTGRESQL_SETUP.md)).

### 4. Run Pipelines in Order (SQL `01` → `10` & Python Orchestrators)
```powershell
$env:PYTHONPATH = "src"

# Phase 0: Dataset Audit & Profiling
python -m foodpulse.profiling.run_audit

# Phase 1: Python EDA & Excel Summary Workbook
python -m foodpulse.eda.run_phase1

# Phase 2: Raw PostgreSQL Ingestion (executes sql/01..03 + streaming COPY of 14.48M rows)
python -m foodpulse.warehouse.run_phase2

# Phase 3: Staging Transformations & DQ Quarantine (executes sql/04..05 -> 6.20M staging rows)
python -m foodpulse.staging.run_phase3

# Phase 4: Conformed Star Schema & 9 BI Views (executes sql/06..10 -> 5.25M fact rows)
python -m foodpulse.warehouse.run_phase4
```

### 5. Open & Refresh Power BI Project (`.pbip`)
1. Open `powerbi/FoodPulse.pbip` in **Power BI Desktop x64 (`v2.161+`)**.
2. Click **Home → Refresh** and authenticate with `foodpulse_bi_ro` against `localhost:5432` / `foodpulse` (see [docs/POWERBI_SETUP_AND_REFRESH.md](docs/POWERBI_SETUP_AND_REFRESH.md)).
3. Optional live DAX reconciliation against running Power BI Desktop:
   ```powershell
   python -m foodpulse.bi.validate_powerbi_dax
   ```

### 6. Run Automated Test Suite (`30` Tests Across Phases 0–5)
```powershell
pytest -v tests
```

---

## Project Structure & Documentation

```text
FoodPulse/
├── docs/                  # Phase 0–6 audits, architecture, data dictionary, DAX & BI docs
├── excel/                 # Aggregated Phase 1 Excel workbook (PII-free)
├── notebooks/             # Reproducible Phase 1 EDA Jupyter Notebook
├── powerbi/               # Git-friendly Power BI Project (FoodPulse.pbip, TMDL v4.0, PBIR v2.0)
├── reports/               # Phase 0–5 machine-readable CSV/JSON reports & 6 dashboard screenshots
├── scripts/               # Local PostgreSQL helpers & Phase 6 security audit scanner
├── sql/                   # Ordered PostgreSQL DDL/ETL scripts (01 through 10)
├── src/foodpulse/         # Modular Python packages (profiling, eda, warehouse, staging, bi)
├── tests/                 # 30 automated pytest unit, regression, governance & integration tests
├── .env.example           # Credential-free environment template
├── .gitignore             # Excludes .env, raw data, pgdata, backups, and Power BI .pbi caches
└── pyproject.toml         # Python package metadata and dependencies
```

### Key Documentation Links
- **Phases 0–1 (Audit & EDA):** [PHASE_0_EXECUTIVE_REPORT.md](docs/PHASE_0_EXECUTIVE_REPORT.md) · [FINANCIAL_METRIC_RECONCILIATION.md](docs/FINANCIAL_METRIC_RECONCILIATION.md) · [PHASE_1_FINAL_GATE.md](docs/PHASE_1_FINAL_GATE.md)
- **Phases 2–3 (PostgreSQL & Staging):** [POSTGRESQL_SETUP.md](docs/POSTGRESQL_SETUP.md) · [PHASE_2_FINAL_GATE.md](docs/PHASE_2_FINAL_GATE.md) · [STAGING_ARCHITECTURE.md](docs/STAGING_ARCHITECTURE.md) · [PHASE_3_INDEPENDENT_AUDIT.md](docs/PHASE_3_INDEPENDENT_AUDIT.md)
- **Phase 4 (Star Schema Warehouse):** [STAR_SCHEMA.md](docs/STAR_SCHEMA.md) · [ANALYTICS_METRIC_DICTIONARY.md](docs/ANALYTICS_METRIC_DICTIONARY.md) · [PHASE_4_INDEPENDENT_AUDIT.md](docs/PHASE_4_INDEPENDENT_AUDIT.md)
- **Phase 5 (Power BI Suite):** [POWERBI_SEMANTIC_MODEL.md](docs/POWERBI_SEMANTIC_MODEL.md) · [DAX_MEASURE_DICTIONARY.md](docs/DAX_MEASURE_DICTIONARY.md) · [POWERBI_DASHBOARD_DESIGN_AND_INTERACTIONS.md](docs/POWERBI_DASHBOARD_DESIGN_AND_INTERACTIONS.md) · [POWERBI_SETUP_AND_REFRESH.md](docs/POWERBI_SETUP_AND_REFRESH.md) · [PHASE_5_VALIDATION_REPORT.md](docs/PHASE_5_VALIDATION_REPORT.md) · [PHASE_5_FINAL_GATE.md](docs/PHASE_5_FINAL_GATE.md)
- **Phase 6 (Security & Release):** [PHASE_6_REPOSITORY_AUDIT.md](docs/PHASE_6_REPOSITORY_AUDIT.md) · [PHASE_6_SECURITY_REPORT.md](docs/PHASE_6_SECURITY_REPORT.md) · [PHASE_6_REPRODUCIBILITY_REPORT.md](docs/PHASE_6_REPRODUCIBILITY_REPORT.md) · [GITHUB_RELEASE_CHECKLIST.md](docs/GITHUB_RELEASE_CHECKLIST.md)
