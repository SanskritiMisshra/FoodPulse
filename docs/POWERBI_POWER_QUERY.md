# FoodPulse — Power Query (M) Data Ingestion Documentation

All 13 warehouse tables in `FoodPulse.SemanticModel` connect via **PostgreSQL Import Mode** strictly to `localhost:5432` / database `foodpulse` / schema `analytics` using least-privilege role `foodpulse_bi_ro` (stored locally in Power BI Desktop's encrypted Windows credential store — **zero credentials in M code or Git**).

---

## 1. Security & Governance Rules Enforced in M

1. **Schema Isolation:** Every `PostgreSQL.Database("localhost:5432", "foodpulse")` query navigates strictly to `[Schema="analytics", Item="..."]`. Automated test `test_strict_analytics_only_sources_and_zero_hardcoded_credentials` asserts zero references to `raw` or `staging` and zero password/token patterns.
2. **Column Projection (`Table.SelectColumns`):** Fact tables project only required surrogate keys, analytical attributes, quality flags, and monetary columns — excluding unnecessary audit timestamps (`_loaded_at`, `_batch_id`) and free-text bloat from VertiPaq RAM.
3. **Exact Fixed-Decimal Monetary Typing (`Currency.Type`):** Every financial column across `fact_order`, `fact_order_item`, and `fact_payment` is explicitly cast via `Table.TransformColumnTypes(..., {..., Currency.Type})` to guarantee zero floating-point rounding drift across 5.25M rows.
4. **Contiguous Date Table Filter (`dim_date`):** Filters `[date_key] > 0` (`426` contiguous non-null dates `2025-11-01`..`2026-12-31`) and casts `full_date` to `type date`, enabling `Mark as Date Table` (`dataCategory: Time`) and valid `DATEADD` time intelligence.

---

## 2. Representative M Partition Expressions

### `dim_date` (Contiguous Calendar Table)
```powerquery
let
    Source = PostgreSQL.Database("localhost:5432", "foodpulse"),
    Nav = Source{[Schema="analytics", Item="dim_date"]}[Data],
    FilteredCalendar = Table.SelectRows(Nav, each [date_key] > 0),
    Typed = Table.TransformColumnTypes(FilteredCalendar, {{"full_date", type date}})
in
    Typed
```

### `fact_order` (1,000,000 Rows — Fixed Decimal Enforcement)
```powerquery
let
    Source = PostgreSQL.Database("localhost:5432", "foodpulse"),
    Nav = Source{[Schema="analytics", Item="fact_order"]}[Data],
    SelectedCols = Table.SelectColumns(Nav, {
        "order_id","placed_date_key","completed_date_key","branch_sk","customer_sk",
        "zone_sk","coupon_sk","order_type","order_status","is_completed",
        "is_cancelled","is_in_flight","item_line_count","total_units",
        "gross_item_value_bdt","item_discount_bdt","subtotal_bdt",
        "coupon_discount_bdt","net_merchandise_revenue_bdt","delivery_fee_bdt",
        "net_operating_revenue_bdt","stored_vat_bdt","gross_customer_billed_bdt",
        "dq_invalid_channel_status","dq_delivery_fee_zone_mismatch","dq_dine_in_freedel_coupon"
    }),
    Typed = Table.TransformColumnTypes(SelectedCols, {
        {"gross_item_value_bdt", Currency.Type},
        {"item_discount_bdt", Currency.Type},
        {"subtotal_bdt", Currency.Type},
        {"coupon_discount_bdt", Currency.Type},
        {"net_merchandise_revenue_bdt", Currency.Type},
        {"delivery_fee_bdt", Currency.Type},
        {"net_operating_revenue_bdt", Currency.Type},
        {"stored_vat_bdt", Currency.Type},
        {"gross_customer_billed_bdt", Currency.Type}
    })
in
    Typed
```

### Static Helper Tables (`_Measures` & `_WaterfallStep`)
Both tables use zero-dependency inline M `#table(...)` expressions (`1` placeholder row for `_Measures`; `5` signed bridge steps for `_WaterfallStep`), requiring zero database round-trips during refresh.

---

## 3. VertiPaq Compression & Refresh Footprint
- **Total Imported Rows:** `5,252,885` (`5,247,403` fact + `5,476` dimension + `6` static helper rows).
- **Compressed VertiPaq Cache (`cache.abf`):** `110,912,298 bytes` (`105.77 MiB`) on disk — approximately `12×` compression vs. raw CSV size (`1.28 GB`).
- **Full Import Refresh Time:** ~45–60 seconds on local PostgreSQL 17 (`localhost:5432`).
