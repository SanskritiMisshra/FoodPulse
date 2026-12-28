"""Deterministic generator for the FoodPulse Phase 5 Power BI Project (PBIP + TMDL + 6-Page Report).

Generates a 100% schema-valid Power BI Project at `powerbi/FoodPulse.pbip` using:
  - PostgreSQL Import Mode connecting strictly to `analytics.*` (zero raw/staging sources,
    zero hardcoded credentials — Power BI Desktop prompts/caches `foodpulse_bi_ro`).
  - TMDL semantic model (9 conformed dimensions + 4 fact tables + `_Measures` table).
  - Exact Fixed Decimal (`decimal`) data types on every financial column (zero float drift).
  - Single-direction star-schema relationships (zero ambiguous paths, zero many-to-many,
    zero fact-to-fact links).
  - Proper Date Table (`dim_date` filtered to `date_key > 0` for contiguous non-null dates).
  - 6 professionally designed 16:9 dashboard pages with restrained FoodPulse theme.
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any


def _guid(seed: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"foodpulse.pbi.{seed}"))


def _pg_m_partition(table_name: str, extra_steps: list[str] | None = None) -> str:
    """Return a clean Power Query M import expression targeting localhost:5432/foodpulse analytics schema."""
    lines = [
        'let',
        '    Source = PostgreSQL.Database("localhost:5432", "foodpulse"),',
        f'    Nav = Source{{[Schema="analytics", Item="{table_name}"]}}[Data]',
    ]
    last_var = "Nav"
    if extra_steps:
        lines[-1] += ","
        for idx, step in enumerate(extra_steps):
            comma = "," if idx < len(extra_steps) - 1 else ""
            lines.append(f"    {step}{comma}")
            last_var = step.split("=")[0].strip()
    lines.append(f"in")
    lines.append(f"    {last_var}")
    return "\n".join(f"\t\t\t\t{ln}" for ln in lines)


def _col_tmdl(
    name: str,
    source_col: str,
    data_type: str,
    *,
    is_hidden: bool = False,
    is_key: bool = False,
    summarize_by: str = "none",
    format_string: str | None = None,
    sort_by_column: str | None = None,
    data_category: str | None = None,
    table_seed: str = "",
) -> str:
    qname = f"'{name}'" if (" " in name or "-" in name or "%" in name) else name
    lines = [f"\tcolumn {qname}"]
    lines.append(f"\t\tdataType: {data_type}")
    if is_key:
        lines.append("\t\tisKey")
    if is_hidden:
        lines.append("\t\tisHidden")
    if format_string:
        lines.append(f"\t\tformatString: {format_string}")
    lines.append(f"\t\tlineageTag: {_guid(f'col.{table_seed}.{name}')}")
    lines.append(f"\t\tsummarizeBy: {summarize_by}")
    lines.append(f"\t\tsourceColumn: {source_col}")
    if sort_by_column:
        lines.append(f"\t\tsortByColumn: {sort_by_column}")
    if data_category:
        lines.append(f"\t\tdataCategory: {data_category}")
    lines.append("")
    lines.append("\t\tannotation SummarizationSetBy = Automatic")
    lines.append("")
    return "\n".join(lines)


def _table_tmdl(
    table_name: str,
    pg_item: str,
    columns: list[str],
    *,
    data_category: str | None = None,
    extra_m_steps: list[str] | None = None,
) -> str:
    header = [f"table {table_name}"]
    header.append(f"\tlineageTag: {_guid(f'tbl.{table_name}')}")
    if data_category:
        header.append(f"\tdataCategory: {data_category}")
    header.append("")
    body = "\n".join(columns)
    part = [
        f"\tpartition {table_name} = m",
        "\t\tmode: import",
        "\t\tsource =",
        _pg_m_partition(pg_item, extra_steps=extra_m_steps),
        "",
        "\tannotation PBI_ResultType = Table",
        "",
    ]
    return "\n".join(header) + body + "\n" + "\n".join(part)


def _measure_tmdl(
    name: str,
    expression: str,
    *,
    display_folder: str,
    format_string: str,
    description: str,
) -> str:
    desc_lines = [f"\t/// {description}"]
    expr_lines = expression.strip().splitlines()
    if len(expr_lines) == 1:
        decl = f"\tmeasure '{name}' = {expr_lines[0]}"
    else:
        decl = f"\tmeasure '{name}' =\n" + "\n".join(f"\t\t\t{ln}" for ln in expr_lines)
    return "\n".join(
        [
            *desc_lines,
            decl,
            f"\t\tformatString: {format_string}",
            f"\t\tdisplayFolder: {display_folder}",
            f"\t\tlineageTag: {_guid(f'msr.{name}')}",
            "",
        ]
    )


def _build_measures_table() -> str:
    bdt_fmt = '"৳"#,0.00;-"৳"#,0.00;"৳"0.00'
    int_fmt = "#,0"
    pct_fmt = "0.00%"
    dec2_fmt = "0.00"
    rating_fmt = "0.0000"

    measures = [
        # ---- 01 Executive KPIs ----
        _measure_tmdl(
            "Completed Orders",
            "CALCULATE(COUNTROWS(fact_order), fact_order[is_completed] = TRUE())",
            display_folder="01 Executive KPIs",
            format_string=int_fmt,
            description="Count of completed orders (authoritative order_status = completed).",
        ),
        _measure_tmdl(
            "Total Orders (All)",
            "COUNTROWS(fact_order)",
            display_folder="01 Executive KPIs",
            format_string=int_fmt,
            description="Total orders across all statuses (completed, in-flight, and cancelled).",
        ),
        _measure_tmdl(
            "In-Flight Orders",
            "CALCULATE(COUNTROWS(fact_order), fact_order[is_in_flight] = TRUE())",
            display_folder="01 Executive KPIs",
            format_string=int_fmt,
            description="Orders currently in non-terminal in-flight statuses (pending payments).",
        ),
        _measure_tmdl(
            "Cancelled Orders",
            "CALCULATE(COUNTROWS(fact_order), fact_order[is_cancelled] = TRUE())",
            display_folder="01 Executive KPIs",
            format_string=int_fmt,
            description="Orders with authoritative order_status = cancelled.",
        ),
        _measure_tmdl(
            "Order Completion Rate",
            "DIVIDE([Completed Orders], [Total Orders (All)])",
            display_folder="01 Executive KPIs",
            format_string=pct_fmt,
            description="Share of all orders reaching completed status.",
        ),
        _measure_tmdl(
            "Order Cancellation Rate",
            "DIVIDE([Cancelled Orders], [Total Orders (All)])",
            display_folder="01 Executive KPIs",
            format_string="0.0000%",
            description="Share of all orders in cancelled status.",
        ),
        _measure_tmdl(
            "Average Order Value",
            "DIVIDE([Net Merchandise Revenue], [Completed Orders])",
            display_folder="01 Executive KPIs",
            format_string=bdt_fmt,
            description="Completed-order Average Order Value based on Net Merchandise Revenue (BDT).",
        ),
        _measure_tmdl(
            "Average Order Value (Gross Billed)",
            "DIVIDE([Gross Customer Billed], [Completed Orders])",
            display_folder="01 Executive KPIs",
            format_string=bdt_fmt,
            description="Completed-order Average Order Value based on Gross Customer Billed (incl. delivery fee & VAT).",
        ),
        _measure_tmdl(
            "Units Sold",
            "CALCULATE(SUM(fact_order_item[quantity]), fact_order_item[is_completed_order] = TRUE())",
            display_folder="01 Executive KPIs",
            format_string=int_fmt,
            description="Total menu item units sold on completed orders (from fact_order_item).",
        ),
        _measure_tmdl(
            "Delivery Share %",
            'DIVIDE(CALCULATE([Completed Orders], fact_order[order_type] = "delivery"), [Completed Orders])',
            display_folder="01 Executive KPIs",
            format_string=pct_fmt,
            description="Share of completed orders fulfilled via delivery channel.",
        ),
        # ---- 02 Financial Pipeline ----
        _measure_tmdl(
            "Gross Item Value",
            "CALCULATE(SUM(fact_order[gross_item_value_bdt]), fact_order[is_completed] = TRUE())",
            display_folder="02 Financial Pipeline",
            format_string=bdt_fmt,
            description="Pre-discount gross menu value across completed orders (BDT).",
        ),
        _measure_tmdl(
            "Item Discounts",
            "CALCULATE(SUM(fact_order[item_discount_bdt]), fact_order[is_completed] = TRUE())",
            display_folder="02 Financial Pipeline",
            format_string=bdt_fmt,
            description="Item-level catalog discounts on completed orders (already deducted to form Order Subtotal).",
        ),
        _measure_tmdl(
            "Order Subtotal",
            "CALCULATE(SUM(fact_order[subtotal_bdt]), fact_order[is_completed] = TRUE())",
            display_folder="02 Financial Pipeline",
            format_string=bdt_fmt,
            description="Completed order subtotal = Gross Item Value - Item Discounts (BDT).",
        ),
        _measure_tmdl(
            "Coupon Discounts",
            "CALCULATE(SUM(fact_order[coupon_discount_bdt]), fact_order[is_completed] = TRUE())",
            display_folder="02 Financial Pipeline",
            format_string=bdt_fmt,
            description="Order-level coupon discounts on completed orders (incl. FREEDEL fixed 50 BDT discount).",
        ),
        _measure_tmdl(
            "Net Merchandise Revenue",
            "CALCULATE(SUM(fact_order[net_merchandise_revenue_bdt]), fact_order[is_completed] = TRUE())",
            display_folder="02 Financial Pipeline",
            format_string=bdt_fmt,
            description="Primary net food/beverage sales KPI = Order Subtotal - Coupon Discounts (BDT).",
        ),
        _measure_tmdl(
            "Delivery Fees",
            "CALCULATE(SUM(fact_order[delivery_fee_bdt]), fact_order[is_completed] = TRUE())",
            display_folder="02 Financial Pipeline",
            format_string=bdt_fmt,
            description="Delivery fees collected on completed delivery orders (capped at 60 BDT in Zones 3-5).",
        ),
        _measure_tmdl(
            "Net Operating Revenue",
            "CALCULATE(SUM(fact_order[net_operating_revenue_bdt]), fact_order[is_completed] = TRUE())",
            display_folder="02 Financial Pipeline",
            format_string=bdt_fmt,
            description="Pre-tax operating revenue = Net Merchandise Revenue + Delivery Fees (BDT).",
        ),
        _measure_tmdl(
            "VAT",
            "CALCULATE(SUM(fact_order[stored_vat_bdt]), fact_order[is_completed] = TRUE())",
            display_folder="02 Financial Pipeline",
            format_string=bdt_fmt,
            description="Authoritative stored 5% VAT from staging (never recomputed with ROUND).",
        ),
        _measure_tmdl(
            "Gross Customer Billed",
            "CALCULATE(SUM(fact_order[gross_customer_billed_bdt]), fact_order[is_completed] = TRUE())",
            display_folder="02 Financial Pipeline",
            format_string=bdt_fmt,
            description="Gross customer billed total on completed orders = Net Operating Revenue + VAT (reconciles to Paid Payments).",
        ),
        _measure_tmdl(
            "All-Orders Gross Billed",
            "SUM(fact_order[gross_customer_billed_bdt])",
            display_folder="02 Financial Pipeline",
            format_string=bdt_fmt,
            description="Gross billed across all 1,000,000 orders including in-flight and cancelled orders.",
        ),
        _measure_tmdl(
            "All-Orders Item Discounts",
            "SUM(fact_order[item_discount_bdt])",
            display_folder="02 Financial Pipeline",
            format_string=bdt_fmt,
            description="Item discounts across all 1,000,000 orders.",
        ),
        _measure_tmdl(
            "All-Orders Coupon Discounts",
            "SUM(fact_order[coupon_discount_bdt])",
            display_folder="02 Financial Pipeline",
            format_string=bdt_fmt,
            description="Coupon discounts across all 1,000,000 orders.",
        ),
        _measure_tmdl(
            "Avg Daily Net Merchandise Revenue",
            "DIVIDE([Net Merchandise Revenue], CALCULATE(DISTINCTCOUNT(fact_order[placed_date_key]), fact_order[is_completed] = TRUE()))",
            display_folder="02 Financial Pipeline",
            format_string=bdt_fmt,
            description="Average completed Net Merchandise Revenue per active order day (safe across partial months).",
        ),
        _measure_tmdl(
            "MoM Net Merchandise Growth %",
            """VAR IsCurrComplete =
    HASONEVALUE(dim_date[year_month])
        && MINX(dim_date, INT(dim_date[is_complete_order_month])) = 1
VAR PrevRev =
    CALCULATE(
        [Net Merchandise Revenue],
        DATEADD(dim_date[full_date], -1, MONTH)
    )
VAR IsPrevComplete =
    CALCULATE(
        MINX(dim_date, INT(dim_date[is_complete_order_month])),
        DATEADD(dim_date[full_date], -1, MONTH)
    ) = 1
RETURN
    IF(
        IsCurrComplete && IsPrevComplete && NOT ISBLANK(PrevRev) && PrevRev > 0,
        DIVIDE([Net Merchandise Revenue] - PrevRev, PrevRev),
        BLANK()
    )""",
            display_folder="02 Financial Pipeline",
            format_string=pct_fmt,
            description="Month-over-Month Net Merchandise growth restricted strictly to consecutive complete months (BLANK for partial Jan/Jun 2026).",
        ),
        # ---- 03 Product & Menu ----
        _measure_tmdl(
            "Product Gross Item Value",
            "CALCULATE(SUM(fact_order_item[gross_item_value_bdt]), fact_order_item[is_completed_order] = TRUE())",
            display_folder="03 Product & Menu",
            format_string=bdt_fmt,
            description="Item-grain completed Gross Item Value from fact_order_item (safe for product/category slicing).",
        ),
        _measure_tmdl(
            "Product Item Discounts",
            "CALCULATE(SUM(fact_order_item[item_discount_bdt]), fact_order_item[is_completed_order] = TRUE())",
            display_folder="03 Product & Menu",
            format_string=bdt_fmt,
            description="Item-grain completed Item Discounts from fact_order_item.",
        ),
        _measure_tmdl(
            "Product Line Subtotal",
            "CALCULATE(SUM(fact_order_item[line_subtotal_bdt]), fact_order_item[is_completed_order] = TRUE())",
            display_folder="03 Product & Menu",
            format_string=bdt_fmt,
            description="Item-grain completed Line Subtotal from fact_order_item (reconciles to Order Subtotal).",
        ),
        _measure_tmdl(
            "Product Order Lines",
            "CALCULATE(COUNTROWS(fact_order_item), fact_order_item[is_completed_order] = TRUE())",
            display_folder="03 Product & Menu",
            format_string=int_fmt,
            description="Count of completed order item lines.",
        ),
        _measure_tmdl(
            "Category Subtotal Share %",
            "DIVIDE([Product Line Subtotal], CALCULATE([Product Line Subtotal], ALL(dim_product)))",
            display_folder="03 Product & Menu",
            format_string=pct_fmt,
            description="Product share of total completed line subtotal across all products.",
        ),
        # ---- 04 Payments & Refunds ----
        _measure_tmdl(
            "Payment Amount",
            "SUM(fact_payment[payment_amount_bdt])",
            display_folder="04 Payments & Refunds",
            format_string=bdt_fmt,
            description="Total payment transaction amount in current filter context (all payment statuses).",
        ),
        _measure_tmdl(
            "Paid Payment Amount",
            "CALCULATE(SUM(fact_payment[payment_amount_bdt]), fact_payment[is_paid] = TRUE())",
            display_folder="04 Payments & Refunds",
            format_string=bdt_fmt,
            description="Settled paid payment amount (reconciles 0.00 BDT to completed Gross Customer Billed).",
        ),
        _measure_tmdl(
            "Pending Payment Amount",
            "CALCULATE(SUM(fact_payment[payment_amount_bdt]), fact_payment[is_pending] = TRUE())",
            display_folder="04 Payments & Refunds",
            format_string=bdt_fmt,
            description="Unpaid pending payment amount for in-flight orders.",
        ),
        _measure_tmdl(
            "Refunded Payment Amount",
            "CALCULATE(SUM(fact_payment[payment_amount_bdt]), fact_payment[is_refunded] = TRUE())",
            display_folder="04 Payments & Refunds",
            format_string=bdt_fmt,
            description="Payment amount for refunded transactions (never subtracted from Paid Payment Amount).",
        ),
        _measure_tmdl(
            "Refund Amount",
            "SUM(fact_payment[processed_refund_amount_bdt])",
            display_folder="04 Payments & Refunds",
            format_string=bdt_fmt,
            description="Total processed refund amount from pre-aggregated stg_refunds.",
        ),
        _measure_tmdl(
            "Payment Transactions",
            "COUNTROWS(fact_payment)",
            display_folder="04 Payments & Refunds",
            format_string=int_fmt,
            description="Count of payment transaction rows in fact_payment.",
        ),
        _measure_tmdl(
            "Digital Payment Share %",
            "DIVIDE(CALCULATE([Paid Payment Amount], dim_payment_method[is_digital_payment] = TRUE()), [Paid Payment Amount])",
            display_folder="04 Payments & Refunds",
            format_string=pct_fmt,
            description="Share of paid volume settled via card, mobile wallets (bKash/Nagad/Rocket), or gateway.",
        ),
        # ---- 05 Coupons & Discounts ----
        _measure_tmdl(
            "Coupon Redemptions (Completed)",
            "CALCULATE([Completed Orders], dim_coupon[is_unknown_sentinel] = FALSE())",
            display_folder="05 Coupons & Discounts",
            format_string=int_fmt,
            description="Actual completed orders redeeming a coupon (replaces stale coupons.used_count).",
        ),
        _measure_tmdl(
            "Coupon Redemptions (All)",
            "CALCULATE([Total Orders (All)], dim_coupon[is_unknown_sentinel] = FALSE())",
            display_folder="05 Coupons & Discounts",
            format_string=int_fmt,
            description="All orders redeeming a coupon across all statuses.",
        ),
        _measure_tmdl(
            "FREEDEL Dine-In Leakage (BDT)",
            "CALCULATE([Coupon Discounts], fact_order[dq_dine_in_freedel_coupon] = TRUE())",
            display_folder="05 Coupons & Discounts",
            format_string=bdt_fmt,
            description="Completed fixed 50.00 BDT FREEDEL coupon discounts applied to dine_in orders (0.00 BDT delivery fee).",
        ),
        _measure_tmdl(
            "Avg Coupon Discount",
            "DIVIDE([Coupon Discounts], [Coupon Redemptions (Completed)])",
            display_folder="05 Coupons & Discounts",
            format_string=bdt_fmt,
            description="Average coupon discount per completed coupon-redeemed order.",
        ),
        # ---- 06 Customer Feedback ----
        _measure_tmdl(
            "Review Count",
            "CALCULATE(COUNTROWS(fact_review), fact_review[is_completed_order_review] = TRUE())",
            display_folder="06 Customer Feedback",
            format_string=int_fmt,
            description="Count of product reviews linked to completed orders.",
        ),
        _measure_tmdl(
            "Review Count (All)",
            "COUNTROWS(fact_review)",
            display_folder="06 Customer Feedback",
            format_string=int_fmt,
            description="Total product reviews including non-completed-order reviews.",
        ),
        _measure_tmdl(
            "Non-Completed Order Reviews",
            "CALCULATE(COUNTROWS(fact_review), fact_review[dq_non_completed_order_review] = TRUE())",
            display_folder="06 Customer Feedback",
            format_string=int_fmt,
            description="Flagged reviews linked to in-flight or cancelled orders (33 rows).",
        ),
        _measure_tmdl(
            "Average Review Rating",
            "CALCULATE(AVERAGE(fact_review[rating]), fact_review[is_completed_order_review] = TRUE())",
            display_folder="06 Customer Feedback",
            format_string=rating_fmt,
            description="Mean rating (1-5 scale; simulated floor 3-5 stars) across completed-order reviews.",
        ),
        _measure_tmdl(
            "Low-Star Reviews (1-2 Star)",
            "CALCULATE(COUNTROWS(fact_review), fact_review[rating] IN {1, 2}) + 0",
            display_folder="06 Customer Feedback",
            format_string=int_fmt,
            description="Transparency counter proving 0 1-2 star reviews exist in the simulated dataset.",
        ),
    ]

    return "\n".join(
        [
            "table _Measures",
            f"\tlineageTag: {_guid('tbl._Measures')}",
            "",
            *measures,
            "\tcolumn _Placeholder",
            "\t\tdataType: int64",
            "\t\tisHidden",
            f"\t\tlineageTag: {_guid('col._Measures._Placeholder')}",
            "\t\tsummarizeBy: none",
            "\t\tsourceColumn: _Placeholder",
            "",
            "\tpartition _Measures = m",
            "\t\tmode: import",
            "\t\tsource =",
            '\t\t\t\tlet',
            '\t\t\t\t    Source = #table(type table [_Placeholder = Int64.Type], {{1}})',
            '\t\t\t\tin',
            '\t\t\t\t    Source',
            "",
            "\tannotation PBI_ResultType = Table",
            "",
        ]
    )


def _build_all_tables() -> dict[str, str]:
    bdt_fmt = '"৳"#,0.00;-"৳"#,0.00;"৳"0.00'
    tables: dict[str, str] = {}

    # 1. dim_date (Filtered to date_key > 0 so Mark as Date Table has 426 contiguous non-null dates!)
    tables["dim_date"] = _table_tmdl(
        "dim_date",
        "dim_date",
        [
            _col_tmdl("date_key", "date_key", "int64", is_hidden=True, table_seed="dim_date"),
            _col_tmdl("full_date", "full_date", "dateTime", is_key=True, format_string="yyyy-mm-dd", data_category="PaddedDateTableDates", table_seed="dim_date"),
            _col_tmdl("calendar_year", "calendar_year", "int64", table_seed="dim_date"),
            _col_tmdl("calendar_quarter", "calendar_quarter", "int64", table_seed="dim_date"),
            _col_tmdl("month_number", "month_number", "int64", is_hidden=True, table_seed="dim_date"),
            _col_tmdl("month_name", "month_name", "string", sort_by_column="month_number", table_seed="dim_date"),
            _col_tmdl("year_month", "year_month", "string", table_seed="dim_date"),
            _col_tmdl("week_of_year", "week_of_year", "int64", table_seed="dim_date"),
            _col_tmdl("day_of_month", "day_of_month", "int64", table_seed="dim_date"),
            _col_tmdl("day_of_week_iso", "day_of_week_iso", "int64", is_hidden=True, table_seed="dim_date"),
            _col_tmdl("day_name", "day_name", "string", sort_by_column="day_of_week_iso", table_seed="dim_date"),
            _col_tmdl("is_weekend", "is_weekend", "boolean", table_seed="dim_date"),
            _col_tmdl("is_holiday", "is_holiday", "boolean", table_seed="dim_date"),
            _col_tmdl("holiday_name", "holiday_name", "string", table_seed="dim_date"),
            _col_tmdl("is_complete_order_month", "is_complete_order_month", "boolean", table_seed="dim_date"),
        ],
        data_category="Time",
        extra_m_steps=[
            'FilteredCalendar = Table.SelectRows(Nav, each [date_key] > 0)',
            'Typed = Table.TransformColumnTypes(FilteredCalendar, {{"full_date", type date}})',
        ],
    )

    # 2. dim_restaurant
    tables["dim_restaurant"] = _table_tmdl(
        "dim_restaurant",
        "dim_restaurant",
        [
            _col_tmdl("restaurant_sk", "restaurant_sk", "int64", is_hidden=True, is_key=True, table_seed="dim_restaurant"),
            _col_tmdl("restaurant_code", "restaurant_code", "string", table_seed="dim_restaurant"),
            _col_tmdl("restaurant_name", "restaurant_name", "string", table_seed="dim_restaurant"),
            _col_tmdl("currency_code", "currency_code", "string", table_seed="dim_restaurant"),
            _col_tmdl("currency_symbol", "currency_symbol", "string", table_seed="dim_restaurant"),
            _col_tmdl("standard_vat_rate_pct", "standard_vat_rate_pct", "decimal", table_seed="dim_restaurant"),
            _col_tmdl("default_delivery_fee_bdt", "default_delivery_fee_bdt", "decimal", format_string=bdt_fmt, table_seed="dim_restaurant"),
            _col_tmdl("active_branch_count", "active_branch_count", "int64", table_seed="dim_restaurant"),
            _col_tmdl("is_single_brand_source", "is_single_brand_source", "boolean", table_seed="dim_restaurant"),
        ],
    )

    # 3. dim_branch
    tables["dim_branch"] = _table_tmdl(
        "dim_branch",
        "dim_branch",
        [
            _col_tmdl("branch_sk", "branch_sk", "int64", is_hidden=True, is_key=True, table_seed="dim_branch"),
            _col_tmdl("branch_bk", "branch_bk", "int64", is_hidden=True, table_seed="dim_branch"),
            _col_tmdl("restaurant_sk", "restaurant_sk", "int64", is_hidden=True, table_seed="dim_branch"),
            _col_tmdl("branch_name", "branch_name", "string", table_seed="dim_branch"),
            _col_tmdl("latitude", "latitude", "double", data_category="Latitude", table_seed="dim_branch"),
            _col_tmdl("longitude", "longitude", "double", data_category="Longitude", table_seed="dim_branch"),
            _col_tmdl("is_active", "is_active", "boolean", table_seed="dim_branch"),
            _col_tmdl("is_unknown_sentinel", "is_unknown_sentinel", "boolean", is_hidden=True, table_seed="dim_branch"),
        ],
    )

    # 4. dim_customer (Zero PII, surrogate only)
    tables["dim_customer"] = _table_tmdl(
        "dim_customer",
        "dim_customer",
        [
            _col_tmdl("customer_sk", "customer_sk", "int64", is_hidden=True, is_key=True, table_seed="dim_customer"),
            _col_tmdl("customer_code", "customer_code", "string", table_seed="dim_customer"),
            _col_tmdl("phone_verified", "phone_verified", "boolean", table_seed="dim_customer"),
            _col_tmdl("email_verified", "email_verified", "boolean", table_seed="dim_customer"),
            _col_tmdl("has_referrer", "has_referrer", "boolean", table_seed="dim_customer"),
            _col_tmdl("dq_orders_before_signup", "dq_orders_before_signup", "boolean", table_seed="dim_customer"),
            _col_tmdl("is_unknown_sentinel", "is_unknown_sentinel", "boolean", is_hidden=True, table_seed="dim_customer"),
        ],
    )

    # 5. dim_category
    tables["dim_category"] = _table_tmdl(
        "dim_category",
        "dim_category",
        [
            _col_tmdl("category_sk", "category_sk", "int64", is_hidden=True, is_key=True, table_seed="dim_category"),
            _col_tmdl("category_name", "category_name", "string", sort_by_column="display_order", table_seed="dim_category"),
            _col_tmdl("description", "description", "string", table_seed="dim_category"),
            _col_tmdl("display_order", "display_order", "int64", is_hidden=True, table_seed="dim_category"),
            _col_tmdl("is_active", "is_active", "boolean", table_seed="dim_category"),
        ],
    )

    # 6. dim_product
    tables["dim_product"] = _table_tmdl(
        "dim_product",
        "dim_product",
        [
            _col_tmdl("product_sk", "product_sk", "int64", is_hidden=True, is_key=True, table_seed="dim_product"),
            _col_tmdl("category_sk", "category_sk", "int64", is_hidden=True, table_seed="dim_product"),
            _col_tmdl("category_name", "category_name", "string", is_hidden=True, table_seed="dim_product"),
            _col_tmdl("product_name", "product_name", "string", table_seed="dim_product"),
            _col_tmdl("catalog_price_bdt", "catalog_price_bdt", "decimal", format_string=bdt_fmt, table_seed="dim_product"),
            _col_tmdl("discounted_price_bdt", "discounted_price_bdt", "decimal", format_string=bdt_fmt, table_seed="dim_product"),
            _col_tmdl("has_catalog_discount", "has_catalog_discount", "boolean", table_seed="dim_product"),
            _col_tmdl("is_seasonal", "is_seasonal", "boolean", table_seed="dim_product"),
            _col_tmdl("is_available", "is_available", "boolean", table_seed="dim_product"),
        ],
    )

    # 7. dim_payment_method
    tables["dim_payment_method"] = _table_tmdl(
        "dim_payment_method",
        "dim_payment_method",
        [
            _col_tmdl("payment_method_sk", "payment_method_sk", "int64", is_hidden=True, is_key=True, table_seed="dim_payment_method"),
            _col_tmdl("method_code", "method_code", "string", table_seed="dim_payment_method"),
            _col_tmdl("method_group", "method_group", "string", table_seed="dim_payment_method"),
            _col_tmdl("is_digital_payment", "is_digital_payment", "boolean", table_seed="dim_payment_method"),
        ],
    )

    # 8. dim_coupon
    tables["dim_coupon"] = _table_tmdl(
        "dim_coupon",
        "dim_coupon",
        [
            _col_tmdl("coupon_sk", "coupon_sk", "int64", is_hidden=True, is_key=True, table_seed="dim_coupon"),
            _col_tmdl("coupon_code", "coupon_code", "string", table_seed="dim_coupon"),
            _col_tmdl("title", "title", "string", table_seed="dim_coupon"),
            _col_tmdl("discount_type", "discount_type", "string", table_seed="dim_coupon"),
            _col_tmdl("discount_value_bdt", "discount_value_bdt", "decimal", format_string=bdt_fmt, table_seed="dim_coupon"),
            _col_tmdl("min_order_amount_bdt", "min_order_amount_bdt", "decimal", format_string=bdt_fmt, table_seed="dim_coupon"),
            _col_tmdl("max_discount_bdt", "max_discount_bdt", "decimal", format_string=bdt_fmt, table_seed="dim_coupon"),
            _col_tmdl("is_active", "is_active", "boolean", table_seed="dim_coupon"),
            _col_tmdl("is_freedel_coupon", "is_freedel_coupon", "boolean", table_seed="dim_coupon"),
            _col_tmdl("is_unknown_sentinel", "is_unknown_sentinel", "boolean", is_hidden=True, table_seed="dim_coupon"),
        ],
    )

    # 9. dim_delivery_zone
    tables["dim_delivery_zone"] = _table_tmdl(
        "dim_delivery_zone",
        "dim_delivery_zone",
        [
            _col_tmdl("zone_sk", "zone_sk", "int64", is_hidden=True, is_key=True, table_seed="dim_delivery_zone"),
            _col_tmdl("zone_name", "zone_name", "string", table_seed="dim_delivery_zone"),
            _col_tmdl("standard_delivery_fee_bdt", "standard_delivery_fee_bdt", "decimal", format_string=bdt_fmt, table_seed="dim_delivery_zone"),
            _col_tmdl("min_order_amount_bdt", "min_order_amount_bdt", "decimal", format_string=bdt_fmt, table_seed="dim_delivery_zone"),
            _col_tmdl("zone_estimated_minutes_ref", "zone_estimated_minutes_ref", "int64", table_seed="dim_delivery_zone"),
            _col_tmdl("is_active", "is_active", "boolean", table_seed="dim_delivery_zone"),
            _col_tmdl("is_unknown_sentinel", "is_unknown_sentinel", "boolean", is_hidden=True, table_seed="dim_delivery_zone"),
        ],
    )

    # 10. fact_order (Exact Fixed Decimal currency types on all 9 financial fields!)
    tables["fact_order"] = _table_tmdl(
        "fact_order",
        "fact_order",
        [
            _col_tmdl("order_id", "order_id", "int64", is_hidden=True, is_key=True, table_seed="fact_order"),
            _col_tmdl("placed_date_key", "placed_date_key", "int64", is_hidden=True, table_seed="fact_order"),
            _col_tmdl("completed_date_key", "completed_date_key", "int64", is_hidden=True, table_seed="fact_order"),
            _col_tmdl("branch_sk", "branch_sk", "int64", is_hidden=True, table_seed="fact_order"),
            _col_tmdl("customer_sk", "customer_sk", "int64", is_hidden=True, table_seed="fact_order"),
            _col_tmdl("zone_sk", "zone_sk", "int64", is_hidden=True, table_seed="fact_order"),
            _col_tmdl("coupon_sk", "coupon_sk", "int64", is_hidden=True, table_seed="fact_order"),
            _col_tmdl("order_type", "order_type", "string", table_seed="fact_order"),
            _col_tmdl("order_status", "order_status", "string", table_seed="fact_order"),
            _col_tmdl("is_completed", "is_completed", "boolean", is_hidden=True, table_seed="fact_order"),
            _col_tmdl("is_cancelled", "is_cancelled", "boolean", is_hidden=True, table_seed="fact_order"),
            _col_tmdl("is_in_flight", "is_in_flight", "boolean", is_hidden=True, table_seed="fact_order"),
            _col_tmdl("item_line_count", "item_line_count", "int64", is_hidden=True, table_seed="fact_order"),
            _col_tmdl("total_units", "total_units", "int64", is_hidden=True, table_seed="fact_order"),
            _col_tmdl("gross_item_value_bdt", "gross_item_value_bdt", "decimal", is_hidden=True, format_string=bdt_fmt, table_seed="fact_order"),
            _col_tmdl("item_discount_bdt", "item_discount_bdt", "decimal", is_hidden=True, format_string=bdt_fmt, table_seed="fact_order"),
            _col_tmdl("subtotal_bdt", "subtotal_bdt", "decimal", is_hidden=True, format_string=bdt_fmt, table_seed="fact_order"),
            _col_tmdl("coupon_discount_bdt", "coupon_discount_bdt", "decimal", is_hidden=True, format_string=bdt_fmt, table_seed="fact_order"),
            _col_tmdl("net_merchandise_revenue_bdt", "net_merchandise_revenue_bdt", "decimal", is_hidden=True, format_string=bdt_fmt, table_seed="fact_order"),
            _col_tmdl("delivery_fee_bdt", "delivery_fee_bdt", "decimal", is_hidden=True, format_string=bdt_fmt, table_seed="fact_order"),
            _col_tmdl("net_operating_revenue_bdt", "net_operating_revenue_bdt", "decimal", is_hidden=True, format_string=bdt_fmt, table_seed="fact_order"),
            _col_tmdl("stored_vat_bdt", "stored_vat_bdt", "decimal", is_hidden=True, format_string=bdt_fmt, table_seed="fact_order"),
            _col_tmdl("gross_customer_billed_bdt", "gross_customer_billed_bdt", "decimal", is_hidden=True, format_string=bdt_fmt, table_seed="fact_order"),
            _col_tmdl("dq_invalid_channel_status", "dq_invalid_channel_status", "boolean", table_seed="fact_order"),
            _col_tmdl("dq_delivery_fee_zone_mismatch", "dq_delivery_fee_zone_mismatch", "boolean", table_seed="fact_order"),
            _col_tmdl("dq_dine_in_freedel_coupon", "dq_dine_in_freedel_coupon", "boolean", table_seed="fact_order"),
        ],
        extra_m_steps=[
            'SelectedCols = Table.SelectColumns(Nav, {"order_id","placed_date_key","completed_date_key","branch_sk","customer_sk","zone_sk","coupon_sk","order_type","order_status","is_completed","is_cancelled","is_in_flight","item_line_count","total_units","gross_item_value_bdt","item_discount_bdt","subtotal_bdt","coupon_discount_bdt","net_merchandise_revenue_bdt","delivery_fee_bdt","net_operating_revenue_bdt","stored_vat_bdt","gross_customer_billed_bdt","dq_invalid_channel_status","dq_delivery_fee_zone_mismatch","dq_dine_in_freedel_coupon"})',
            'Typed = Table.TransformColumnTypes(SelectedCols, {{"gross_item_value_bdt", Currency.Type},{"item_discount_bdt", Currency.Type},{"subtotal_bdt", Currency.Type},{"coupon_discount_bdt", Currency.Type},{"net_merchandise_revenue_bdt", Currency.Type},{"delivery_fee_bdt", Currency.Type},{"net_operating_revenue_bdt", Currency.Type},{"stored_vat_bdt", Currency.Type},{"gross_customer_billed_bdt", Currency.Type}})',
        ],
    )

    # 11. fact_order_item
    tables["fact_order_item"] = _table_tmdl(
        "fact_order_item",
        "fact_order_item",
        [
            _col_tmdl("order_item_id", "order_item_id", "int64", is_hidden=True, is_key=True, table_seed="fact_order_item"),
            _col_tmdl("order_id", "order_id", "int64", is_hidden=True, table_seed="fact_order_item"),
            _col_tmdl("placed_date_key", "placed_date_key", "int64", is_hidden=True, table_seed="fact_order_item"),
            _col_tmdl("branch_sk", "branch_sk", "int64", is_hidden=True, table_seed="fact_order_item"),
            _col_tmdl("customer_sk", "customer_sk", "int64", is_hidden=True, table_seed="fact_order_item"),
            _col_tmdl("product_sk", "product_sk", "int64", is_hidden=True, table_seed="fact_order_item"),
            _col_tmdl("order_type", "order_type", "string", is_hidden=True, table_seed="fact_order_item"),
            _col_tmdl("is_completed_order", "is_completed_order", "boolean", is_hidden=True, table_seed="fact_order_item"),
            _col_tmdl("quantity", "quantity", "int64", is_hidden=True, table_seed="fact_order_item"),
            _col_tmdl("unit_price_bdt", "unit_price_bdt", "decimal", is_hidden=True, format_string=bdt_fmt, table_seed="fact_order_item"),
            _col_tmdl("gross_item_value_bdt", "gross_item_value_bdt", "decimal", is_hidden=True, format_string=bdt_fmt, table_seed="fact_order_item"),
            _col_tmdl("item_discount_bdt", "item_discount_bdt", "decimal", is_hidden=True, format_string=bdt_fmt, table_seed="fact_order_item"),
            _col_tmdl("line_subtotal_bdt", "line_subtotal_bdt", "decimal", is_hidden=True, format_string=bdt_fmt, table_seed="fact_order_item"),
        ],
        extra_m_steps=[
            'SelectedCols = Table.SelectColumns(Nav, {"order_item_id","order_id","placed_date_key","branch_sk","customer_sk","product_sk","order_type","is_completed_order","quantity","unit_price_bdt","gross_item_value_bdt","item_discount_bdt","line_subtotal_bdt"})',
            'Typed = Table.TransformColumnTypes(SelectedCols, {{"unit_price_bdt", Currency.Type},{"gross_item_value_bdt", Currency.Type},{"item_discount_bdt", Currency.Type},{"line_subtotal_bdt", Currency.Type}})',
        ],
    )

    # 12. fact_payment
    tables["fact_payment"] = _table_tmdl(
        "fact_payment",
        "fact_payment",
        [
            _col_tmdl("payment_id", "payment_id", "int64", is_hidden=True, is_key=True, table_seed="fact_payment"),
            _col_tmdl("order_id", "order_id", "int64", is_hidden=True, table_seed="fact_payment"),
            _col_tmdl("created_date_key", "created_date_key", "int64", is_hidden=True, table_seed="fact_payment"),
            _col_tmdl("paid_date_key", "paid_date_key", "int64", is_hidden=True, table_seed="fact_payment"),
            _col_tmdl("branch_sk", "branch_sk", "int64", is_hidden=True, table_seed="fact_payment"),
            _col_tmdl("customer_sk", "customer_sk", "int64", is_hidden=True, table_seed="fact_payment"),
            _col_tmdl("payment_method_sk", "payment_method_sk", "int64", is_hidden=True, table_seed="fact_payment"),
            _col_tmdl("payment_status", "payment_status", "string", table_seed="fact_payment"),
            _col_tmdl("payment_amount_bdt", "payment_amount_bdt", "decimal", is_hidden=True, format_string=bdt_fmt, table_seed="fact_payment"),
            _col_tmdl("processed_refund_amount_bdt", "processed_refund_amount_bdt", "decimal", is_hidden=True, format_string=bdt_fmt, table_seed="fact_payment"),
            _col_tmdl("refund_count", "refund_count", "int64", is_hidden=True, table_seed="fact_payment"),
            _col_tmdl("is_paid", "is_paid", "boolean", is_hidden=True, table_seed="fact_payment"),
            _col_tmdl("is_pending", "is_pending", "boolean", is_hidden=True, table_seed="fact_payment"),
            _col_tmdl("is_failed", "is_failed", "boolean", is_hidden=True, table_seed="fact_payment"),
            _col_tmdl("is_refunded", "is_refunded", "boolean", is_hidden=True, table_seed="fact_payment"),
        ],
        extra_m_steps=[
            'SelectedCols = Table.SelectColumns(Nav, {"payment_id","order_id","created_date_key","paid_date_key","branch_sk","customer_sk","payment_method_sk","payment_status","payment_amount_bdt","processed_refund_amount_bdt","refund_count","is_paid","is_pending","is_failed","is_refunded"})',
            'Typed = Table.TransformColumnTypes(SelectedCols, {{"payment_amount_bdt", Currency.Type},{"processed_refund_amount_bdt", Currency.Type}})',
        ],
    )

    # 13. fact_review
    tables["fact_review"] = _table_tmdl(
        "fact_review",
        "fact_review",
        [
            _col_tmdl("review_id", "review_id", "int64", is_hidden=True, is_key=True, table_seed="fact_review"),
            _col_tmdl("order_id", "order_id", "int64", is_hidden=True, table_seed="fact_review"),
            _col_tmdl("review_date_key", "review_date_key", "int64", is_hidden=True, table_seed="fact_review"),
            _col_tmdl("branch_sk", "branch_sk", "int64", is_hidden=True, table_seed="fact_review"),
            _col_tmdl("customer_sk", "customer_sk", "int64", is_hidden=True, table_seed="fact_review"),
            _col_tmdl("product_sk", "product_sk", "int64", is_hidden=True, table_seed="fact_review"),
            _col_tmdl("parent_order_status", "parent_order_status", "string", table_seed="fact_review"),
            _col_tmdl("rating", "rating", "int64", table_seed="fact_review"),
            _col_tmdl("has_comment", "has_comment", "boolean", table_seed="fact_review"),
            _col_tmdl("is_approved", "is_approved", "boolean", table_seed="fact_review"),
            _col_tmdl("is_completed_order_review", "is_completed_order_review", "boolean", table_seed="fact_review"),
            _col_tmdl("dq_non_completed_order_review", "dq_non_completed_order_review", "boolean", table_seed="fact_review"),
        ],
        extra_m_steps=[
            'SelectedCols = Table.SelectColumns(Nav, {"review_id","order_id","review_date_key","branch_sk","customer_sk","product_sk","parent_order_status","rating","has_comment","is_approved","is_completed_order_review","dq_non_completed_order_review"})',
        ],
    )

    # 14. _Measures table
    tables["_Measures"] = _build_measures_table()
    return tables


def _build_relationships_tmdl() -> str:
    rels = [
        # Dimension hierarchies (single unambiguous active paths)
        ("dim_branch", "restaurant_sk", "dim_restaurant", "restaurant_sk", True),
        ("dim_product", "category_sk", "dim_category", "category_sk", True),
        # fact_order -> conformed dims
        ("fact_order", "placed_date_key", "dim_date", "date_key", True),
        ("fact_order", "completed_date_key", "dim_date", "date_key", False),
        ("fact_order", "branch_sk", "dim_branch", "branch_sk", True),
        ("fact_order", "customer_sk", "dim_customer", "customer_sk", True),
        ("fact_order", "zone_sk", "dim_delivery_zone", "zone_sk", True),
        ("fact_order", "coupon_sk", "dim_coupon", "coupon_sk", True),
        # fact_order_item -> conformed dims
        ("fact_order_item", "placed_date_key", "dim_date", "date_key", True),
        ("fact_order_item", "branch_sk", "dim_branch", "branch_sk", True),
        ("fact_order_item", "customer_sk", "dim_customer", "customer_sk", True),
        ("fact_order_item", "product_sk", "dim_product", "product_sk", True),
        # fact_payment -> conformed dims
        ("fact_payment", "created_date_key", "dim_date", "date_key", True),
        ("fact_payment", "paid_date_key", "dim_date", "date_key", False),
        ("fact_payment", "branch_sk", "dim_branch", "branch_sk", True),
        ("fact_payment", "customer_sk", "dim_customer", "customer_sk", True),
        ("fact_payment", "payment_method_sk", "dim_payment_method", "payment_method_sk", True),
        # fact_review -> conformed dims
        ("fact_review", "review_date_key", "dim_date", "date_key", True),
        ("fact_review", "branch_sk", "dim_branch", "branch_sk", True),
        ("fact_review", "customer_sk", "dim_customer", "customer_sk", True),
        ("fact_review", "product_sk", "dim_product", "product_sk", True),
    ]
    blocks = []
    for ft, fc, tt, tc, active in rels:
        rid = _guid(f"rel.{ft}.{fc}.{tt}.{tc}")
        lines = [
            f"relationship {rid}",
            f"\tfromColumn: {ft}.{fc}",
            f"\ttoColumn: {tt}.{tc}",
        ]
        if not active:
            lines.append("\tisActive: false")
        lines.append("")
        blocks.append("\n".join(lines))
    return "\n".join(blocks)


def _col_ref(entity: str, prop: str) -> dict[str, Any]:
    return {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def _msr_ref(prop: str) -> dict[str, Any]:
    return {"Measure": {"Expression": {"SourceRef": {"Entity": "_Measures"}}, "Property": prop}}


def _visual_container(
    vid: str,
    x: int,
    y: int,
    w: int,
    h: int,
    z: int,
    visual_type: str,
    projections: dict[str, list[dict[str, Any]]],
    select_items: list[dict[str, Any]],
    from_entities: list[tuple[str, str]],
    *,
    title: str | None = None,
    objects: dict[str, Any] | None = None,
    vc_objects: dict[str, Any] | None = None,
    filters: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    sv: dict[str, Any] = {
        "visualType": visual_type,
        "projections": projections,
        "prototypeQuery": {
            "Version": 2,
            "From": [{"Name": alias, "Entity": entity, "Type": 0} for alias, entity in from_entities],
            "Select": select_items,
        },
        "drillFilterOtherVisuals": True,
    }
    if objects:
        sv["objects"] = objects
    base_vc: dict[str, Any] = {
        "background": [{"properties": {"color": {"solid": {"color": {"expr": {"Literal": {"Value": "'#FFFFFF'"}}}}}, "transparency": {"expr": {"Literal": {"Value": "0D"}}}}}],
        "border": [{"properties": {"show": {"expr": {"Literal": {"Value": "true"}}}, "color": {"solid": {"color": {"expr": {"Literal": {"Value": "'#E2E8F0'"}}}}}, "radius": {"expr": {"Literal": {"Value": "8D"}}}}}],
    }
    if title:
        base_vc["title"] = [
            {
                "properties": {
                    "show": {"expr": {"Literal": {"Value": "true"}}},
                    "text": {"expr": {"Literal": {"Value": f"'{title}'"}}},
                    "fontColor": {"solid": {"color": {"expr": {"Literal": {"Value": "'#0F172A'"}}}}},
                    "fontSize": {"expr": {"Literal": {"Value": "11D"}}},
                    "bold": {"expr": {"Literal": {"Value": "true"}}},
                }
            }
        ]
    if vc_objects:
        base_vc.update(vc_objects)
    sv["vcObjects"] = base_vc

    container: dict[str, Any] = {
        "x": x,
        "y": y,
        "z": z,
        "width": w,
        "height": h,
        "config": json.dumps({"name": vid, "layouts": [{"id": 0, "position": {"x": x, "y": y, "z": z, "width": w, "height": h, "tabOrder": z}}], "singleVisual": sv}),
        "filters": json.dumps(filters or []),
        "query": "",
        "dataTransforms": "",
    }
    return container


def _textbox(vid: str, x: int, y: int, w: int, h: int, z: int, heading: str, subtitle: str) -> dict[str, Any]:
    sv = {
        "visualType": "textbox",
        "drillFilterOtherVisuals": True,
        "objects": {
            "general": [
                {
                    "properties": {
                        "paragraphs": [
                            {"textRuns": [{"value": heading, "textStyle": {"fontWeight": "bold", "fontSize": "18pt", "color": "#FFFFFF"}}]},
                            {"textRuns": [{"value": subtitle, "textStyle": {"fontSize": "9.5pt", "color": "#CBD5E1"}}]},
                        ]
                    }
                }
            ]
        },
        "vcObjects": {
            "background": [{"properties": {"color": {"solid": {"color": {"expr": {"Literal": {"Value": "'#0F172A'"}}}}}, "transparency": {"expr": {"Literal": {"Value": "0D"}}}}}],
            "border": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
        },
    }
    return {
        "x": x,
        "y": y,
        "z": z,
        "width": w,
        "height": h,
        "config": json.dumps({"name": vid, "layouts": [{"id": 0, "position": {"x": x, "y": y, "z": z, "width": w, "height": h, "tabOrder": z}}], "singleVisual": sv}),
        "filters": "[]",
        "query": "",
        "dataTransforms": "",
    }


def _card(vid: str, x: int, y: int, w: int, h: int, z: int, measure_name: str, label: str) -> dict[str, Any]:
    return _visual_container(
        vid, x, y, w, h, z,
        "card",
        projections={"Values": [{"queryRef": f"_Measures.{measure_name}"}]},
        select_items=[{"Measure": {"Expression": {"SourceRef": {"Source": "m"}}, "Property": measure_name}, "Name": f"_Measures.{measure_name}"}],
        from_entities=[("m", "_Measures")],
        title=label,
        objects={
            "labels": [{"properties": {"fontSize": {"expr": {"Literal": {"Value": "20D"}}}, "color": {"solid": {"color": {"expr": {"Literal": {"Value": "'#0F172A'"}}}}}}}],
            "categoryLabels": [{"properties": {"show": {"expr": {"Literal": {"Value": "false"}}}}}],
        },
    )


def _bool_filter(entity: str, prop: str, value: bool = False) -> dict[str, Any]:
    """Return a clean Power BI visual-level boolean equality filter (e.g., exclude sentinel rows)."""
    val_lit = "true" if value else "false"
    return {
        "name": _guid(f"flt.{entity}.{prop}.{val_lit}"),
        "expression": _col_ref(entity, prop),
        "filter": {
            "Version": 2,
            "From": [{"Name": "f", "Entity": entity, "Type": 0}],
            "Where": [
                {
                    "Condition": {
                        "In": {
                            "Expressions": [
                                {"Column": {"Expression": {"SourceRef": {"Source": "f"}}, "Property": prop}}
                            ],
                            "Values": [[{"Literal": {"Value": val_lit}}]],
                        }
                    }
                }
            ],
        },
        "type": "Categorical",
        "howCreated": 1,
    }


def _slicer(
    vid: str, x: int, y: int, w: int, h: int, z: int, entity: str, col: str, title: str,
    *, filters: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return _visual_container(
        vid, x, y, w, h, z,
        "slicer",
        projections={"Values": [{"queryRef": f"{entity}.{col}"}]},
        select_items=[{"Column": {"Expression": {"SourceRef": {"Source": "e"}}, "Property": col}, "Name": f"{entity}.{col}"}],
        from_entities=[("e", entity)],
        title=title,
        objects={"data": [{"properties": {"mode": {"expr": {"Literal": {"Value": "'Dropdown'"}}}}}]},
        filters=filters,
    )


def _cat_chart(
    vid: str, x: int, y: int, w: int, h: int, z: int,
    visual_type: str, entity: str, col: str, measures: list[str], title: str,
    *, legend: tuple[str, str] | None = None, filters: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    from_list = [("e", entity), ("m", "_Measures")]
    selects: list[dict[str, Any]] = [
        {"Column": {"Expression": {"SourceRef": {"Source": "e"}}, "Property": col}, "Name": f"{entity}.{col}"}
    ]
    proj: dict[str, list[dict[str, Any]]] = {
        "Category": [{"queryRef": f"{entity}.{col}", "active": True}],
        "Y": [{"queryRef": f"_Measures.{m}"} for m in measures],
    }
    if legend:
        l_ent, l_col = legend
        l_alias = "e" if l_ent == entity else "l"
        if l_alias == "l":
            from_list.append(("l", l_ent))
        selects.append({"Column": {"Expression": {"SourceRef": {"Source": l_alias}}, "Property": l_col}, "Name": f"{l_ent}.{l_col}"})
        proj["Series"] = [{"queryRef": f"{l_ent}.{l_col}"}]
    for m in measures:
        selects.append({"Measure": {"Expression": {"SourceRef": {"Source": "m"}}, "Property": m}, "Name": f"_Measures.{m}"})
    return _visual_container(vid, x, y, w, h, z, visual_type, proj, selects, from_list, title=title, filters=filters)


def _table_visual(
    vid: str, x: int, y: int, w: int, h: int, z: int,
    cols: list[tuple[str, str]], measures: list[str], title: str,
    *, filters: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    entity_aliases: dict[str, str] = {}
    from_list: list[tuple[str, str]] = []
    selects: list[dict[str, Any]] = []
    proj_vals: list[dict[str, Any]] = []
    for idx, (ent, col) in enumerate(cols):
        if ent not in entity_aliases:
            alias = f"e{idx}"
            entity_aliases[ent] = alias
            from_list.append((alias, ent))
        alias = entity_aliases[ent]
        selects.append({"Column": {"Expression": {"SourceRef": {"Source": alias}}, "Property": col}, "Name": f"{ent}.{col}"})
        proj_vals.append({"queryRef": f"{ent}.{col}"})
    if measures:
        from_list.append(("m", "_Measures"))
        for m in measures:
            selects.append({"Measure": {"Expression": {"SourceRef": {"Source": "m"}}, "Property": m}, "Name": f"_Measures.{m}"})
            proj_vals.append({"queryRef": f"_Measures.{m}"})
    return _visual_container(vid, x, y, w, h, z, "tableEx", {"Values": proj_vals}, selects, from_list, title=title, filters=filters)


def _page(name_id: str, display_name: str, ordinal: int, visuals: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "name": name_id,
        "displayName": display_name,
        "ordinal": ordinal,
        "width": 1280,
        "height": 720,
        "displayOption": 1,
        "config": json.dumps({
            "objects": {
                "background": [{"properties": {"color": {"solid": {"color": {"expr": {"Literal": {"Value": "'#F8FAFC'"}}}}}, "transparency": {"expr": {"Literal": {"Value": "0D"}}}}}]
            }
        }),
        "filters": "[]",
        "visualContainers": visuals,
    }


def _build_report_json() -> dict[str, Any]:
    # Page 1: Executive Overview
    p1 = _page("ExecutiveOverview", "Executive Overview", 0, [
        _textbox("p1_hdr", 0, 0, 1280, 68, 0, "FoodPulse — Executive Overview", "Juice Corner BD (Simulated Dataset) | Completed-Order Scope | Currency: BDT (৳) | Jan & Jun 2026 Partial Months"),
        _slicer("p1_s1", 16, 78, 220, 56, 1, "dim_date", "year_month", "Month"),
        _slicer("p1_s2", 248, 78, 240, 56, 2, "dim_branch", "branch_name", "Branch", filters=[_bool_filter("dim_branch", "is_unknown_sentinel", False)]),
        _slicer("p1_s3", 500, 78, 220, 56, 3, "fact_order", "order_type", "Order Channel"),
        _slicer("p1_s4", 732, 78, 240, 56, 4, "dim_date", "is_complete_order_month", "Complete Month Only"),
        _card("p1_k1", 16, 146, 200, 96, 5, "Completed Orders", "Completed Orders"),
        _card("p1_k2", 226, 146, 200, 96, 6, "Net Merchandise Revenue", "Net Merchandise Revenue"),
        _card("p1_k3", 436, 146, 200, 96, 7, "Net Operating Revenue", "Net Operating Revenue"),
        _card("p1_k4", 646, 146, 200, 96, 8, "Gross Customer Billed", "Gross Customer Billed"),
        _card("p1_k5", 856, 146, 200, 96, 9, "Average Order Value", "Avg Order Value (Net)"),
        _card("p1_k6", 1066, 146, 198, 96, 10, "Average Review Rating", "Avg Rating (3-5★ Floor)"),
        _cat_chart("p1_c1", 16, 254, 760, 224, 11, "clusteredColumnChart", "dim_date", "year_month", ["Net Merchandise Revenue"], "Monthly Net Merchandise Revenue (BDT — Jan & Jun Partial 21d)"),
        _cat_chart("p1_c2", 788, 254, 476, 224, 12, "clusteredBarChart", "dim_branch", "branch_name", ["Net Merchandise Revenue"], "Net Merchandise Revenue by Branch"),
        _cat_chart("p1_c3", 16, 490, 420, 214, 13, "donutChart", "fact_order", "order_type", ["Completed Orders"], "Completed Orders by Channel"),
        _table_visual("p1_t1", 448, 490, 816, 214, 14, [("fact_order", "order_type"), ("fact_order", "order_status")], ["Total Orders (All)", "All-Orders Gross Billed"], "Order Volume & Status Breakdown (All 1,000,000 Orders)"),
    ])

    # Page 2: Sales & Revenue Analytics
    p2 = _page("SalesRevenue", "Sales & Revenue Analytics", 1, [
        _textbox("p2_hdr", 0, 0, 1280, 68, 0, "FoodPulse — Sales & Revenue Analytics", "9-Component Financial Waterfall | Authoritative Stored 5% VAT (Verbatim) | Guarded MoM Growth"),
        _slicer("p2_s1", 16, 78, 220, 56, 1, "dim_date", "year_month", "Month"),
        _slicer("p2_s2", 248, 78, 240, 56, 2, "dim_branch", "branch_name", "Branch", filters=[_bool_filter("dim_branch", "is_unknown_sentinel", False)]),
        _slicer("p2_s3", 500, 78, 220, 56, 3, "fact_order", "order_type", "Order Channel"),
        _card("p2_k1", 16, 146, 200, 92, 4, "Gross Item Value", "Gross Item Value"),
        _card("p2_k2", 226, 146, 200, 92, 5, "Item Discounts", "Item Discounts"),
        _card("p2_k3", 436, 146, 200, 92, 6, "Order Subtotal", "Order Subtotal"),
        _card("p2_k4", 646, 146, 200, 92, 7, "Coupon Discounts", "Coupon Discounts"),
        _card("p2_k5", 856, 146, 200, 92, 8, "Delivery Fees", "Delivery Fees"),
        _card("p2_k6", 1066, 146, 198, 92, 9, "VAT", "Stored VAT (5%)"),
        _cat_chart("p2_c1", 16, 250, 780, 220, 10, "areaChart", "dim_date", "full_date", ["Net Merchandise Revenue"], "Daily Completed Net Merchandise Revenue Trend (162 Active Days)"),
        _cat_chart("p2_c2", 808, 250, 456, 220, 11, "clusteredBarChart", "dim_delivery_zone", "zone_name", ["Delivery Fees"], "Delivery Fees by Zone (Ref Fee Capped at 60 BDT in Zones 3-5)", filters=[_bool_filter("dim_delivery_zone", "is_unknown_sentinel", False)]),
        _table_visual("p2_t1", 16, 482, 1248, 222, 12, [("dim_date", "year_month"), ("dim_date", "is_complete_order_month")], ["Completed Orders", "Gross Item Value", "Item Discounts", "Coupon Discounts", "Net Merchandise Revenue", "Delivery Fees", "VAT", "Gross Customer Billed", "Avg Daily Net Merchandise Revenue", "MoM Net Merchandise Growth %"], "Monthly Financial Pipeline & Guarded MoM Growth (NULL on Partial Boundary Months)"),
    ])

    # Page 3: Product & Category Analytics
    p3 = _page("ProductCategory", "Product & Category Analytics", 2, [
        _textbox("p3_hdr", 0, 0, 1280, 68, 0, "FoodPulse — Product & Category Analytics", "Strict Item-Grain Aggregation (fact_order_item) | Zero Order-Revenue Multiplication"),
        _slicer("p3_s1", 16, 78, 240, 56, 1, "dim_category", "category_name", "Category"),
        _slicer("p3_s2", 268, 78, 220, 56, 2, "dim_branch", "branch_name", "Branch", filters=[_bool_filter("dim_branch", "is_unknown_sentinel", False)]),
        _slicer("p3_s3", 500, 78, 220, 56, 3, "dim_date", "year_month", "Month"),
        _slicer("p3_s4", 732, 78, 200, 56, 4, "dim_product", "is_seasonal", "Seasonal Item"),
        _card("p3_k1", 16, 146, 300, 92, 5, "Product Gross Item Value", "Gross Item Value"),
        _card("p3_k2", 328, 146, 300, 92, 6, "Product Item Discounts", "Item Discounts"),
        _card("p3_k3", 640, 146, 300, 92, 7, "Product Line Subtotal", "Line Subtotal"),
        _card("p3_k4", 952, 146, 312, 92, 8, "Units Sold", "Completed Units Sold"),
        _cat_chart("p3_c1", 16, 250, 500, 220, 9, "clusteredBarChart", "dim_category", "category_name", ["Product Line Subtotal"], "Completed Line Subtotal by Category (BDT)"),
        _cat_chart("p3_c2", 528, 250, 736, 220, 10, "clusteredColumnChart", "dim_product", "product_name", ["Product Line Subtotal"], "Product Performance by Completed Line Subtotal (BDT)"),
        _table_visual("p3_t1", 16, 482, 1248, 222, 11, [("dim_category", "category_name"), ("dim_product", "product_name")], ["Units Sold", "Product Order Lines", "Product Gross Item Value", "Product Item Discounts", "Product Line Subtotal", "Category Subtotal Share %", "Average Review Rating"], "Complete 20-Product Menu Performance & Ratings (Item Grain + Separate Review Measure)"),
    ])

    # Page 4: Branch Performance
    p4 = _page("BranchPerformance", "Branch Performance", 3, [
        _textbox("p4_hdr", 0, 0, 1280, 68, 0, "FoodPulse — Branch Performance", "Juice Corner BD — Dhanmondi, Gulshan & Banani Operational Comparison"),
        _slicer("p4_s1", 16, 78, 240, 56, 1, "dim_date", "year_month", "Month"),
        _slicer("p4_s2", 268, 78, 240, 56, 2, "fact_order", "order_type", "Order Channel"),
        _card("p4_k1", 16, 146, 300, 92, 3, "Completed Orders", "Completed Orders"),
        _card("p4_k2", 328, 146, 300, 92, 4, "Net Merchandise Revenue", "Net Merchandise Revenue"),
        _card("p4_k3", 640, 146, 300, 92, 5, "Average Order Value", "Avg Order Value (Net)"),
        _card("p4_k4", 952, 146, 312, 92, 6, "Delivery Share %", "Delivery Share %"),
        _cat_chart("p4_c1", 16, 250, 580, 225, 7, "clusteredColumnChart", "dim_branch", "branch_name", ["Net Merchandise Revenue", "Delivery Fees"], "Branch Revenue & Delivery Fees Comparison (BDT)"),
        _cat_chart("p4_c2", 608, 250, 656, 225, 8, "lineChart", "dim_date", "year_month", ["Net Merchandise Revenue"], "Monthly Net Merchandise Revenue by Branch", legend=("dim_branch", "branch_name")),
        _table_visual("p4_t1", 16, 486, 1248, 218, 9, [("dim_branch", "branch_name")], ["Completed Orders", "Cancelled Orders", "Order Cancellation Rate", "Delivery Share %", "Net Merchandise Revenue", "Delivery Fees", "Gross Customer Billed", "Average Order Value", "Review Count", "Average Review Rating"], "Branch Executive Scorecard (Zero Multi-Fact Fan-Out)"),
    ])

    # Page 5: Payment & Coupon Analytics
    p5 = _page("PaymentCoupon", "Payment & Coupon Analytics", 4, [
        _textbox("p5_hdr", 0, 0, 1280, 68, 0, "FoodPulse — Payment & Coupon Analytics", "Payment Reconciliation (Paid vs Pending vs Refunded) & FREEDEL Channel Governance (50 BDT Fixed Discount)"),
        _slicer("p5_s1", 16, 78, 220, 56, 1, "dim_date", "year_month", "Month"),
        _slicer("p5_s2", 248, 78, 220, 56, 2, "dim_payment_method", "method_group", "Payment Group"),
        _slicer("p5_s3", 480, 78, 220, 56, 3, "dim_coupon", "coupon_code", "Coupon Code", filters=[_bool_filter("dim_coupon", "is_unknown_sentinel", False)]),
        _slicer("p5_s4", 712, 78, 220, 56, 4, "fact_order", "order_type", "Order Channel"),
        _card("p5_k1", 16, 146, 242, 92, 5, "Paid Payment Amount", "Paid Payments"),
        _card("p5_k2", 268, 146, 242, 92, 6, "Pending Payment Amount", "Pending Payments"),
        _card("p5_k3", 520, 146, 242, 92, 7, "Refund Amount", "Processed Refunds"),
        _card("p5_k4", 772, 146, 242, 92, 8, "Coupon Discounts", "Completed Coupon Discounts"),
        _card("p5_k5", 1024, 146, 240, 92, 9, "FREEDEL Dine-In Leakage (BDT)", "FREEDEL Dine-In Leakage"),
        _cat_chart("p5_c1", 16, 250, 610, 220, 10, "clusteredBarChart", "dim_payment_method", "method_code", ["Paid Payment Amount"], "Settled Paid Volume by Payment Method (BDT)"),
        _cat_chart("p5_c2", 638, 250, 626, 220, 11, "stackedBarChart", "dim_coupon", "coupon_code", ["Coupon Discounts"], "Coupon Discounts by Code & Order Channel (Highlights FREEDEL Dine-In)", legend=("fact_order", "order_type"), filters=[_bool_filter("dim_coupon", "is_unknown_sentinel", False)]),
        _table_visual("p5_t1", 16, 482, 580, 222, 12, [("dim_payment_method", "method_code"), ("fact_payment", "payment_status")], ["Payment Transactions", "Payment Amount", "Refund Amount"], "Payment & Refund Reconciliation by Method & Status"),
        _table_visual("p5_t2", 608, 482, 656, 222, 13, [("dim_coupon", "coupon_code"), ("fact_order", "order_type")], ["Coupon Redemptions (Completed)", "Coupon Discounts", "Avg Coupon Discount", "Delivery Fees", "Net Merchandise Revenue"], "Coupon Redemptions & Discount Impact (Actual Counts; Stale used_count Dropped)", filters=[_bool_filter("dim_coupon", "is_unknown_sentinel", False)]),
    ])

    # Page 6: Customer Feedback
    p6 = _page("CustomerFeedback", "Customer Feedback", 5, [
        _textbox("p6_hdr", 0, 0, 1280, 68, 0, "FoodPulse — Customer Feedback & Ratings", "Caveat: Simulated 3-5★ Rating Floor (Zero 1-2★ Reviews) & 33 Flagged Non-Completed-Order Reviews"),
        _slicer("p6_s1", 16, 78, 240, 56, 1, "dim_category", "category_name", "Category"),
        _slicer("p6_s2", 268, 78, 240, 56, 2, "dim_branch", "branch_name", "Branch", filters=[_bool_filter("dim_branch", "is_unknown_sentinel", False)]),
        _slicer("p6_s3", 520, 78, 240, 56, 3, "fact_review", "is_completed_order_review", "Completed Order Review"),
        _card("p6_k1", 16, 146, 300, 92, 4, "Review Count", "Completed-Order Reviews"),
        _card("p6_k2", 328, 146, 300, 92, 5, "Average Review Rating", "Average Rating (Completed)"),
        _card("p6_k3", 640, 146, 300, 92, 6, "Non-Completed Order Reviews", "Flagged Non-Completed Reviews"),
        _card("p6_k4", 952, 146, 312, 92, 7, "Low-Star Reviews (1-2 Star)", "1-2 Star Reviews (Synthetic Floor)"),
        _cat_chart("p6_c1", 16, 250, 480, 220, 8, "clusteredColumnChart", "fact_review", "rating", ["Review Count (All)"], "Rating Distribution (1-5 Scale — Confirms 3-5★ Floor)"),
        _cat_chart("p6_c2", 508, 250, 756, 220, 9, "clusteredBarChart", "dim_product", "product_name", ["Average Review Rating"], "Average Completed-Order Rating by Product"),
        _table_visual("p6_t1", 16, 482, 1248, 222, 10, [("dim_category", "category_name"), ("dim_product", "product_name")], ["Review Count", "Non-Completed Order Reviews", "Average Review Rating", "Low-Star Reviews (1-2 Star)"], "Product Feedback Summary (Strict Review Grain — Never Joined to fact_order Revenue)"),
    ])

    return {
        "config": json.dumps({
            "version": "5.59",
            "themeCollection": {
                "baseTheme": {"name": "CY24SU10", "version": "5.59", "type": 2},
                "customTheme": {"name": "FoodPulseTheme.json", "version": "5.59", "type": 1},
            },
            "activeSectionIndex": 0,
            "defaultDrillFilterOtherVisuals": True,
            "linguisticSchemaSyncVersion": 2,
            "settings": {"useNewFilterPaneExperience": True, "allowChangeFilterTypes": True},
        }),
        "layoutOptimization": 0,
        "resourcePackages": [
            {
                "resourcePackage": {
                    "disabled": False,
                    "items": [{"name": "FoodPulseTheme.json", "path": "FoodPulseTheme.json", "type": 202}],
                    "name": "RegisteredResources",
                    "type": 1,
                }
            }
        ],
        "sections": [p1, p2, p3, p4, p5, p6],
    }


def _build_theme_json() -> dict[str, Any]:
    return {
        "name": "FoodPulse Executive Theme",
        "dataColors": [
            "#0D9488",  # Primary Teal
            "#2563EB",  # Executive Blue
            "#D97706",  # Warm Amber
            "#475569",  # Slate
            "#059669",  # Emerald
            "#7C3AED",  # Muted Violet
            "#DC2626",  # Alert Red
            "#0891B2",  # Cyan
        ],
        "background": "#F8FAFC",
        "foreground": "#0F172A",
        "tableAccent": "#0D9488",
        "good": "#059669",
        "neutral": "#D97706",
        "bad": "#DC2626",
        "textClasses": {
            "callout": {"fontSize": 20, "fontFace": "Segoe UI Semibold", "color": "#0F172A"},
            "title": {"fontSize": 11, "fontFace": "Segoe UI Semibold", "color": "#0F172A"},
            "header": {"fontSize": 10, "fontFace": "Segoe UI Semibold", "color": "#334155"},
            "label": {"fontSize": 9, "fontFace": "Segoe UI", "color": "#475569"},
        },
        "visualStyles": {
            "*": {
                "*": {
                    "background": [{"color": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}],
                    "border": [{"show": True, "color": {"solid": {"color": "#E2E8F0"}}, "radius": 8}],
                    "visualHeader": [{"show": True}],
                }
            }
        },
    }


def build_pbip_project(powerbi_dir: Path = Path(r"D:\FoodPulse\powerbi")) -> Path:
    """Create the complete Power BI Project (FoodPulse.pbip + SemanticModel + Report)."""
    sm_dir = powerbi_dir / "FoodPulse.SemanticModel"
    sm_def = sm_dir / "definition"
    sm_tables = sm_def / "tables"
    sm_cultures = sm_def / "cultures"
    rep_dir = powerbi_dir / "FoodPulse.Report"
    res_dir = rep_dir / "StaticResources" / "RegisteredResources"

    for d in (powerbi_dir, sm_tables, sm_cultures, res_dir):
        d.mkdir(parents=True, exist_ok=True)

    # 1. Root FoodPulse.pbip
    pbip_path = powerbi_dir / "FoodPulse.pbip"
    pbip_path.write_text(
        json.dumps(
            {
                "version": "1.0",
                "artifacts": [{"report": {"path": "FoodPulse.Report"}}],
                "settings": {"enableAutoRecovery": True},
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    # 2. SemanticModel definition.pbism (TMDL v4.0)
    (sm_dir / "definition.pbism").write_text(
        json.dumps(
            {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json",
                "version": "4.0",
                "settings": {},
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    # 3. database.tmdl
    (sm_def / "database.tmdl").write_text(
        "database\n\tcompatibilityLevel: 1567\n",
        encoding="utf-8",
    )

    # 4. cultures/en-US.tmdl
    (sm_cultures / "en-US.tmdl").write_text("cultureInfo en-US\n", encoding="utf-8")

    # 5. tables/*.tmdl
    tables = _build_all_tables()
    for tname, tcontent in tables.items():
        (sm_tables / f"{tname}.tmdl").write_text(tcontent, encoding="utf-8")

    # 6. model.tmdl
    ref_lines = [f"ref table {t}" for t in tables.keys()]
    model_tmdl = "\n".join(
        [
            "model Model",
            "\tculture: en-US",
            "\tdefaultPowerBIDataSourceVersion: powerBI_V3",
            "\tdiscourageImplicitMeasures",
            "\tsourceQueryCulture: en-US",
            "\tdataAccessOptions",
            "\t\tlegacyRedirects",
            "\t\treturnErrorValuesAsNull",
            "",
            "\tannotation PBI_QueryOrder = " + json.dumps(list(tables.keys())),
            "\tannotation __PBI_TimeIntelligenceEnabled = 0",
            "",
            *ref_lines,
            "ref cultureInfo en-US",
            "",
        ]
    )
    (sm_def / "model.tmdl").write_text(model_tmdl, encoding="utf-8")

    # 7. relationships.tmdl
    (sm_def / "relationships.tmdl").write_text(_build_relationships_tmdl(), encoding="utf-8")

    # 8. Report definition.pbir (PBIR-Legacy v1.0 — universally supported without preview flag!)
    (rep_dir / "definition.pbir").write_text(
        json.dumps(
            {
                "version": "1.0",
                "datasetReference": {
                    "byPath": {"path": "../FoodPulse.SemanticModel"},
                    "byConnection": None,
                },
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    # 9. Theme & report.json
    (res_dir / "FoodPulseTheme.json").write_text(
        json.dumps(_build_theme_json(), indent=2) + "\n",
        encoding="utf-8",
    )
    (rep_dir / "report.json").write_text(
        json.dumps(_build_report_json(), indent=2) + "\n",
        encoding="utf-8",
    )
    return pbip_path


if __name__ == "__main__":
    out = build_pbip_project()
    print(f"Generated Power BI Project: {out}")
