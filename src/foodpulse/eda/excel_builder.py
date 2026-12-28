"""Phase 1 professional formula-driven Excel Business Analysis & Validation Workbook."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import openpyxl
import pandas as pd
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .config import Phase1Config

logger = logging.getLogger("foodpulse.eda.excel_builder")

NAVY_FILL = PatternFill("solid", fgColor="0F172A")
BLUE_HDR_FILL = PatternFill("solid", fgColor="1E3A8A")
SUB_FILL = PatternFill("solid", fgColor="E2E8F0")
ZEBRA_FILL = PatternFill("solid", fgColor="F8FAFC")
PASS_FILL = PatternFill("solid", fgColor="DCFCE7")
WARN_FILL = PatternFill("solid", fgColor="FEF3C7")

TITLE_FONT = Font(name="Calibri", size=14, bold=True, color="FFFFFF")
SECTION_FONT = Font(name="Calibri", size=11, bold=True, color="0F172A")
HDR_FONT = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
BOLD_FONT = Font(name="Calibri", size=10, bold=True, color="0F172A")
BODY_FONT = Font(name="Calibri", size=10, color="1E293B")
PASS_FONT = Font(name="Calibri", size=10, bold=True, color="166534")
WARN_FONT = Font(name="Calibri", size=10, bold=True, color="92400E")

THIN_BORDER = Border(
    left=Side(style="thin", color="CBD5E1"),
    right=Side(style="thin", color="CBD5E1"),
    top=Side(style="thin", color="CBD5E1"),
    bottom=Side(style="thin", color="CBD5E1"),
)

FMT_INT = "#,##0"
FMT_BDT = "#,##0.00"
FMT_PCT = "0.00%"
FMT_DEC = "0.00"


def _style_banner(ws, title: str, subtitle: str, max_col: int) -> None:
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max_col)
    c1 = ws.cell(row=1, column=1, value=title)
    c1.font = TITLE_FONT
    c1.fill = NAVY_FILL
    c1.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 28

    c2 = ws.cell(row=2, column=1, value=subtitle)
    c2.font = Font(name="Calibri", size=9.5, italic=True, color="334155")
    c2.fill = SUB_FILL
    c2.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 20


def _write_table(
    ws,
    df: pd.DataFrame,
    start_row: int,
    start_col: int = 1,
    num_formats: dict[str, str] | None = None,
    add_autofilter: bool = False,
) -> tuple[int, int]:
    """Write a DataFrame as a formatted Excel table and return (header_row, last_data_row)."""
    num_formats = num_formats or {}
    cols = list(df.columns)
    for j, col_name in enumerate(cols, start=start_col):
        cell = ws.cell(row=start_row, column=j, value=col_name)
        cell.font = HDR_FONT
        cell.fill = BLUE_HDR_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER
    ws.row_dimensions[start_row].height = 24

    for i, row_vals in enumerate(df.itertuples(index=False), start=start_row + 1):
        fill = ZEBRA_FILL if (i - start_row) % 2 == 0 else None
        for j, (col_name, val) in enumerate(zip(cols, row_vals), start=start_col):
            out_val = None if pd.isna(val) else val
            cell = ws.cell(row=i, column=j, value=out_val)
            cell.font = BODY_FONT
            cell.border = THIN_BORDER
            if fill is not None:
                cell.fill = fill
            if col_name in num_formats:
                cell.number_format = num_formats[col_name]
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif isinstance(out_val, (int, float)) and not isinstance(out_val, bool):
                cell.alignment = Alignment(horizontal="right", vertical="center")
            else:
                cell.alignment = Alignment(horizontal="left", vertical="center")

    last_row = start_row + len(df)
    if add_autofilter and len(df) > 0:
        end_col_ltr = get_column_letter(start_col + len(cols) - 1)
        start_col_ltr = get_column_letter(start_col)
        ws.auto_filter.ref = f"{start_col_ltr}{start_row}:{end_col_ltr}{last_row}"
    return start_row, last_row


def _autofit_columns(ws, max_width: int = 38) -> None:
    for col in ws.columns:
        col_letter = get_column_letter(col[0].column)
        best = 10
        for cell in col:
            if cell.row <= 2:
                continue
            val = "" if cell.value is None else str(cell.value)
            if val.startswith("="):
                best = max(best, 15)
            else:
                best = max(best, min(len(val) + 3, max_width))
        ws.column_dimensions[col_letter].width = best


def build_phase1_excel_workbook(config: Phase1Config, metrics: dict[str, Any] | None = None) -> Path:
    """Create the formatted, formula-reconciled Phase 1 Excel Business Analysis workbook."""
    config.ensure_output_dirs()
    ext = config.extracts_dir
    if metrics is None:
        metrics = json.loads((config.reports_dir / "phase_1_reconciliation_metrics.json").read_text(encoding="utf-8"))

    monthly = pd.read_csv(ext / "monthly_kpi_summary.csv")
    daily_bc = pd.read_csv(ext / "daily_branch_channel_summary.csv")
    branch_ch = pd.read_csv(ext / "branch_channel_summary.csv")
    cat_df = pd.read_csv(ext / "category_summary.csv")
    prod_df = pd.read_csv(ext / "product_summary.csv")
    prod_br = pd.read_csv(ext / "product_category_branch_summary.csv")
    pay_df = pd.read_csv(ext / "payment_summary.csv")
    coup_df = pd.read_csv(ext / "coupon_discount_summary.csv")
    dstack_df = pd.read_csv(ext / "discount_stacking_summary.csv")
    dz_df = pd.read_csv(ext / "delivery_zone_summary.csv")
    status_df = pd.read_csv(ext / "order_status_summary.csv")
    hd_df = pd.read_csv(ext / "hourly_dayofweek_summary.csv")
    rev_br = pd.read_csv(ext / "review_branch_summary.csv")
    cust_df = pd.read_csv(ext / "customer_distribution_summary.csv")

    p0_inv_path = config.phase0_reports_dir / "source_inventory.csv"
    p0_dq_path = config.phase0_reports_dir / "data_quality_results.csv"

    wb = openpyxl.Workbook()
    # Remove default sheet
    wb.remove(wb.active)

    # ==================================================================
    # SHEET 1: Executive_KPI_Summary (Live Excel Formulas + Reconciliation)
    # ==================================================================
    ws_exec = wb.create_sheet("Executive_KPI_Summary")
    _style_banner(
        ws_exec,
        "FoodPulse — Phase 1 Executive KPI Summary & Cross-Tool Reconciliation",
        "Simulated Dataset (Juice Corner BD | Currency: BDT ৳ | Window: 2026-01-11 to 2026-06-21 | Zero PII | Row-Limit Safe Extracts)",
        7,
    )

    ws_exec.cell(row=4, column=1, value="Core Financial & Operational KPI Reconciliation (Excel Formulas vs. Python Full-Table Totals)").font = SECTION_FONT
    exec_headers = ["KPI Name", "Grain / Scope", "Excel Formula Total", "Python Full-Table Total", "Difference (Excel - Python)", "Reconciliation Status", "Notes & Caveats"]
    for j, h in enumerate(exec_headers, 1):
        c = ws_exec.cell(row=5, column=j, value=h)
        c.font = HDR_FONT
        c.fill = BLUE_HDR_FILL
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = THIN_BORDER
    ws_exec.row_dimensions[5].height = 24

    # Sheet row coordinates (deterministic from below tables):
    # Sales_Analysis monthly table: header row 5, data rows 6..11 (6 months)
    #   Cols: A=year_month, B=active_days, C=completed_orders, D=gross_item_value_bdt,
    #         E=item_discounts_bdt, F=order_subtotal_bdt, G=coupon_discounts_bdt,
    #         H=net_merch_revenue_bdt, I=delivery_fees_bdt, J=net_oper_revenue_bdt,
    #         K=vat_tax_bdt, L=gross_billed_bdt
    # Order_Analysis status table: header row 5, data rows 6..(5+len(status_df)), col C=order_count, col K=gross_billed_bdt
    # Product_Category product table: header row 14, data rows 15..34 (20 products), col H=units_sold, col K=net_item_subtotal_bdt
    # Payment_Analysis payment table: header row 5, data rows 6..(5+len(pay_df)), col B=status, col D=total_amount_bdt
    status_end = 5 + len(status_df)
    pay_end = 5 + len(pay_df)
    prod_start = 15
    prod_end = 14 + len(prod_df)

    kpi_rows = [
        ("Total Orders (All Statuses)", "Order (all rows)", f"=SUM(Order_Analysis!C6:C{status_end})", metrics["total_orders"], FMT_INT, "Includes 999,950 completed + 40 in-flight + 10 cancelled"),
        ("Completed Orders", "Order (status='completed')", "=SUM(Sales_Analysis!C6:C11)", metrics["completed_orders"], FMT_INT, "Authoritative orders.status (reconciles 1:1 with paid payments)"),
        ("Gross Item Value (BDT)", "Order / Item (completed)", "=SUM(Sales_Analysis!D6:D11)", metrics["completed_gross_item_value_bdt"], FMT_BDT, "Pre-discount merchandise value = SUM(qty * unit_price)"),
        ("Item-Level Discounts (BDT)", "Order (completed)", "=SUM(Sales_Analysis!E6:E11)", metrics["completed_item_discounts_bdt"], FMT_BDT, "Already deducted from orders.subtotal — NEVER subtract twice"),
        ("Order Subtotal (BDT)", "Order / Item (completed)", "=SUM(Sales_Analysis!F6:F11)", metrics["completed_order_subtotal_bdt"], FMT_BDT, "Reconciles 100% to Product_Category SUM(net_item_subtotal_bdt)"),
        ("Product Table Subtotal Check (BDT)", "Item grain (20 products)", f"=SUM(Product_Category!K{prod_start}:K{prod_end})", metrics["completed_order_subtotal_bdt"], FMT_BDT, "Independent item-grain check against Order Subtotal"),
        ("Coupon Discounts (BDT)", "Order (completed)", "=SUM(Sales_Analysis!G6:G11)", metrics["completed_coupon_discounts_bdt"], FMT_BDT, "Separate order-level discount (never use stale coupons.used_count)"),
        ("Net Merchandise Revenue (BDT)", "Order (completed)", "=SUM(Sales_Analysis!H6:H11)", metrics["completed_net_merchandise_revenue_bdt"], FMT_BDT, "Excludes VAT & delivery fees; net of item + coupon discounts"),
        ("Delivery Fees Billed (BDT)", "Order (completed)", "=SUM(Sales_Analysis!I6:I11)", metrics["completed_delivery_fees_bdt"], FMT_BDT, "Strictly 50 or 60 BDT on delivery orders (matches zone table 38.5%)"),
        ("Net Operating Revenue (BDT)", "Order (completed)", "=SUM(Sales_Analysis!J6:J11)", metrics["completed_net_operating_revenue_bdt"], FMT_BDT, "Net Merchandise Revenue + Delivery Fees (excl. pass-through VAT)"),
        ("VAT Collected 5% (BDT)", "Order (completed)", "=SUM(Sales_Analysis!K6:K11)", metrics["completed_vat_tax_bdt"], FMT_BDT, "5.0% government VAT on Net Merchandise Revenue"),
        ("Gross Customer Billed Amount (BDT)", "Order (completed)", "=SUM(Sales_Analysis!L6:L11)", metrics["completed_gross_billed_bdt"], FMT_BDT, "Final completed checkout total including delivery fee & VAT"),
        ("Paid Payments Total (BDT)", "Payment (status='paid')", f'=SUMIF(Payment_Analysis!B6:B{pay_end},"paid",Payment_Analysis!D6:D{pay_end})', metrics["paid_payments_total_bdt"], FMT_BDT, "Reconciles 100% to Gross Customer Billed Amount (0 failed payments)"),
        ("AOV — Net Merchandise (BDT)", "Order (completed)", "=C13/C7", metrics["completed_aov_net_merch_bdt"], FMT_BDT, "Net Merchandise Revenue / Completed Orders"),
        ("AOV — Gross Billed (BDT)", "Order (completed)", "=C17/C7", metrics["completed_aov_gross_billed_bdt"], FMT_BDT, "Gross Customer Billed Amount / Completed Orders"),
        ("Total Unique Active Customers", "Customer (anonymized)", "=COUNTA(Customer_Uniformity!A6:A5005)", metrics["total_customers"], FMT_INT, "Artificially uniform (mean=200.0, std=13.87, Chi2 p=0.9739)"),
    ]

    for idx, (kname, grain, formula, py_val, fmt, note) in enumerate(kpi_rows, start=6):
        ws_exec.cell(row=idx, column=1, value=kname).font = BOLD_FONT
        ws_exec.cell(row=idx, column=2, value=grain).font = BODY_FONT
        c_xl = ws_exec.cell(row=idx, column=3, value=formula)
        c_xl.number_format = fmt
        c_xl.font = BOLD_FONT
        c_py = ws_exec.cell(row=idx, column=4, value=py_val)
        c_py.number_format = fmt
        c_py.font = BODY_FONT
        c_diff = ws_exec.cell(row=idx, column=5, value=f"=ROUND(C{idx}-D{idx},2)")
        c_diff.number_format = FMT_BDT
        c_diff.font = BODY_FONT
        c_st = ws_exec.cell(row=idx, column=6, value=f'=IF(ABS(E{idx})<=0.02,"PASS","CHECK")')
        c_st.font = PASS_FONT
        c_st.fill = PASS_FILL
        c_st.alignment = Alignment(horizontal="center")
        ws_exec.cell(row=idx, column=7, value=note).font = BODY_FONT
        for col_i in range(1, 8):
            ws_exec.cell(row=idx, column=col_i).border = THIN_BORDER

    # Template section for future Phases 4 & 5 reconciliation
    r_tpl = 6 + len(kpi_rows) + 2
    ws_exec.cell(row=r_tpl, column=1, value="Cross-Phase Reconciliation Tracker (Populated in Phase 1; SQL & Power BI Reserved for Phases 4–5)").font = SECTION_FONT
    tpl_hdr = ["Metric", "Phase 0 Audit", "Phase 1 Python", "Phase 1 Excel", "Phase 4 SQL (Pending)", "Phase 5 Power BI (Pending)", "Status"]
    for j, h in enumerate(tpl_hdr, 1):
        c = ws_exec.cell(row=r_tpl + 1, column=j, value=h)
        c.font = HDR_FONT
        c.fill = BLUE_HDR_FILL
        c.border = THIN_BORDER
    tpl_items = [
        ("Completed Orders", 999950, "=D7", "=C7", "Pending Phase 4", "Pending Phase 5", "Phase 1 Reconciled"),
        ("Net Merchandise Revenue (BDT)", 1062487854.00, "=D13", "=C13", "Pending Phase 4", "Pending Phase 5", "Phase 1 Reconciled"),
        ("Gross Customer Billed (BDT)", 1147560246.47, "=D17", "=C17", "Pending Phase 4", "Pending Phase 5", "Phase 1 Reconciled"),
    ]
    for offset, vals in enumerate(tpl_items, start=r_tpl + 2):
        for j, v in enumerate(vals, 1):
            c = ws_exec.cell(row=offset, column=j, value=v)
            c.font = BODY_FONT
            c.border = THIN_BORDER
            if j in (2, 3, 4):
                c.number_format = FMT_INT if offset == r_tpl + 2 else FMT_BDT
    ws_exec.freeze_panes = "A6"
    _autofit_columns(ws_exec, max_width=52)

    # ==================================================================
    # SHEET 2: Sales_Analysis (Monthly KPIs + Daily×Branch×Channel Extract + Chart)
    # ==================================================================
    ws_sales = wb.create_sheet("Sales_Analysis")
    _style_banner(
        ws_sales,
        "FoodPulse — Sales & Revenue Trend Analysis (Monthly & Daily Extracts)",
        "Completed orders only (N=999,950). Note: 2026-01 (21d) and 2026-06 (21d) are partial boundary months — exclude from raw MoM growth.",
        14,
    )
    ws_sales.cell(row=4, column=1, value="1. Monthly KPI Summary (Jan–Jun 2026)").font = SECTION_FONT
    m_cols = [
        "year_month", "active_days", "completed_orders", "gross_item_value_bdt",
        "item_discounts_bdt", "order_subtotal_bdt", "coupon_discounts_bdt",
        "net_merch_revenue_bdt", "delivery_fees_bdt", "net_oper_revenue_bdt",
        "vat_tax_bdt", "gross_billed_bdt", "is_complete_order_month", "avg_daily_net_merch_bdt",
    ]
    m_fmts = {c: FMT_BDT for c in m_cols if c.endswith("_bdt")}
    m_fmts.update({"active_days": FMT_INT, "completed_orders": FMT_INT})
    _, m_end = _write_table(ws_sales, monthly[m_cols], start_row=5, num_formats=m_fmts)

    # Totals row for Monthly table
    tot_r = m_end + 1
    ws_sales.cell(row=tot_r, column=1, value="TOTAL").font = BOLD_FONT
    for col_i in range(2, 13):
        ltr = get_column_letter(col_i)
        c = ws_sales.cell(row=tot_r, column=col_i, value=f"=SUM({ltr}6:{ltr}{m_end})")
        c.font = BOLD_FONT
        c.fill = SUB_FILL
        c.border = THIN_BORDER
        c.number_format = FMT_INT if col_i in (2, 3) else FMT_BDT
    ws_sales.cell(row=tot_r, column=1).fill = SUB_FILL
    ws_sales.cell(row=tot_r, column=1).border = THIN_BORDER

    # Native Excel Bar Chart of Monthly Net Merchandise Revenue
    chart_m = BarChart()
    chart_m.title = "Monthly Net Merchandise Revenue (BDT)"
    chart_m.y_axis.title = "BDT"
    chart_m.x_axis.title = "Year-Month"
    data_ref = Reference(ws_sales, min_col=8, min_row=5, max_row=m_end)
    cats_ref = Reference(ws_sales, min_col=1, min_row=6, max_row=m_end)
    chart_m.add_data(data_ref, titles_from_data=True)
    chart_m.set_categories(cats_ref)
    chart_m.legend = None
    chart_m.width = 16
    chart_m.height = 9
    ws_sales.add_chart(chart_m, "A14")

    # Daily × Branch × Channel extract (972 rows — well inside Excel limits, filterable!)
    d_start = 31
    ws_sales.cell(row=d_start - 1, column=1, value="2. Daily × Branch × Channel Validation Extract (972 Rows — AutoFilter Enabled)").font = SECTION_FONT
    d_cols = [
        "order_date", "year_month", "branch_name", "order_type", "is_complete_order_month",
        "total_orders", "completed_orders", "completed_order_subtotal_bdt",
        "completed_coupon_discounts_bdt", "completed_net_merch_revenue_bdt",
        "completed_delivery_fees_bdt", "completed_vat_tax_bdt", "completed_gross_billed_bdt",
    ]
    d_fmts = {c: FMT_BDT for c in d_cols if c.endswith("_bdt")}
    d_fmts.update({"total_orders": FMT_INT, "completed_orders": FMT_INT})
    _write_table(ws_sales, daily_bc[d_cols], start_row=d_start, num_formats=d_fmts, add_autofilter=True)
    ws_sales.freeze_panes = "A6"
    _autofit_columns(ws_sales)

    # ==================================================================
    # SHEET 3: Branch_Performance
    # ==================================================================
    ws_br = wb.create_sheet("Branch_Performance")
    _style_banner(
        ws_br,
        "FoodPulse — Branch & Channel Performance Analysis (3 Dhaka Branches)",
        f"Statistical Parity Note: Branch order uniformity Chi2 p={metrics['statistical_tests']['branch_order_uniformity_p']:.4f}; Net Merch AOV ANOVA p={metrics['statistical_tests']['branch_net_merch_aov_anova_p']:.4f}.",
        12,
    )
    ws_br.cell(row=4, column=1, value="1. Branch × Channel Performance Breakdown (Completed Orders)").font = SECTION_FONT
    bc_cols = [
        "branch_name", "order_type", "completed_orders", "gross_item_value_bdt",
        "item_discounts_bdt", "coupon_discounts_bdt", "net_merch_revenue_bdt",
        "delivery_fees_bdt", "vat_tax_bdt", "gross_billed_bdt",
        "aov_net_merch_bdt", "aov_gross_billed_bdt",
    ]
    bc_fmts = {c: FMT_BDT for c in bc_cols if c.endswith("_bdt")}
    bc_fmts["completed_orders"] = FMT_INT
    _, bc_end = _write_table(ws_br, branch_ch[bc_cols], start_row=5, num_formats=bc_fmts, add_autofilter=True)

    # Formula-driven Branch Rollup via SUMIFS
    ws_br.cell(row=bc_end + 3, column=1, value="2. Branch Total Rollup (Dynamic Excel SUMIFS)").font = SECTION_FONT
    r_hdr = bc_end + 4
    br_hdrs = ["Branch Name", "Completed Orders", "Net Merchandise Revenue (BDT)", "Gross Billed Amount (BDT)", "Net Merch AOV (BDT)", "Revenue Share"]
    for j, h in enumerate(br_hdrs, 1):
        c = ws_br.cell(row=r_hdr, column=j, value=h)
        c.font = HDR_FONT
        c.fill = BLUE_HDR_FILL
        c.border = THIN_BORDER
    branch_names = sorted(branch_ch["branch_name"].unique().tolist())
    r_tot_br = r_hdr + len(branch_names) + 1
    for i, bname in enumerate(branch_names, start=r_hdr + 1):
        ws_br.cell(row=i, column=1, value=bname).font = BOLD_FONT
        c2 = ws_br.cell(row=i, column=2, value=f'=SUMIFS($C$6:$C${bc_end},$A$6:$A${bc_end},A{i})')
        c2.number_format = FMT_INT
        c3 = ws_br.cell(row=i, column=3, value=f'=SUMIFS($G$6:$G${bc_end},$A$6:$A${bc_end},A{i})')
        c3.number_format = FMT_BDT
        c4 = ws_br.cell(row=i, column=4, value=f'=SUMIFS($J$6:$J${bc_end},$A$6:$A${bc_end},A{i})')
        c4.number_format = FMT_BDT
        c5 = ws_br.cell(row=i, column=5, value=f"=C{i}/B{i}")
        c5.number_format = FMT_BDT
        c6 = ws_br.cell(row=i, column=6, value=f"=C{i}/$C${r_tot_br}")
        c6.number_format = FMT_PCT
        for col_i in range(1, 7):
            ws_br.cell(row=i, column=col_i).border = THIN_BORDER
    ws_br.cell(row=r_tot_br, column=1, value="TOTAL").font = BOLD_FONT
    for col_i, fmt in [(2, FMT_INT), (3, FMT_BDT), (4, FMT_BDT)]:
        ltr = get_column_letter(col_i)
        c = ws_br.cell(row=r_tot_br, column=col_i, value=f"=SUM({ltr}{r_hdr+1}:{ltr}{r_tot_br-1})")
        c.font = BOLD_FONT
        c.number_format = fmt
        c.fill = SUB_FILL
        c.border = THIN_BORDER
    ws_br.cell(row=r_tot_br, column=5, value=f"=C{r_tot_br}/B{r_tot_br}").number_format = FMT_BDT
    ws_br.cell(row=r_tot_br, column=6, value=f"=SUM(F{r_hdr+1}:F{r_tot_br-1})").number_format = FMT_PCT
    for col_i in (1, 5, 6):
        ws_br.cell(row=r_tot_br, column=col_i).fill = SUB_FILL
        ws_br.cell(row=r_tot_br, column=col_i).border = THIN_BORDER
        ws_br.cell(row=r_tot_br, column=col_i).font = BOLD_FONT

    chart_br = BarChart()
    chart_br.title = "Net Merchandise Revenue by Branch (BDT)"
    chart_br.add_data(Reference(ws_br, min_col=3, min_row=r_hdr, max_row=r_tot_br - 1), titles_from_data=True)
    chart_br.set_categories(Reference(ws_br, min_col=1, min_row=r_hdr + 1, max_row=r_tot_br - 1))
    chart_br.legend = None
    chart_br.width = 14
    chart_br.height = 8
    ws_br.add_chart(chart_br, f"H{r_hdr}")
    ws_br.freeze_panes = "A6"
    _autofit_columns(ws_br)

    # ==================================================================
    # SHEET 4: Product_Category (Strict Item Grain — 5 Categories + 20 Products + 60 Branch×Product)
    # ==================================================================
    ws_prod = wb.create_sheet("Product_Category")
    _style_banner(
        ws_prod,
        "FoodPulse — Menu, Category & Product Analysis (Strict Item Grain)",
        "Aggregated from 2,498,660 order_items lines (completed orders only). Order-level totals are NEVER joined here to prevent 2.995x double counting.",
        13,
    )
    ws_prod.cell(row=4, column=1, value="1. Category Summary (5 Categories)").font = SECTION_FONT
    c_cols = ["category_name", "product_count", "order_lines", "units_sold", "gross_item_value_bdt", "item_discounts_bdt", "net_item_subtotal_bdt", "item_discount_rate_pct", "revenue_share_pct", "units_share_pct"]
    c_fmts = {c: FMT_BDT for c in c_cols if c.endswith("_bdt")}
    c_fmts.update({"product_count": FMT_INT, "order_lines": FMT_INT, "units_sold": FMT_INT, "item_discount_rate_pct": FMT_DEC, "revenue_share_pct": FMT_DEC, "units_share_pct": FMT_DEC})
    _, cat_end = _write_table(ws_prod, cat_df[c_cols], start_row=5, num_formats=c_fmts)

    ws_prod.cell(row=13, column=1, value="2. All 20 Products Ranked by Net Item Subtotal").font = SECTION_FONT
    p_cols = ["product_id", "product_name", "category_name", "price", "discounted_price", "is_seasonal", "order_lines", "units_sold", "gross_item_value_bdt", "item_discounts_bdt", "net_item_subtotal_bdt", "item_discount_rate_pct", "revenue_share_pct"]
    p_fmts = {c: FMT_BDT for c in p_cols if c.endswith("_bdt") or c in ("price", "discounted_price")}
    p_fmts.update({"product_id": FMT_INT, "order_lines": FMT_INT, "units_sold": FMT_INT, "item_discount_rate_pct": FMT_DEC, "revenue_share_pct": FMT_DEC})
    _, p_end = _write_table(ws_prod, prod_df[p_cols], start_row=14, num_formats=p_fmts)

    # Product total check row
    p_tot = p_end + 1
    ws_prod.cell(row=p_tot, column=2, value="TOTAL (ALL 20 PRODUCTS)").font = BOLD_FONT
    for col_i, fmt in [(7, FMT_INT), (8, FMT_INT), (9, FMT_BDT), (10, FMT_BDT), (11, FMT_BDT)]:
        ltr = get_column_letter(col_i)
        c = ws_prod.cell(row=p_tot, column=col_i, value=f"=SUM({ltr}15:{ltr}{p_end})")
        c.font = BOLD_FONT
        c.number_format = fmt
        c.fill = SUB_FILL
        c.border = THIN_BORDER

    chart_cat = BarChart()
    chart_cat.title = "Net Item Sales by Category (BDT)"
    chart_cat.add_data(Reference(ws_prod, min_col=7, min_row=5, max_row=cat_end), titles_from_data=True)
    chart_cat.set_categories(Reference(ws_prod, min_col=1, min_row=6, max_row=cat_end))
    chart_cat.legend = None
    chart_cat.width = 14
    chart_cat.height = 8
    ws_prod.add_chart(chart_cat, "O4")

    # Branch × Product detail (60 rows)
    pb_start = p_tot + 3
    ws_prod.cell(row=pb_start - 1, column=1, value="3. Branch × Product Detail (60 Rows — AutoFilter Enabled)").font = SECTION_FONT
    pb_cols = ["branch_name", "category_name", "product_name", "order_lines", "units_sold", "gross_item_value_bdt", "item_discounts_bdt", "net_item_subtotal_bdt", "item_discount_rate_pct"]
    pb_fmts = {c: FMT_BDT for c in pb_cols if c.endswith("_bdt")}
    pb_fmts.update({"order_lines": FMT_INT, "units_sold": FMT_INT, "item_discount_rate_pct": FMT_DEC})
    _write_table(ws_prod, prod_br[pb_cols], start_row=pb_start, num_formats=pb_fmts, add_autofilter=True)
    ws_prod.freeze_panes = "A6"
    _autofit_columns(ws_prod)

    # ==================================================================
    # SHEET 5: Payment_Analysis
    # ==================================================================
    ws_pay = wb.create_sheet("Payment_Analysis")
    _style_banner(
        ws_pay,
        "FoodPulse — Payment Method & Settlement Analysis (1,000,000 Transactions)",
        f"Payment uniformity Chi2 p={metrics['statistical_tests']['payment_method_uniformity_p']:.4f}; 0 failed payments; 10 refunded payments match 10 cancelled orders 100%.",
        6,
    )
    ws_pay.cell(row=4, column=1, value="1. Payment Transactions by Method & Status").font = SECTION_FONT
    pay_cols = ["method", "status", "payment_count", "total_amount_bdt", "avg_amount_bdt", "share_of_payments_pct"]
    pay_fmts = {"payment_count": FMT_INT, "total_amount_bdt": FMT_BDT, "avg_amount_bdt": FMT_BDT, "share_of_payments_pct": FMT_DEC}
    _, pe = _write_table(ws_pay, pay_df[pay_cols], start_row=5, num_formats=pay_fmts, add_autofilter=True)
    ws_pay.cell(row=pe + 1, column=1, value="TOTAL").font = BOLD_FONT
    ws_pay.cell(row=pe + 1, column=3, value=f"=SUM(C6:C{pe})").number_format = FMT_INT
    ws_pay.cell(row=pe + 1, column=4, value=f"=SUM(D6:D{pe})").number_format = FMT_BDT
    for col_i in (1, 3, 4):
        ws_pay.cell(row=pe + 1, column=col_i).font = BOLD_FONT
        ws_pay.cell(row=pe + 1, column=col_i).fill = SUB_FILL
        ws_pay.cell(row=pe + 1, column=col_i).border = THIN_BORDER

    # Coupon & Discount Stacking + Delivery Zone Fee Mismatch on dedicated sheet
    ws_cd = wb.create_sheet("Coupon_&_Delivery_Fees")
    _style_banner(
        ws_cd,
        "FoodPulse — Coupon Usage, Discount Stacking & Delivery Fee Mismatch Investigation",
        "Observational analysis only (no causal lift claims). Delivery fee investigation compares orders.delivery_fee vs. delivery_zones.delivery_fee objectively.",
        11,
    )
    ws_cd.cell(row=4, column=1, value="1. Non-Overlapping Discount Stacking Tiers (Completed Orders)").font = SECTION_FONT
    ds_cols = ["discount_tier", "completed_orders", "order_share_pct", "gross_item_value_bdt", "item_discounts_bdt", "coupon_discounts_bdt", "net_merch_revenue_bdt", "avg_gross_item_bdt", "effective_discount_rate_pct"]
    ds_fmts = {c: FMT_BDT for c in ds_cols if c.endswith("_bdt")}
    ds_fmts.update({"completed_orders": FMT_INT, "order_share_pct": FMT_DEC, "effective_discount_rate_pct": FMT_DEC})
    _, ds_end = _write_table(ws_cd, dstack_df[ds_cols], start_row=5, num_formats=ds_fmts)

    ws_cd.cell(row=ds_end + 3, column=1, value="2. Coupon Code Usage & Discount Distributed (Source: orders / redemptions, NOT stale coupons.used_count)").font = SECTION_FONT
    cp_cols = ["coupon_code", "discount_type", "discount_value", "completed_redemptions", "dine_in_redemptions", "delivery_redemptions", "total_coupon_discount_bdt", "avg_coupon_discount_bdt", "avg_order_net_merch_bdt", "stale_used_count", "usage_limit"]
    cp_fmts = {c: FMT_BDT for c in cp_cols if c.endswith("_bdt") or c == "discount_value"}
    cp_fmts.update({"completed_redemptions": FMT_INT, "dine_in_redemptions": FMT_INT, "delivery_redemptions": FMT_INT, "stale_used_count": FMT_INT, "usage_limit": FMT_INT})
    _, cp_end = _write_table(ws_cd, coup_df[cp_cols], start_row=ds_end + 4, num_formats=cp_fmts)

    ws_cd.cell(row=cp_end + 3, column=1, value="3. Delivery Fee Mismatch Investigation by Zone (Objective Comparison — Neither Source Assumed Correct)").font = SECTION_FONT
    dz_cols = ["zone_name", "zone_delivery_fee", "estimated_minutes", "completed_delivery_orders", "orders_billed_50_bdt", "orders_billed_60_bdt", "avg_billed_delivery_fee_bdt", "sum_billed_delivery_fee_bdt", "implied_zone_table_fee_bdt", "variance_billed_vs_zone_bdt", "pct_matching_zone_fee"]
    dz_fmts = {c: FMT_BDT for c in dz_cols if c.endswith("_bdt") or c == "zone_delivery_fee"}
    dz_fmts.update({"estimated_minutes": FMT_INT, "completed_delivery_orders": FMT_INT, "orders_billed_50_bdt": FMT_INT, "orders_billed_60_bdt": FMT_INT, "pct_matching_zone_fee": FMT_DEC})
    _write_table(ws_cd, dz_df[dz_cols], start_row=cp_end + 4, num_formats=dz_fmts)
    ws_cd.freeze_panes = "A6"
    _autofit_columns(ws_cd)

    # ==================================================================
    # SHEET 7: Order_Analysis (Authoritative Status + Reviews + Hourly/DOW)
    # ==================================================================
    ws_ord = wb.create_sheet("Order_Analysis")
    _style_banner(
        ws_ord,
        "FoodPulse — Authoritative Order Status, Reviews & Hourly Demand Analysis",
        "Uses orders.status (authoritative). All 50 non-completed orders occurred in the final 13 minutes (2026-06-21 07:47–07:59). Reviews contain zero 1–2★ ratings.",
        11,
    )
    ws_ord.cell(row=4, column=1, value="1. Authoritative Order Status × Channel Breakdown (All 1,000,000 Orders)").font = SECTION_FONT
    st_cols = ["status", "order_type", "order_count", "gross_item_value_bdt", "item_discounts_bdt", "order_subtotal_bdt", "coupon_discounts_bdt", "net_merch_revenue_bdt", "delivery_fees_bdt", "vat_tax_bdt", "gross_billed_bdt", "dq_flag"]
    st_fmts = {c: FMT_BDT for c in st_cols if c.endswith("_bdt")}
    st_fmts["order_count"] = FMT_INT
    _, st_end = _write_table(ws_ord, status_df[st_cols], start_row=5, num_formats=st_fmts)

    ws_ord.cell(row=st_end + 3, column=1, value="2. Product Review Summary by Branch (Completed-Order Reviews | Caveat: 3–5★ Only, 100% Approved)").font = SECTION_FONT
    rb_cols = ["branch_name", "review_count", "avg_rating", "rating_5_pct", "rating_4_pct", "rating_3_pct"]
    rb_fmts = {"review_count": FMT_INT, "avg_rating": "0.0000", "rating_5_pct": FMT_DEC, "rating_4_pct": FMT_DEC, "rating_3_pct": FMT_DEC}
    _, rb_end = _write_table(ws_ord, rev_br[rb_cols], start_row=st_end + 4, num_formats=rb_fmts)

    ws_ord.cell(row=rb_end + 3, column=1, value="3. Day-of-Week × Hour-of-Day Completed Order Demand (168 Slots — Timezone-Naive)").font = SECTION_FONT
    hd_cols = ["day_of_week", "hour", "completed_orders", "net_merch_revenue_bdt", "gross_billed_bdt", "aov_gross_billed_bdt"]
    hd_fmts = {c: FMT_BDT for c in hd_cols if c.endswith("_bdt")}
    hd_fmts.update({"hour": FMT_INT, "completed_orders": FMT_INT})
    _write_table(ws_ord, hd_df[hd_cols], start_row=rb_end + 4, num_formats=hd_fmts, add_autofilter=True)
    ws_ord.freeze_panes = "A6"
    _autofit_columns(ws_ord)

    # ==================================================================
    # SHEET 8: Customer_Uniformity (All 5,000 Anonymized Customers — Zero PII)
    # ==================================================================
    ws_cust = wb.create_sheet("Customer_Uniformity")
    _style_banner(
        ws_cust,
        "FoodPulse — Customer Distribution & Artificial Uniformity Validation (N = 5,000, Zero PII)",
        "Live Excel statistics confirm synthetic i.i.d. uniform assignment (mean=200.0, std=13.87, Chi2 p=0.9739). Retention, churn, and LTV are UNSUPPORTED.",
        13,
    )
    # Summary stats box in rows 3-4? Place summary stats neatly to the right or top rows 4-10, table starting row 5!
    # Keep customer table cleanly at row 5..5005 so Executive_KPI_Summary formula `=COUNTA(Customer_Uniformity!A6:A5005)` works!
    c_fmts_cust = {
        "completed_orders": FMT_INT, "delivery_orders": FMT_INT, "coupon_orders": FMT_INT,
        "delivery_share_pct": FMT_DEC, "coupon_share_pct": FMT_DEC,
        "net_merch_revenue_bdt": FMT_BDT, "gross_billed_bdt": FMT_BDT, "avg_order_billed_bdt": FMT_BDT,
        "active_months": FMT_INT, "distinct_branches": FMT_INT,
    }
    _, cust_end = _write_table(ws_cust, cust_df, start_row=5, num_formats=c_fmts_cust, add_autofilter=True)
    # Side Excel formula validation panel in columns O-P
    ws_cust.cell(row=4, column=15, value="Excel Independent Distribution Check").font = SECTION_FONT
    cust_checks = [
        ("Active Customers", f"=COUNTA(A6:A{cust_end})", FMT_INT),
        ("Mean Orders / Customer", f"=AVERAGE(B6:B{cust_end})", FMT_DEC),
        ("Std Dev Orders / Customer", f"=STDEV.S(B6:B{cust_end})", FMT_DEC),
        ("Min Orders / Customer", f"=MIN(B6:B{cust_end})", FMT_INT),
        ("Median Orders / Customer", f"=MEDIAN(B6:B{cust_end})", FMT_DEC),
        ("Max Orders / Customer", f"=MAX(B6:B{cust_end})", FMT_INT),
        ("Customers Active All 6 Months", f"=COUNTIF(J6:J{cust_end},6)", FMT_INT),
        ("Customers Active All 3 Branches", f"=COUNTIF(K6:K{cust_end},3)", FMT_INT),
        ("Mean Total Billed (BDT)", f"=AVERAGE(H6:H{cust_end})", FMT_BDT),
        ("Total Completed Orders Check", f"=SUM(B6:B{cust_end})", FMT_INT),
    ]
    for offset, (lbl, form, fmt) in enumerate(cust_checks, start=5):
        c1 = ws_cust.cell(row=offset, column=15, value=lbl)
        c1.font = BOLD_FONT
        c1.fill = SUB_FILL
        c1.border = THIN_BORDER
        c2 = ws_cust.cell(row=offset, column=16, value=form)
        c2.font = BODY_FONT
        c2.number_format = fmt
        c2.border = THIN_BORDER
    ws_cust.freeze_panes = "A6"
    _autofit_columns(ws_cust)

    # ==================================================================
    # SHEET 9: Data_Quality_Observations (Reused from Phase 0 + Phase 0 Gate)
    # ==================================================================
    ws_dq = wb.create_sheet("Data_Quality_Observations")
    _style_banner(
        ws_dq,
        "FoodPulse — Data Quality Observations & Governance Register",
        "Reuses Phase 0 audited findings + Phase 0 Final Gate discoveries (zero redundant rescanning). Original raw CSVs remain immutable.",
        8,
    )
    ws_dq.cell(row=4, column=1, value="1. Critical & High-Impact Quality / Analytical Limitations").font = SECTION_FONT
    dq_rows = [
        ("High", "deliveries", "Zero-variance delivery durations (45.0 min exact on 550,233 rows)", "Delivery delay, rider speed, SLA & delivery-time ML are UNSUPPORTED"),
        ("High", "coupons.used_count", "Stale counter (sum=190 vs 386,527 actual redemptions)", "Never report coupons.used_count; aggregate from orders/coupon_redemptions"),
        ("High", "stock_movements / POs", "Only 46 movements (0 order outflows) & 15 POs vs 1,000,000 orders", "Sales-to-inventory consumption reconciliation is UNSUPPORTED"),
        ("High", "customers / orders", "i.i.d. Uniform assignment (Chi2 p=0.9739) + 44,010 pre-signup orders", "Customer retention, churn, cohort decay & LTV are UNSUPPORTED"),
        ("Medium", "orders.delivery_fee", "Only 50 or 60 BDT billed vs 50–100 BDT in delivery_zones (38.5% match)", "Report billed delivery revenue from orders.delivery_fee; investigate discrepancy"),
        ("Medium", "customers.loyalty_balance", "Matches SUM(orders.loyalty_earned) on 0 / 5,000 customers", "Drop stale loyalty_balance from dim_customer"),
        ("Medium", "orders.status", "6 dine_in orders marked out_for_delivery (contradict status history)", "Flag in staging; use orders.status='completed' (999,950) as authoritative"),
        ("Medium", "support_tickets / loyalty_txn", "100% NULL order_id (3,000 tickets, 5,000 loyalty txns)", "Cannot attribute support tickets or loyalty ledger to orders/branches"),
        ("Low", "reviews.order_id", "33 reviews linked to non-completed/cancelled orders; zero 1–2★ ratings", "Flag is_completed_order_review; disclose 3–5★ rating truncation"),
        ("Info", "orders.subtotal", "Already net of orders.discount_amount (52.38M BDT item discounts)", "Never subtract discount_amount from subtotal (0.0000 verified formula)"),
        ("Info", "*.*_at timestamps", "100% timezone-naive; 162 days (4 full + 2 partial months Jan/Jun)", "Exclude Jan/Jun from MoM growth; YoY & seasonal forecasting UNSUPPORTED"),
    ]
    dq_df = pd.DataFrame(dq_rows, columns=["Severity", "Affected Table/Field", "Verified Observation", "Analytical / BI Governance Action"])
    _, dq_end = _write_table(ws_dq, dq_df, start_row=5)

    if p0_inv_path.exists():
        inv_df = pd.read_csv(p0_inv_path)
        inv_csv = inv_df[inv_df["file_format"] == ".csv"][["table_name", "row_count", "column_count", "size_mib", "status"]]
        ws_dq.cell(row=dq_end + 3, column=1, value="2. Phase 0 Source Table Inventory Summary (All 44 CSV Tables — Reused Directly)").font = SECTION_FONT
        _write_table(ws_dq, inv_csv, start_row=dq_end + 4, num_formats={"row_count": FMT_INT, "column_count": FMT_INT, "size_mib": "0.0000"}, add_autofilter=True)
    ws_dq.freeze_panes = "A6"
    _autofit_columns(ws_dq, max_width=56)

    wb.save(config.excel_path)
    logger.info("Saved Phase 1 Excel workbook to %s", config.excel_path)
    return config.excel_path
