# FoodPulse --- End-to-End Food Delivery Analytics & Business Intelligence Platform

**Project type:** Analytics Engineering, Data Engineering and Business
Intelligence\
**Core stack:** Excel, Python, PostgreSQL, SQL and Power BI\
**Optional:** Streamlit, Docker and GitHub Actions\
**Execution style:** Phase-based, evidence-driven implementation

------------------------------------------------------------------------

## 1. Project purpose

FoodPulse turns restaurant and food-delivery operational data into
reliable business insights. It is designed as an industry-oriented
analytics project: inspect a real dataset structure, audit its quality,
build a repeatable data pipeline, store and transform data in
PostgreSQL, model it for analytics, answer business questions with SQL,
and communicate findings through Power BI.

This is not just a dashboard project. A dashboard is only trustworthy
when its source data, transformations, model grain and KPI definitions
are understood and validated.

The project should demonstrate that you can: - Understand an unfamiliar
relational dataset. - Profile and validate data using Python and
Excel. - Design a clean PostgreSQL data architecture. - Write analytical
SQL using joins, CTEs, aggregations and window functions. - Build a
dimensional model for BI. - Define business metrics precisely. - Build
and validate Power BI dashboards. - Document limitations and make the
work reproducible.

**Dataset caveat:** The selected dataset is publisher-described as a
simulated/production-style restaurant platform dataset. Unless verified
otherwise, present it as simulated data---not actual Zomato, Swiggy or
real-world restaurant performance.

## 2. Selected dataset

**Restaurant & Food Delivery Relational Database (Juice Corner)**\
https://www.kaggle.com/datasets/thesohanur/restaurant-and-food-delivery-relational-database

The publisher has described the dataset as a large normalized relational
database with multiple operational domains, and has previously
advertised 44 tables and an archive of approximately 1.28 GB. These are
publisher-provided figures, not verified project results. Recheck the
current Kaggle page, version, archive and license before use.

### Dataset rules

1.  Download the dataset manually from Kaggle using your own account.
2.  Preserve the original archive and source files unchanged.
3.  Record the source URL, version, download date and license in
    `docs/DATA_SOURCE.md`.
4.  Inspect the actual archive and schema before designing tables or
    ETL.
5.  Do not assume the advertised table count, names, columns, keys, row
    counts or relationships.
6.  Do not load all tables automatically. Select tables based on valid
    business questions.
7.  Do not commit raw data to GitHub unless redistribution is permitted
    and privacy has been reviewed. Prefer ignoring raw data in Git.
8.  Preserve attribution and comply with the current license. The
    publisher has previously identified CC BY 4.0; verify this on the
    current dataset page.
9.  Do not publish names, emails, phone numbers, exact addresses,
    credentials or other sensitive records in reports, logs, screenshots
    or demos.

### Phase 0 dataset audit

Before building the warehouse, create an audit containing: - Archive
inventory, file names, formats and sizes - Actual table names, columns
and inferred data types - Row counts for every table/file - Candidate
primary keys and duplicate-key counts - Candidate foreign keys and
orphan counts - Null counts and percentages - Distinct counts and
suspicious cardinalities - Date/time coverage and invalid timestamps -
Numeric ranges and invalid values - Sensitive-data risk assessment -
Table-to-business-question mapping

Clearly label each result as **observed**, **inferred**,
**publisher-stated** or **not verified**.

## 3. Business problem and questions

Restaurant operations produce data across customers, branches, menus,
orders, payments, delivery, promotions, reviews and inventory. When
these domains are disconnected, managers cannot consistently understand
revenue, demand, customer behaviour or operational bottlenecks.

FoodPulse should answer the following questions where the actual dataset
supports them.

### Sales and revenue

-   How do order volume and revenue change over time?
-   Which branches contribute the most revenue?
-   What is average order value by branch and period?
-   How do discounts, refunds and cancellations affect reported revenue?
-   Which periods show unusually high or low demand?

### Branch performance

-   Which branches lead in order volume and net revenue?
-   How does average order value differ by branch?
-   Which branches have higher cancellation or refund rates?
-   How does menu mix vary by branch?

### Menu and product performance

-   Which items sell the most units?
-   Which products contribute the most item sales?
-   Which categories contribute the largest share?
-   Which items have low or declining demand?
-   Are there branch-specific product patterns?

### Delivery operations

-   What is the delivery-duration distribution?
-   Which process stages contribute most to delays?
-   How do outcomes vary by branch, area or delivery agent?
-   What share of deliveries meet promised time, if a reliable promised
    timestamp exists?
-   At what stage do cancellations occur?

### Customers and marketing

-   How many customers place repeat orders?
-   What is the order-frequency distribution?
-   Which customer groups contribute most revenue?
-   How do ratings vary by branch?
-   Can cohorts or RFM segments be built from stable customer IDs and
    sufficient history?
-   Which promotions are used most, and what discount value is
    associated with them?

### Payments and inventory

-   Which payment methods are used most?
-   What payment failure and refund patterns exist?
-   Which products or ingredients show the highest stock movement?
-   Can inventory consumption be reconciled with menu sales? Only if
    valid recipe/BOM mappings and consistent units exist.

Do not claim that promotions cause higher spending or that an
operational change improves performance without an experiment or
credible causal design. Observational analysis supports association, not
causation.

## 4. Goals and definition of done

### Goals

1.  Audit and document the source.
2.  Build reproducible Python profiling and ETL.
3.  Load data into PostgreSQL with traceability.
4.  Create clean staging transformations.
5.  Build an analytics model with explicit grains.
6.  Write meaningful SQL analysis.
7.  Build a validated Power BI semantic model and reports.
8.  Document data quality, KPIs, architecture and limitations.
9.  Make the project reproducible from a fresh clone.

### Definition of done

-   Source, version, license and attribution documented.
-   Dataset audit reproducible.
-   Raw data preserved.
-   ETL safe to rerun.
-   Row counts and exceptions reconciled.
-   Fact grains and relationships documented.
-   KPI definitions explicit.
-   SQL and Power BI totals reconcile.
-   Quality issues are reported, not hidden.
-   Tests pass.
-   README setup instructions work.
-   Evidence is captured without exposing sensitive data.

## 5. Technology stack

  Tool         Role
  ------------ ------------------------------------------------------------
  Excel        Initial inspection, PivotTables and independent validation
  Python       Profiling, cleaning, ETL, validation and EDA
  PostgreSQL   Raw, staging and analytics storage
  SQL          Transformations, business analysis, views and query tuning
  Power BI     Semantic model, DAX and dashboards
  Git/GitHub   Version control and project delivery
  Docker       Optional reproducible local PostgreSQL setup
  Streamlit    Optional companion app after core work is stable

Suggested Python libraries: Pandas, NumPy, SQLAlchemy, psycopg,
python-dotenv, Pandera or custom validation, Matplotlib, Seaborn,
scikit-learn (conditional), Statsmodels (conditional), pytest and
openpyxl.

Do not add Kafka, Spark, Kubernetes, Airflow or a web backend merely to
inflate the stack. Add technology only when a genuine requirement
justifies it.

## 6. Architecture

``` text
Kaggle ZIP / CSV / SQL schema
            |
            v
     Immutable raw files
       data/raw/ (Git-ignored)
            |
            v
     Python audit & validation
   schema, counts, keys, nulls, ranges
            |
            v
       PostgreSQL: raw
    source-faithful imported tables
            |
            v
     PostgreSQL: staging
  typed, standardized, quality-flagged
            |
            v
    PostgreSQL: analytics
 dimensions, facts, views, KPI logic
            |
       +----+-----+
       |          |
       v          v
   SQL analysis  Power BI
   reconciliation semantic model
       |          |
       +----+-----+
            v
    Business findings and decisions
```

### Database layers

**Raw:** Preserve source values and structure as faithfully as
practical. Record source file, batch ID and load timestamp. Do not apply
business transformations here.

**Staging:** Parse timestamps, standardize data types, normalize values
under documented rules, add quality flags and quarantine invalid
records. Do not silently delete rows.

**Analytics:** Create conformed dimensions, fact tables, reporting views
and documented KPI logic. Design this layer only after the real source
schema is inspected.

## 7. Data modelling

Use a dimensional model/star schema where the inspected data supports
it. The following are candidate entities, not guaranteed source tables.

### Candidate dimensions

-   `dim_date`
-   `dim_branch`
-   `dim_customer`
-   `dim_product`
-   `dim_category`
-   `dim_delivery_agent`
-   `dim_payment_method`
-   `dim_promotion`

### Candidate facts and grain

  ---------------------------------------------------------------------------
  Fact                        Proposed grain          Possible measures
  --------------------------- ----------------------- -----------------------
  `fact_order`                One row per order       order amount, discount,
                                                      tax, fees

  `fact_order_item`           One row per order line  quantity, unit price,
                                                      line amount

  `fact_delivery`             One row per             duration, distance if
                              delivery/dispatch       present
                              record as source        
                              defines it              

  `fact_payment`              One row per payment     amount, status, refund
                              attempt/transaction     

  `fact_inventory_movement`   One row per stock       quantity in/out
                              movement                
  ---------------------------------------------------------------------------

Every fact table needs a written grain statement. Never mix grains
carelessly.

**Critical double-counting warning:** If an order has four item rows,
joining the order-level total to all four rows and summing it multiplies
revenue by four. Keep order and item facts separate, or aggregate one
side to the required grain before joining.

For every table, test candidate keys for uniqueness, test foreign-key
coverage, count orphans, document cardinality and decide whether
analytical surrogate keys are needed. Do not invent relationships from
similar-looking column names.

Deliverables: source ERD, source-to-target mapping, star-schema diagram,
fact-grain definitions, relationship notes and data dictionary.

## 8. Data quality and governance

Data quality is a deliverable, not a cleanup step to hide.

### Required checks

-   Completeness: null counts and percentages.
-   Uniqueness: duplicate candidate keys.
-   Validity: out-of-range values and invalid categories.
-   Referential integrity: orphan references.
-   Consistency: conflicting statuses, units or totals.
-   Timeliness: gaps and invalid timestamps.
-   Reconciliation: related totals that should agree.

Example rules, to be adapted to observed fields: - Primary keys should
be non-null and unique. - Quantity should be positive unless negative
adjustments are explicitly part of the source model. - Monetary values
must follow a documented sign convention. - A delivery completion
timestamp should not precede its valid start timestamp. - Statuses must
belong to the observed documented domain. - Foreign keys should resolve
unless exceptions are explained.

Never silently discard invalid rows. Preserve raw records, flag or
quarantine exceptions, record counts and explain KPI impact. Keep
credentials in environment variables, never in Git. Use least-privilege
database credentials and aggregate/anonymize public outputs.

## 9. Excel deliverables

Create `excel/FoodPulse_Data_Profiling.xlsx` with these sheets: 1.
`README` --- purpose, source, version and instructions. 2.
`Data_Dictionary` --- table, column, type, meaning and notes. 3.
`Table_Summary` --- row count, column count and file size. 4.
`Data_Quality` --- nulls, duplicates, invalid values and orphan counts.
5. `Order_Validation` --- order counts and totals by month/branch. 6.
`Product_Validation` --- category and product summaries. 7.
`Delivery_Validation` --- statuses and durations if supported. 8.
`KPI_Reconciliation` --- SQL/Python/Power BI cross-checks.

Use PivotTables to independently validate key aggregates. Do not
manually edit source CSVs in Excel to force totals to match. Record
filters and exclusions used in each PivotTable.

## 10. Python implementation

### Notebooks

-   `01_dataset_audit.ipynb`: inventory, schema inspection, row counts,
    keys and relationships.
-   `02_data_quality.ipynb`: nulls, duplicates, ranges, timestamps,
    orphan records and quality report.
-   `03_eda_business_analysis.ipynb`: sales, branches, products,
    delivery, payments and customer analysis where supported.
-   `04_customer_segmentation.ipynb`: conditional RFM/cohort work only
    if customer IDs/history are adequate.
-   `05_forecasting_or_delivery_model.ipynb`: conditional forecasting or
    prediction only if target and predictors are valid.

Move reusable logic from notebooks into `src/foodpulse/` modules for
ingestion, profiling, cleaning, validation, warehouse loading and
reporting.

### Engineering requirements

-   Avoid hard-coded local paths.
-   Use configuration/environment variables.
-   Log row counts at every pipeline stage.
-   Make reruns deterministic and safe.
-   Pin tested dependencies.
-   Add pytest tests for key transformations.
-   Preserve rejected/flagged records and reasons.
-   Set random seeds for stochastic analysis.

## 11. PostgreSQL and SQL

Create `raw`, `staging` and `analytics` schemas. Build DDL and loading
scripts based on actual inspected files.

Demonstrate joins, aggregations, CTEs, window functions (`ROW_NUMBER`,
`LAG`, rankings and running totals), date analysis, conditional
aggregation, views, constraints and indexes. Use
`EXPLAIN`/`EXPLAIN ANALYZE` before tuning.

Build at least 25 meaningful business queries, such as: 1. Daily/monthly
order trends 2. Gross item sales and net order revenue 3. Average order
value 4. Branch ranking 5. Branch revenue contribution 6.
Month-over-month growth 7. Product units sold 8. Category contribution
9. Top/bottom products 10. Product trends 11. New vs returning customers
12. Order frequency 13. Customer cohorts (if supported) 14. RFM (if
supported) 15. Delivery-duration distribution 16. Delivery by branch 17.
Delivery by agent (if supported) 18. Order status funnel 19.
Cancellation analysis 20. Payment-method mix 21. Payment failures 22.
Refund analysis 23. Promotion usage 24. Discount analysis 25. Ratings by
branch/category 26. Inventory movement (if supported) 27. Low-stock
indicators (if supported) 28. Procurement analysis (if supported)

For each query document: business question, metric definition, SQL,
grain, filters, interpretation and validation. Do not manufacture
unsupported query topics just to reach a count; substitute valid
questions and explain unavailable domains.

Add indexes only when query plans and measured workloads justify them.
Do not claim performance gains without before/after measurements.

## 12. KPI glossary

Every KPI must specify formula, grain, population, filters, exclusions
and null handling.

  -----------------------------------------------------------------------
  KPI                     Suggested definition    Caveat
  ----------------------- ----------------------- -----------------------
  Total Orders            Distinct order IDs in   Define included
                          `fact_order`            statuses

  Completed Orders        Distinct orders with    Map actual status
                          validated               values
                          completed/delivered     
                          status                  

  Gross Item Sales        Sum(quantity × unit     Fees/tax excluded
                          price) in item fact     unless specified

  Net Order Revenue       Validated order-level   Inspect field semantics
                          revenue after defined   
                          adjustments             

  AOV                     Net revenue / eligible  Define
                          completed orders        refund/cancellation
                                                  treatment

  Cancellation Rate       Cancelled eligible      Define denominator
                          orders / eligible       
                          orders                  

  Delivery Duration       Completion timestamp −  Timestamp semantics
                          defined start timestamp matter

  On-Time Rate            On-time deliveries /    Requires reliable
                          eligible deliveries     promised time

  Repeat Customer Rate    Customers with \>1      Requires stable
                          eligible order /        customer IDs
                          customers with ≥1       

  Discount Rate           Defined discount /      Confirm order vs item
                          defined pre-discount    grain
                          value                   

  Refund Rate             Refunded value or       Label value- or
                          refunded orders /       count-based
                          defined denominator     
  -----------------------------------------------------------------------

Do not assume that a column named `amount`, `total`, `subtotal` or
`grand_total` means revenue. Investigate whether it includes item value,
discounts, tax, delivery/service fees, refunds or cancelled orders.
Document the chosen definition in `docs/KPI_GLOSSARY.md` and use it
consistently.

## 13. Power BI report

Use a star schema, a dedicated date dimension and clear one-to-many
relationships where supported. Avoid ambiguous many-to-many
relationships unless justified. Format measures and fields deliberately.

### Six proposed report pages

**1. Executive Overview** - Net revenue, total orders, completed orders,
AOV and cancellation rate - Monthly revenue/order trends - Branch
ranking - Order status mix

**2. Branch Performance** - Revenue, order volume and AOV by branch -
Branch trends and contribution - Cancellation/refund comparison -
Product mix by branch

**3. Menu & Product Analytics** - Top products by units and sales -
Category contribution - Product trends - Low-performing products -
Branch-level product comparison

**4. Delivery Operations** - Delivery count/status funnel - Average and
median duration - Duration distribution - Performance by
branch/area/agent - Stage duration and on-time rate only if timestamps
support them

**5. Customer & Marketing** - New vs returning customers - Order
frequency - Cohort retention and RFM only if supported - Promotion use
and discount value - Ratings/review trends

**6. Inventory & Procurement** - Stock movement and current stock
indicators - Low-stock items - Supplier/purchase summaries - Ingredient
consumption vs menu sales only with valid recipe mapping and units

### Power BI validation

Reconcile order count and revenue with SQL. Test relationships, filters,
slicers, cross-filtering and date logic. Confirm cancelled/refunded
orders are treated consistently. Document DAX measures. Antigravity may
prepare DAX and report specifications, but the user must open and
validate the `.pbix` in Power BI Desktop. Never claim a PBIX is complete
or tested without actually checking it.

## 14. Advanced analytics: conditional, not mandatory

### RFM/customer segmentation

Proceed only with stable customer identifiers, adequate history and
usable order values/dates. Define recency, frequency and monetary value.
Start with transparent rule-based groups; use clustering only if
scaling, cluster quality and interpretability are evaluated. Do not
present clusters as objectively true customer types.

### Sales forecasting

Proceed only with sufficient continuous history at a consistent time
grain. Use chronological train/test splits, compare with a naive
baseline, report MAE and RMSE, use MAPE only when zero/near-zero values
do not make it misleading, and check leakage.

### Delivery prediction

Proceed only with reliable actual durations and predictors available at
prediction time. Define the prediction moment and target. Exclude
post-outcome fields, use leakage-safe splits, compare with a baseline
and report appropriate errors.

Do not force ML into the project. Descriptive and diagnostic analytics
are stronger than an unsupported model. Do not claim causal impact from
simulated observational data.

## 15. Optional Streamlit app

Build only after the core database pipeline and Power BI report work.
Possible pages: dataset health, branch explorer, product explorer,
delivery explorer, customer segments and model evaluation. Keep it a
small companion interface, not a second full product.

## 16. Repository structure

``` text
FoodPulse/
├── README.md
├── PROJECT.md
├── LICENSE
├── requirements.txt
├── .env.example
├── .gitignore
├── docker-compose.yml
├── data/
│   ├── raw/                 # Git-ignored
│   ├── interim/
│   └── processed/
├── excel/
│   └── FoodPulse_Data_Profiling.xlsx
├── notebooks/
│   ├── 01_dataset_audit.ipynb
│   ├── 02_data_quality.ipynb
│   ├── 03_eda_business_analysis.ipynb
│   ├── 04_customer_segmentation.ipynb
│   └── 05_forecasting_or_delivery_model.ipynb
├── src/foodpulse/
│   ├── config/
│   ├── ingestion/
│   ├── profiling/
│   ├── cleaning/
│   ├── validation/
│   ├── warehouse/
│   └── reporting/
├── sql/
│   ├── 01_create_raw_schema.sql
│   ├── 02_create_staging_schema.sql
│   ├── 03_create_analytics_schema.sql
│   ├── 04_load_and_transform.sql
│   ├── 05_business_analysis.sql
│   └── 06_indexes_and_views.sql
├── powerbi/
│   ├── FoodPulse.pbix
│   ├── dax_measures.md
│   └── model_diagram.png
├── streamlit_app/           # Optional
├── tests/
├── docs/
│   ├── DATA_SOURCE.md
│   ├── DATA_DICTIONARY.md
│   ├── DATA_QUALITY_REPORT.md
│   ├── KPI_GLOSSARY.md
│   ├── ARCHITECTURE.md
│   ├── DATABASE_SCHEMA.md
│   ├── SOURCE_TO_TARGET_MAPPING.md
│   └── PROJECT_REPORT.md
└── evidence/
    ├── audit/
    ├── sql/
    └── dashboard/
```

Suggested `.gitignore`:

``` gitignore
.env
.env.*
!.env.example
data/raw/
data/interim/
data/processed/
__pycache__/
.pytest_cache/
.ipynb_checkpoints/
.venv/
venv/
*.log
.DS_Store
Thumbs.db
```

Review ignore rules before committing. Never commit secrets or private
data.

## 17. Phase-by-phase execution roadmap

Each phase has an approval gate. Do not move ahead until the current
phase has evidence and passes its checks.

### Phase 0 --- Foundation and dataset audit

Tasks: create repo structure; download/extract dataset; inventory files;
inspect schema; calculate row counts; test candidate keys and
relationships; profile nulls, duplicates, ranges and dates; assess
privacy/license; create source ERD and draft dictionary.

Deliverables: dataset inventory, audit report, source ERD, data
dictionary draft, source/license note.

**Gate:** Do not design the final warehouse until actual tables,
columns, keys and relationships are known.

### Phase 1 --- Excel and Python profiling

Tasks: generate profiling workbook; complete quality checks; create EDA
notebooks; document limitations; select supported business questions.

Deliverables: Excel workbook, notebooks, quality report, confirmed
question list.

**Gate:** Important quality issues and exclusions must be documented.

### Phase 2 --- PostgreSQL foundation

Tasks: install PostgreSQL or configure Docker; create database/schemas;
design raw loading; load selected tables; reconcile row counts and
types; record load metadata.

Deliverables: setup guide, DDL, repeatable loader, reconciliation
report.

**Gate:** Source and database counts must reconcile; every
rejected/excluded record must be explained.

### Phase 3 --- Staging transformations

Tasks: standardize types and timestamps; normalize values; add quality
flags; quarantine invalid records; add tests; make reruns safe.

Deliverables: transformation scripts, rules, tests and logs.

**Gate:** Transformations must be repeatable, tested and traceable.

### Phase 4 --- Analytics model and SQL

Tasks: define fact grains; build dimensions/facts; create views; write
business queries; define KPIs; reconcile metrics; inspect query plans.

Deliverables: star schema, ERD, SQL pack, KPI glossary and
reconciliation results.

**Gate:** No unresolved grain errors or unexplained metric
discrepancies.

### Phase 5 --- Power BI

Tasks: connect to analytics layer; create semantic model; define
relationships/date table; implement DAX; build supported report pages;
add filters; reconcile visuals with SQL.

Deliverables: PBIX, screenshots, DAX documentation, model diagram and
validation checklist.

**Gate:** Open and test the report in Power BI Desktop. Screenshots
alone do not prove correct calculations.

### Phase 6 --- Advanced analytics

Tasks: assess segmentation/forecast/prediction feasibility; define
target/features; build a baseline; use leakage-safe validation; document
limitations; add Streamlit only if useful.

Deliverables: justified analysis/model, evaluation and limitations;
optional app.

**Gate:** If data is unsuitable, document why and stop. Do not fabricate
an ML feature.

### Phase 7 --- Final quality and publishing

Tasks: run tests from clean environment; verify setup from fresh clone;
check secrets/privacy/license; complete docs; capture evidence; publish
permitted code and outputs; prepare demo.

Deliverables: reproducible repository, documentation, tests, screenshots
and walkthrough.

**Gate:** Another developer should be able to follow the README and
reproduce the core pipeline.

## 18. Antigravity vs. your responsibilities

### Antigravity should do

-   Maintain project documentation.
-   Inspect dataset files and generate audit scripts.
-   Build Python ingestion, profiling, ETL and tests.
-   Generate PostgreSQL DDL, loading and transformation scripts.
-   Build SQL analysis and reporting views.
-   Propose facts/dimensions from the inspected schema.
-   Define KPIs and reconciliation queries.
-   Prepare DAX, Power Query guidance and Power BI page specifications.
-   Generate ERDs and architecture diagrams.
-   Build optional Streamlit code after core work.
-   Maintain README, setup and troubleshooting docs.

### You must do and approve

-   Download dataset and verify license.
-   Provide local dataset path.
-   Review audit findings and schema.
-   Install/configure PostgreSQL or approve Docker.
-   Run the pipeline and inspect errors/logs.
-   Verify row counts, SQL results and business definitions.
-   Approve fact grains and KPI definitions.
-   Build/open/test the PBIX in Power BI Desktop.
-   Review visual design and conclusions.
-   Ensure no secrets or personal information are published.
-   Understand and explain the work in interviews.

Antigravity is the implementation assistant; you are the project owner.
Do not accept generated code blindly.

## 19. Permanent rules for Antigravity

1.  Inspect before designing. Never invent source tables, columns, keys
    or relationships.
2.  Use the local, verified dataset as the source of truth.
3.  Never fabricate row counts, revenue, model accuracy or completion
    status.
4.  Never silently delete invalid rows.
5.  Preserve raw data.
6.  State the grain of every fact table and KPI.
7.  Prevent join multiplication and validate totals after joins.
8.  Keep metric definitions consistent across Python, SQL and Power BI.
9.  Do not build unsupported ML.
10. Do not add unnecessary technologies.
11. Protect secrets and personal data.
12. Test each phase and provide evidence.
13. Ask before destructive actions or overwriting user files.
14. Update documentation when decisions change.
15. Stop at approval gates.

At the end of every phase, Antigravity must report: files
created/changed, commands executed, tests and actual results, row counts
and reconciliation, known limitations, decisions needing approval, and
the next proposed step. It must not say a command/test/load/deployment
succeeded unless it actually ran and verified it.

## 20. First Antigravity instruction --- Phase 0

Paste this after opening the FoodPulse folder and making the dataset
available locally:

> You are the lead data engineer and analytics engineer for FoodPulse.
> Read `PROJECT.md` completely. Your task is **Phase 0 only: project
> foundation and dataset audit**.
>
> Dataset source:
> https://www.kaggle.com/datasets/thesohanur/restaurant-and-food-delivery-relational-database
>
> Do not assume the advertised table count, file count, column names,
> relationships, row counts or archive size match my local copy. Inspect
> the actual files and schema. Do not build the final warehouse or Power
> BI report yet.
>
> First inspect the project folder and locate the dataset. If it is
> absent, stop and tell me exactly where to put it. Do not ask for my
> Kaggle password.
>
> When available: 1. Inventory the archive and extracted files. 2.
> Inspect schema files and formats. 3. Produce actual row counts and
> column inventories. 4. Identify and test candidate primary/foreign
> keys, uniqueness and orphan rates. 5. Profile nulls, duplicates,
> dates, numeric ranges and categories. 6. Flag potential personal data
> without printing sensitive values in logs. 7. Record
> source/version/download date/license; mark unverified facts. 8. Create
> source ERD and draft data dictionary from observed schema only. 9.
> Recommend useful business domains/tables with reasons. 10. Document
> risks, limitations and unresolved questions.
>
> Preserve raw files. Never silently delete or modify source records. Do
> not fabricate results. Make audit scripts rerunnable and test
> important logic.
>
> Finish with a Phase 0 report: files changed, commands executed, tables
> inspected, actual row counts, quality findings, relationship findings,
> privacy/license concerns, test results, limitations and decisions
> requiring my approval.
>
> **Stop after Phase 0. Do not start Phase 1 until I approve the
> report.**

## 21. Prompts for later phases

Use each only after approving the previous phase.

### Phase 1 --- Profiling

> Implement Phase 1 only using verified Phase 0 findings. Build the
> Excel profiling workbook and Python profiling/EDA notebooks. Include
> null, duplicate, key, relationship, range and timestamp checks.
> Analyse only fields that exist and have valid semantics. Reconcile key
> totals independently between Python and Excel. Do not modify raw
> files. Record exclusions and limitations, run the work and report
> actual results. Stop for approval.

### Phase 2 --- PostgreSQL

> Implement Phase 2 only. Create PostgreSQL setup instructions and
> raw/staging/analytics schemas based on the approved source model.
> Build repeatable loaders for approved tables. Preserve source values
> in raw. Include load metadata, error handling and row-count
> reconciliation. Test loading and rerun behaviour. Report actual counts
> and errors. Stop for approval.

### Phase 3 --- Staging

> Implement Phase 3 only. Build staging transformations using approved
> schema and quality rules. Standardize types, timestamps and categories
> only where justified. Add quality flags and quarantine handling. Never
> silently discard rows. Make transformations deterministic and safe to
> rerun. Add tests and report before/after counts and exceptions. Stop
> for approval.

### Phase 4 --- Analytics model and SQL

> Implement Phase 4 only. Build the dimensional model from verified
> relationships. State every fact grain. Prevent double counting across
> order, item, payment and delivery grains. Build documented SQL
> queries/views. Define every KPI, including numerator, denominator,
> filters, exclusions and null handling. Reconcile metrics. Use query
> plans before proposing indexes. Stop for approval.

### Phase 5 --- Power BI

> Implement Phase 5 preparation only. Prepare the semantic model
> specification, DAX definitions, Power Query guidance, relationship
> diagram, page layouts, slicers and visual specifications using
> validated analytics data. Include SQL-to-Power-BI reconciliation. Do
> not claim a PBIX is built or validated unless it has actually been
> opened and tested in Power BI Desktop. Stop for review.

### Phase 6 --- Advanced analytics

> Evaluate feasibility before implementing segmentation, forecasting or
> delivery prediction. State required fields, coverage, missingness,
> target definition and leakage risks. If feasible, implement one
> justified analysis with a simple baseline and leakage-safe validation.
> If not, document why and do not force a model. Do not claim causal
> impact. Add Streamlit only if the core project is stable. Stop for
> approval.

### Phase 7 --- Finalization

> Run tests from a clean setup, verify reproducibility, inspect
> secrets/privacy, verify attribution/license, complete docs and prepare
> permitted evidence. Do not include raw or sensitive data in Git. Check
> README instructions from a fresh clone. Report exact test results and
> remaining limitations. Do not describe unfinished features as
> complete.

## 22. Final documentation and evidence

Expected documentation: - `README.md` --- summary, architecture, setup
and screenshots - `PROJECT.md` --- this specification - `DATA_SOURCE.md`
--- source, version, license and attribution - `DATA_DICTIONARY.md` ---
observed tables and columns - `DATA_QUALITY_REPORT.md` --- actual
profiling results - `DATABASE_SCHEMA.md` --- schemas, keys and
relationships - `SOURCE_TO_TARGET_MAPPING.md` --- data lineage -
`KPI_GLOSSARY.md` --- metric definitions - `ARCHITECTURE.md` ---
architecture and decisions - `PROJECT_REPORT.md` --- findings,
limitations and recommendations

Evidence checklist: - \[ \] Dataset source/license documented - \[ \]
Inventory generated - \[ \] Source ERD reviewed - \[ \] Data dictionary
completed - \[ \] Quality report generated - \[ \] Excel totals
reconciled - \[ \] Python ETL rerun successfully - \[ \] PostgreSQL load
reconciled - \[ \] Fact grains documented - \[ \] SQL queries tested -
\[ \] KPI definitions approved - \[ \] Power BI measures reconciled - \[
\] Dashboard interactions tested - \[ \] Tests pass from clean
environment - \[ \] Secrets and personal data checked - \[ \] README
verified from fresh clone - \[ \] Only permitted files published

## 23. Resume positioning

Use only after the work is complete:

> **FoodPulse --- End-to-End Food Delivery Analytics & BI Platform**\
> Built a reproducible analytics pipeline using Python, PostgreSQL and
> SQL to audit, transform and model restaurant and delivery operations
> data. Developed a dimensional analytics model and Power BI dashboards
> covering revenue, branch performance, menu demand, customer behaviour
> and delivery operations. Implemented data-quality checks and
> reconciled key business metrics across the pipeline.

Replace generic claims with verified numbers only: number of tables
inspected, records processed, automated checks, SQL analyses, report
pages and measured runtime/query improvements. Never use placeholders or
unverified claims on a resume.

## 24. Interview explanation

> FoodPulse is an end-to-end analytics and BI project focused on
> restaurant and food-delivery operations. The source data contains
> operational areas such as orders, customers, menu items, payments and
> deliveries. I first audit and profile the data using Python and Excel,
> then load it into PostgreSQL through raw and staging layers. I
> transform it into an analytical model with clearly defined fact grains
> and dimensions. I use SQL to answer business questions and validate
> KPIs, and Power BI to present the results through dashboards for
> sales, branch performance, menu analytics, delivery operations and
> customer behaviour. The focus is on data quality, reproducibility and
> ensuring dashboard metrics reconcile with the database.

Be ready to explain why layers are separated, why a star schema helps,
each fact grain, how join multiplication is prevented, how revenue/AOV
are defined, how data quality is checked, how SQL differs from Python,
how Power BI relationships/DAX work, what the dataset cannot prove, and
which parts you personally implemented and tested.

## 25. Final principle

**Build a reliable analytics system, not a collection of
impressive-looking tools.**

The correct order is: understand the data → validate the data → model
the data → define metrics → analyse the business → visualize results →
test and document everything.

If the dataset cannot support a proposed KPI, report page or model,
remove or redesign that part. Honest limitations and validated results
make FoodPulse more credible.
