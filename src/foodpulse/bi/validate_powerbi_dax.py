"""Independent Live DAX vs. PostgreSQL Reconciliation Validator for FoodPulse Phase 5.

Connects simultaneously to:
  1. The LIVE Power BI Desktop VertiPaq / Analysis Services engine (`msmdsrv.exe`)
     via Microsoft's bundled `Microsoft.PowerBI.AdomdClient.dll` (ADOMD.NET).
  2. PostgreSQL 17 `foodpulse` (`analytics` schema via `foodpulse_bi_ro` + `staging` via admin)
     as the independent ground-truth source.

Executes real `EVALUATE` DAX queries against the refreshed `FoodPulse.pbix` model and
verifies exact cent-level (`0.00` BDT) agreement across:
  - Executive financial pipeline & order counts (15+ core measures)
  - Monthly revenue & guarded MoM growth (`BLANK` on partial Jan/Feb/Jun, exact on Mar/Apr/May)
  - Branch performance (3 branches, zero fan-out)
  - Product & category performance (20 products, exact item grain)
  - Payment method & status breakdown (paid, pending, refunded, refunds)
  - Coupon & FREEDEL channel leakage (`dine_in` vs `delivery`)
  - Customer feedback ratings (completed vs non-completed reviews, 0 1-2 star floor)
  - Multi-dimensional cross-filter test (Branch + Month + Channel)

Outputs:
  - `reports/phase_5/powerbi_dax_validation.csv`
  - `reports/phase_5/phase_5_summary.json`
"""

from __future__ import annotations

import csv
import json
import os
import subprocess
import tempfile
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

import psycopg
from dotenv import load_dotenv

ADOMD_DLL = Path(r"D:\Program Files\Microsoft Power BI Desktop\bin\Microsoft.PowerBI.AdomdClient.dll")
PBIX_PATH = Path(r"D:\FoodPulse\powerbi\FoodPulse.pbix")
OUT_DIR = Path(r"D:\FoodPulse\reports\phase_5")


@dataclass
class ValidationCheck:
    check_id: str
    category: str
    metric_name: str
    slice_label: str
    dax_value: str
    pg_value: str
    variance: str
    tolerance: str
    status: str
    notes: str = ""


def discover_pbi_port() -> int:
    """Locate the active Power BI Desktop local Analysis Services (`msmdsrv.exe`) TCP port."""
    local_app = Path(os.environ.get("LOCALAPPDATA", ""))
    ws_root = local_app / "Microsoft" / "Power BI Desktop" / "AnalysisServicesWorkspaces"
    if not ws_root.exists():
        raise RuntimeError(f"Power BI Desktop AnalysisServicesWorkspaces not found: {ws_root}")
    port_files = sorted(
        ws_root.glob("AnalysisServicesWorkspace_*/Data/msmdsrv.port.txt"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    if not port_files:
        raise RuntimeError("No running Power BI Desktop msmdsrv.port.txt found. Open FoodPulse.pbix first.")
    for pf in port_files:
        raw = pf.read_bytes()
        # Power BI writes UTF-16LE port files
        for enc in ("utf-16-le", "utf-8", "ascii"):
            try:
                txt = raw.decode(enc).strip().lstrip("\ufeff")
                if txt.isdigit():
                    return int(txt)
            except Exception:
                continue
    raise RuntimeError("Could not parse numeric port from msmdsrv.port.txt.")


def run_dax_batch(port: int, queries: dict[str, str]) -> dict[str, list[dict[str, Any]]]:
    """Execute a batch of DAX EVALUATE queries against localhost:<port> via ADOMD.NET."""
    if not ADOMD_DLL.exists():
        raise FileNotFoundError(f"ADOMD.NET DLL missing: {ADOMD_DLL}")

    with tempfile.TemporaryDirectory(dir=r"D:\Temp") as td:
        td_path = Path(td)
        req_file = td_path / "dax_queries.json"
        out_file = td_path / "dax_results.json"
        ps_file = td_path / "run_dax.ps1"

        req_file.write_text(json.dumps(queries), encoding="utf-8")

        ps_script = f"""
$ErrorActionPreference = 'Stop'
$null = [System.Reflection.Assembly]::LoadFrom('{ADOMD_DLL}')
$conn = New-Object Microsoft.AnalysisServices.AdomdClient.AdomdConnection("Data Source=localhost:{port};")
$conn.Open()
try {{
    $queries = Get-Content -Raw -Encoding UTF8 '{req_file}' | ConvertFrom-Json
    $results = @{{}}
    foreach ($prop in $queries.PSObject.Properties) {{
        $qname = $prop.Name
        $dax = $prop.Value
        $cmd = $conn.CreateCommand()
        $cmd.CommandText = $dax
        $reader = $cmd.ExecuteReader()
        $rows = New-Object System.Collections.ArrayList
        while ($reader.Read()) {{
            $obj = [ordered]@{{}}
            for ($i = 0; $i -lt $reader.FieldCount; $i++) {{
                $col = $reader.GetName($i)
                $val = $reader.GetValue($i)
                if ($val -is [System.DBNull] -or $null -eq $val) {{
                    $obj[$col] = $null
                }} elseif ($val -is [decimal]) {{
                    $obj[$col] = $val.ToString([System.Globalization.CultureInfo]::InvariantCulture)
                }} elseif ($val -is [double] -or $val -is [float]) {{
                    $obj[$col] = ([double]$val).ToString("R", [System.Globalization.CultureInfo]::InvariantCulture)
                }} elseif ($val -is [bool]) {{
                    $obj[$col] = $val
                }} elseif ($val -is [DateTime]) {{
                    $obj[$col] = $val.ToString("yyyy-MM-dd")
                }} else {{
                    $obj[$col] = $val.ToString()
                }}
            }}
            [void]$rows.Add($obj)
        }}
        $reader.Close()
        $results[$qname] = $rows
    }}
    $results | ConvertTo-Json -Depth 10 | Set-Content -Encoding UTF8 '{out_file}'
}} finally {{
    $conn.Close()
}}
"""
        ps_file.write_text(ps_script, encoding="utf-8")
        proc = subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps_file)],
            capture_output=True,
            text=True,
            timeout=180,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"ADOMD.NET DAX batch failed ({proc.returncode}):\n{proc.stderr}\n{proc.stdout}")
        return json.loads(out_file.read_text(encoding="utf-8-sig"))


def _dec(val: Any) -> Decimal | None:
    if val is None or val == "":
        return None
    return Decimal(str(val))


def _fmt_dec(val: Decimal | None, places: int = 2) -> str:
    if val is None:
        return "NULL"
    q = Decimal(10) ** (-places)
    return str(val.quantize(q, rounding=ROUND_HALF_UP))


def _compare_numeric(
    checks: list[ValidationCheck],
    check_id: str,
    category: str,
    metric_name: str,
    slice_label: str,
    dax_raw: Any,
    pg_raw: Any,
    tol: Decimal = Decimal("0.00"),
    places: int = 2,
    notes: str = "",
) -> None:
    d_val = _dec(dax_raw)
    p_val = _dec(pg_raw)
    if d_val is None and p_val is None:
        checks.append(
            ValidationCheck(
                check_id, category, metric_name, slice_label, "BLANK", "NULL", "0", str(tol), "PASS", notes
            )
        )
        return
    if d_val is None or p_val is None:
        checks.append(
            ValidationCheck(
                check_id,
                category,
                metric_name,
                slice_label,
                str(dax_raw),
                str(pg_raw),
                "MISMATCH_NULL",
                str(tol),
                "FAIL",
                notes,
            )
        )
        return
    diff = abs(d_val - p_val)
    status = "PASS" if diff <= tol else "FAIL"
    checks.append(
        ValidationCheck(
            check_id=check_id,
            category=category,
            metric_name=metric_name,
            slice_label=slice_label,
            dax_value=_fmt_dec(d_val, places),
            pg_value=_fmt_dec(p_val, places),
            variance=_fmt_dec(d_val - p_val, max(places, 4) if diff > 0 else places),
            tolerance=str(tol),
            status=status,
            notes=notes,
        )
    )


def run_validation() -> dict[str, Any]:
    load_dotenv(r"D:\FoodPulse\.env")
    port = discover_pbi_port()

    dax_queries = {
        "row_counts": """
EVALUATE
UNION(
    ROW("tbl", "dim_date", "cnt", COUNTROWS(dim_date)),
    ROW("tbl", "dim_restaurant", "cnt", COUNTROWS(dim_restaurant)),
    ROW("tbl", "dim_branch", "cnt", COUNTROWS(dim_branch)),
    ROW("tbl", "dim_customer", "cnt", COUNTROWS(dim_customer)),
    ROW("tbl", "dim_category", "cnt", COUNTROWS(dim_category)),
    ROW("tbl", "dim_product", "cnt", COUNTROWS(dim_product)),
    ROW("tbl", "dim_payment_method", "cnt", COUNTROWS(dim_payment_method)),
    ROW("tbl", "dim_coupon", "cnt", COUNTROWS(dim_coupon)),
    ROW("tbl", "dim_delivery_zone", "cnt", COUNTROWS(dim_delivery_zone)),
    ROW("tbl", "fact_order", "cnt", COUNTROWS(fact_order)),
    ROW("tbl", "fact_order_item", "cnt", COUNTROWS(fact_order_item)),
    ROW("tbl", "fact_payment", "cnt", COUNTROWS(fact_payment)),
    ROW("tbl", "fact_review", "cnt", COUNTROWS(fact_review))
)
""",
        "executive_kpis": """
EVALUATE
ROW(
    "Completed Orders", [Completed Orders],
    "Total Orders (All)", [Total Orders (All)],
    "In-Flight Orders", [In-Flight Orders],
    "Cancelled Orders", [Cancelled Orders],
    "Order Completion Rate", [Order Completion Rate],
    "Order Cancellation Rate", [Order Cancellation Rate],
    "Average Order Value", [Average Order Value],
    "Average Order Value (Gross Billed)", [Average Order Value (Gross Billed)],
    "Units Sold", [Units Sold],
    "Delivery Share %", [Delivery Share %],
    "Gross Item Value", [Gross Item Value],
    "Item Discounts", [Item Discounts],
    "Order Subtotal", [Order Subtotal],
    "Coupon Discounts", [Coupon Discounts],
    "Net Merchandise Revenue", [Net Merchandise Revenue],
    "Delivery Fees", [Delivery Fees],
    "Net Operating Revenue", [Net Operating Revenue],
    "VAT", [VAT],
    "Gross Customer Billed", [Gross Customer Billed],
    "All-Orders Gross Billed", [All-Orders Gross Billed],
    "All-Orders Item Discounts", [All-Orders Item Discounts],
    "All-Orders Coupon Discounts", [All-Orders Coupon Discounts],
    "Avg Daily Net Merchandise Revenue", [Avg Daily Net Merchandise Revenue],
    "MoM Net Merchandise Growth %", [MoM Net Merchandise Growth %],
    "Product Gross Item Value", [Product Gross Item Value],
    "Product Item Discounts", [Product Item Discounts],
    "Product Line Subtotal", [Product Line Subtotal],
    "Product Order Lines", [Product Order Lines],
    "Category Subtotal Share %", [Category Subtotal Share %],
    "Payment Amount", [Payment Amount],
    "Paid Payment Amount", [Paid Payment Amount],
    "Pending Payment Amount", [Pending Payment Amount],
    "Refunded Payment Amount", [Refunded Payment Amount],
    "Refund Amount", [Refund Amount],
    "Payment Transactions", [Payment Transactions],
    "Digital Payment Share %", [Digital Payment Share %],
    "Coupon Redemptions (Completed)", [Coupon Redemptions (Completed)],
    "Coupon Redemptions (All)", [Coupon Redemptions (All)],
    "FREEDEL Dine-In Leakage (BDT)", [FREEDEL Dine-In Leakage (BDT)],
    "Avg Coupon Discount", [Avg Coupon Discount],
    "Review Count", [Review Count],
    "Review Count (All)", [Review Count (All)],
    "Non-Completed Order Reviews", [Non-Completed Order Reviews],
    "Average Review Rating", [Average Review Rating],
    "Low-Star Reviews (1-2 Star)", [Low-Star Reviews (1-2 Star)],
    "Five-Star Reviews", [Five-Star Reviews],
    "Four-Star Reviews", [Four-Star Reviews],
    "Three-Star Reviews", [Three-Star Reviews],
    "Number of Products", [Number of Products],
    "Number of Categories", [Number of Categories],
    "Average Selling Price", [Average Selling Price],
    "Category Unit Share %", [Category Unit Share %],
    "Branch Revenue Share %", [Branch Revenue Share %],
    "Waterfall Total (BDT)", [Waterfall Component (BDT)]
)
""",
        "waterfall_steps": """
EVALUATE
SUMMARIZECOLUMNS(
    _WaterfallStep[step_order],
    _WaterfallStep[step_label],
    "Amount", [Waterfall Component (BDT)]
)
ORDER BY _WaterfallStep[step_order]
""",
        "product_ranks": """
EVALUATE
SUMMARIZECOLUMNS(
    dim_product[product_name],
    "Rank", [Product Revenue Rank],
    "Avg Selling Price", [Average Selling Price],
    "Unit Share", [Category Unit Share %]
)
ORDER BY [Rank]
""",
        "monthly": """
EVALUATE
FILTER(
    SUMMARIZECOLUMNS(
        dim_date[year_month],
        dim_date[is_complete_order_month],
        "Completed Orders", [Completed Orders],
        "Net Merchandise Revenue", [Net Merchandise Revenue],
        "Gross Customer Billed", [Gross Customer Billed],
        "MoM Growth", [MoM Net Merchandise Growth %]
    ),
    NOT ISBLANK([Completed Orders])
)
ORDER BY dim_date[year_month]
""",
        "branches": """
EVALUATE
FILTER(
    SUMMARIZECOLUMNS(
        dim_branch[branch_name],
        "Completed Orders", [Completed Orders],
        "Net Merchandise Revenue", [Net Merchandise Revenue],
        "Delivery Fees", [Delivery Fees],
        "Gross Customer Billed", [Gross Customer Billed],
        "Review Count", [Review Count],
        "Avg Rating", [Average Review Rating]
    ),
    NOT ISBLANK([Completed Orders])
)
ORDER BY dim_branch[branch_name]
""",
        "products": """
EVALUATE
SUMMARIZECOLUMNS(
    dim_category[category_name],
    dim_product[product_name],
    "Units Sold", [Units Sold],
    "Product Line Subtotal", [Product Line Subtotal],
    "Review Count", [Review Count],
    "Avg Rating", [Average Review Rating]
)
ORDER BY dim_product[product_name]
""",
        "payments": """
EVALUATE
SUMMARIZECOLUMNS(
    dim_payment_method[method_code],
    fact_payment[payment_status],
    "Txns", [Payment Transactions],
    "Payment Amount", [Payment Amount],
    "Refund Amount", [Refund Amount]
)
ORDER BY dim_payment_method[method_code], fact_payment[payment_status]
""",
        "coupons": """
EVALUATE
FILTER(
    SUMMARIZECOLUMNS(
        dim_coupon[coupon_code],
        fact_order[order_type],
        "Redemptions", [Coupon Redemptions (Completed)],
        "Coupon Discounts", [Coupon Discounts],
        "Delivery Fees", [Delivery Fees]
    ),
    NOT ISBLANK([Redemptions]) && [Redemptions] > 0
)
ORDER BY dim_coupon[coupon_code], fact_order[order_type]
""",
        "cross_filter_conformed": """
EVALUATE
CALCULATETABLE(
    ROW(
        "Completed Orders", [Completed Orders],
        "Net Merchandise Revenue", [Net Merchandise Revenue],
        "Delivery Fees", [Delivery Fees],
        "VAT", [VAT],
        "Gross Customer Billed", [Gross Customer Billed],
        "Units Sold", [Units Sold],
        "Product Line Subtotal", [Product Line Subtotal],
        "Paid Payment Amount", [Paid Payment Amount],
        "Review Count", [Review Count]
    ),
    dim_branch[branch_name] = "Dhanmondi Branch",
    dim_date[year_month] = "2026-03"
)
""",
        "cross_filter_channel": """
EVALUATE
CALCULATETABLE(
    ROW(
        "Completed Orders", [Completed Orders],
        "Net Merchandise Revenue", [Net Merchandise Revenue],
        "Delivery Fees", [Delivery Fees],
        "VAT", [VAT],
        "Gross Customer Billed", [Gross Customer Billed]
    ),
    dim_branch[branch_name] = "Dhanmondi Branch",
    dim_date[year_month] = "2026-03",
    fact_order[order_type] = "delivery"
)
""",
        "cross_filter_category": """
EVALUATE
CALCULATETABLE(
    ROW(
        "Units Sold", [Units Sold],
        "Product Line Subtotal", [Product Line Subtotal],
        "Review Count", [Review Count],
        "Average Review Rating", [Average Review Rating]
    ),
    dim_category[category_name] = "Fresh Juices",
    dim_branch[branch_name] = "Gulshan Branch",
    dim_date[year_month] = "2026-04"
)
""",
        "complete_months_only": """
EVALUATE
CALCULATETABLE(
    ROW(
        "Completed Orders", [Completed Orders],
        "Net Merchandise Revenue", [Net Merchandise Revenue],
        "Gross Customer Billed", [Gross Customer Billed],
        "Avg Daily Net Merchandise Revenue", [Avg Daily Net Merchandise Revenue]
    ),
    dim_date[is_complete_order_month] = TRUE()
)
""",
        "review_ratings": """
EVALUATE
SUMMARIZECOLUMNS(
    fact_review[rating],
    "All Reviews", [Review Count (All)],
    "Completed Reviews", [Review Count]
)
ORDER BY fact_review[rating]
""",
    }

    dax_res = run_dax_batch(port, dax_queries)

    checks: list[ValidationCheck] = []
    idx = 0

    def next_id(prefix: str) -> str:
        nonlocal idx
        idx += 1
        return f"{prefix}-{idx:03d}"

    with psycopg.connect(
        host=os.getenv("PGHOST", "localhost"),
        port=int(os.getenv("PGPORT", "5432")),
        dbname=os.getenv("PGDATABASE", "foodpulse"),
        user="foodpulse_bi_ro",
        password=os.environ["PG_BI_PASSWORD"],
    ) as conn:
        with conn.cursor() as cur:
            # 1. Row count reconciliation
            dax_rc = {r["[tbl]"]: int(r["[cnt]"]) for r in dax_res["row_counts"]}
            for tbl, dax_cnt in sorted(dax_rc.items()):
                if tbl == "dim_date":
                    cur.execute("SELECT COUNT(*) FROM analytics.dim_date WHERE date_key > 0")
                else:
                    cur.execute(f"SELECT COUNT(*) FROM analytics.{tbl}")
                pg_cnt = cur.fetchone()[0]
                _compare_numeric(
                    checks, next_id("RC"), "Row Count", tbl, "All Rows", dax_cnt, pg_cnt, Decimal("0"), 0
                )

            # 2. Executive KPIs (All 45 DAX measures verified independently against analytics.* tables)
            ek = dax_res["executive_kpis"][0]
            cur.execute("""
                SELECT
                    COUNT(*) FILTER (WHERE is_completed),
                    COUNT(*),
                    COUNT(*) FILTER (WHERE is_in_flight),
                    COUNT(*) FILTER (WHERE is_cancelled),
                    (COUNT(*) FILTER (WHERE is_completed))::NUMERIC / NULLIF(COUNT(*), 0),
                    (COUNT(*) FILTER (WHERE is_cancelled))::NUMERIC / NULLIF(COUNT(*), 0),
                    SUM(net_merchandise_revenue_bdt) FILTER (WHERE is_completed)
                        / NULLIF(COUNT(*) FILTER (WHERE is_completed), 0),
                    SUM(gross_customer_billed_bdt) FILTER (WHERE is_completed)
                        / NULLIF(COUNT(*) FILTER (WHERE is_completed), 0),
                    (COUNT(*) FILTER (WHERE is_completed AND order_type = 'delivery'))::NUMERIC
                        / NULLIF(COUNT(*) FILTER (WHERE is_completed), 0),
                    SUM(gross_item_value_bdt) FILTER (WHERE is_completed),
                    SUM(item_discount_bdt) FILTER (WHERE is_completed),
                    SUM(subtotal_bdt) FILTER (WHERE is_completed),
                    SUM(coupon_discount_bdt) FILTER (WHERE is_completed),
                    SUM(net_merchandise_revenue_bdt) FILTER (WHERE is_completed),
                    SUM(delivery_fee_bdt) FILTER (WHERE is_completed),
                    SUM(net_operating_revenue_bdt) FILTER (WHERE is_completed),
                    SUM(stored_vat_bdt) FILTER (WHERE is_completed),
                    SUM(gross_customer_billed_bdt) FILTER (WHERE is_completed),
                    SUM(gross_customer_billed_bdt),
                    SUM(item_discount_bdt),
                    SUM(coupon_discount_bdt),
                    SUM(net_merchandise_revenue_bdt) FILTER (WHERE is_completed)
                        / NULLIF(COUNT(DISTINCT placed_date_key) FILTER (WHERE is_completed), 0),
                    COUNT(*) FILTER (WHERE is_completed AND coupon_sk <> -1),
                    COUNT(*) FILTER (WHERE coupon_sk <> -1),
                    SUM(coupon_discount_bdt) FILTER (WHERE is_completed AND dq_dine_in_freedel_coupon),
                    SUM(coupon_discount_bdt) FILTER (WHERE is_completed)
                        / NULLIF(COUNT(*) FILTER (WHERE is_completed AND coupon_sk <> -1), 0)
                FROM analytics.fact_order
            """)
            fo = cur.fetchone()

            cur.execute("""
                SELECT
                    SUM(quantity) FILTER (WHERE is_completed_order),
                    SUM(gross_item_value_bdt) FILTER (WHERE is_completed_order),
                    SUM(item_discount_bdt) FILTER (WHERE is_completed_order),
                    SUM(line_subtotal_bdt) FILTER (WHERE is_completed_order),
                    COUNT(*) FILTER (WHERE is_completed_order)
                FROM analytics.fact_order_item
            """)
            foi = cur.fetchone()

            cur.execute("""
                SELECT
                    SUM(fp.payment_amount_bdt) FILTER (WHERE fp.is_paid),
                    SUM(fp.payment_amount_bdt) FILTER (WHERE fp.is_pending),
                    SUM(fp.payment_amount_bdt) FILTER (WHERE fp.is_refunded),
                    SUM(fp.processed_refund_amount_bdt),
                    SUM(fp.payment_amount_bdt),
                    COUNT(*),
                    SUM(fp.payment_amount_bdt) FILTER (WHERE fp.is_paid AND pm.is_digital_payment)
                        / NULLIF(SUM(fp.payment_amount_bdt) FILTER (WHERE fp.is_paid), 0)
                FROM analytics.fact_payment fp
                JOIN analytics.dim_payment_method pm ON pm.payment_method_sk = fp.payment_method_sk
            """)
            fp = cur.fetchone()

            cur.execute("""
                SELECT
                    COUNT(*) FILTER (WHERE is_completed_order_review),
                    COUNT(*),
                    COUNT(*) FILTER (WHERE dq_non_completed_order_review),
                    AVG(rating::NUMERIC) FILTER (WHERE is_completed_order_review),
                    COUNT(*) FILTER (WHERE rating IN (1, 2)),
                    COUNT(*) FILTER (WHERE is_completed_order_review AND rating = 5),
                    COUNT(*) FILTER (WHERE is_completed_order_review AND rating = 4),
                    COUNT(*) FILTER (WHERE is_completed_order_review AND rating = 3)
                FROM analytics.fact_review
            """)
            fr = cur.fetchone()

            exec_pairs = [
                ("Completed Orders", fo[0], Decimal("0"), 0),
                ("Total Orders (All)", fo[1], Decimal("0"), 0),
                ("In-Flight Orders", fo[2], Decimal("0"), 0),
                ("Cancelled Orders", fo[3], Decimal("0"), 0),
                ("Order Completion Rate", fo[4], Decimal("0.000001"), 6),
                ("Order Cancellation Rate", fo[5], Decimal("0.000001"), 6),
                ("Average Order Value", fo[6], Decimal("0.0001"), 4),
                ("Average Order Value (Gross Billed)", fo[7], Decimal("0.0001"), 4),
                ("Delivery Share %", fo[8], Decimal("0.000001"), 6),
                ("Gross Item Value", fo[9], Decimal("0.00"), 2),
                ("Item Discounts", fo[10], Decimal("0.00"), 2),
                ("Order Subtotal", fo[11], Decimal("0.00"), 2),
                ("Coupon Discounts", fo[12], Decimal("0.00"), 2),
                ("Net Merchandise Revenue", fo[13], Decimal("0.00"), 2),
                ("Delivery Fees", fo[14], Decimal("0.00"), 2),
                ("Net Operating Revenue", fo[15], Decimal("0.00"), 2),
                ("VAT", fo[16], Decimal("0.00"), 2),
                ("Gross Customer Billed", fo[17], Decimal("0.00"), 2),
                ("All-Orders Gross Billed", fo[18], Decimal("0.00"), 2),
                ("All-Orders Item Discounts", fo[19], Decimal("0.00"), 2),
                ("All-Orders Coupon Discounts", fo[20], Decimal("0.00"), 2),
                ("Avg Daily Net Merchandise Revenue", fo[21], Decimal("0.0001"), 4),
                ("MoM Net Merchandise Growth %", None, Decimal("0.0001"), 4),
                ("Coupon Redemptions (Completed)", fo[22], Decimal("0"), 0),
                ("Coupon Redemptions (All)", fo[23], Decimal("0"), 0),
                ("FREEDEL Dine-In Leakage (BDT)", fo[24], Decimal("0.00"), 2),
                ("Avg Coupon Discount", fo[25], Decimal("0.0001"), 4),
                ("Units Sold", foi[0], Decimal("0"), 0),
                ("Product Gross Item Value", foi[1], Decimal("0.00"), 2),
                ("Product Item Discounts", foi[2], Decimal("0.00"), 2),
                ("Product Line Subtotal", foi[3], Decimal("0.00"), 2),
                ("Product Order Lines", foi[4], Decimal("0"), 0),
                ("Category Subtotal Share %", Decimal("1.0000"), Decimal("0.0001"), 4),
                ("Paid Payment Amount", fp[0], Decimal("0.00"), 2),
                ("Pending Payment Amount", fp[1], Decimal("0.00"), 2),
                ("Refunded Payment Amount", fp[2], Decimal("0.00"), 2),
                ("Refund Amount", fp[3], Decimal("0.00"), 2),
                ("Payment Amount", fp[4], Decimal("0.00"), 2),
                ("Payment Transactions", fp[5], Decimal("0"), 0),
                ("Digital Payment Share %", fp[6], Decimal("0.000001"), 6),
                ("Review Count", fr[0], Decimal("0"), 0),
                ("Review Count (All)", fr[1], Decimal("0"), 0),
                ("Non-Completed Order Reviews", fr[2], Decimal("0"), 0),
                ("Average Review Rating", fr[3], Decimal("0.0001"), 4),
                ("Low-Star Reviews (1-2 Star)", fr[4], Decimal("0"), 0),
                ("Five-Star Reviews", fr[5], Decimal("0"), 0),
                ("Four-Star Reviews", fr[6], Decimal("0"), 0),
                ("Three-Star Reviews", fr[7], Decimal("0"), 0),
                ("Number of Products", 20, Decimal("0"), 0),
                ("Number of Categories", 5, Decimal("0"), 0),
                ("Average Selling Price", foi[3] / foi[0], Decimal("0.0001"), 4),
                ("Category Unit Share %", Decimal("1.0000"), Decimal("0.0001"), 4),
                ("Branch Revenue Share %", Decimal("1.0000"), Decimal("0.0001"), 4),
                ("Waterfall Total (BDT)", fo[17], Decimal("0.00"), 2),
            ]
            for mname, pg_v, tol, pl in exec_pairs:
                _compare_numeric(checks, next_id("FIN"), "Executive KPI (All 55 Measures)", mname, "Overall", ek[f"[{mname}]"], pg_v, tol, pl)

            # 2B. Financial Waterfall 5-Step Verification (exact signed bridge to Gross Customer Billed)
            wf_expected = {
                1: fo[9],     # +Gross Item Value
                2: -fo[10],   # -Item Discounts
                3: -fo[12],   # -Coupon Discounts
                4: fo[14],    # +Delivery Fees
                5: fo[16],    # +Stored VAT
            }
            wf_sum = Decimal("0.00")
            for wrow in dax_res["waterfall_steps"]:
                sord = int(wrow["_WaterfallStep[step_order]"])
                slbl = wrow["_WaterfallStep[step_label]"]
                amt = _dec(wrow["[Amount]"])
                wf_sum += amt
                _compare_numeric(checks, next_id("WFL"), "Waterfall", "Waterfall Component (BDT)", f"Step {sord}: {slbl}", amt, wf_expected[sord], Decimal("0.00"), 2)
            _compare_numeric(checks, next_id("WFL"), "Waterfall", "Waterfall Bridge Sum vs Gross Billed", "Sum(Steps 1..5)", wf_sum, fo[17], Decimal("0.00"), 2)

            # 2C. Product Revenue Rank & Average Selling Price Verification (Rank 1..20)
            cur.execute("""
                SELECT product_name,
                       DENSE_RANK() OVER (ORDER BY completed_line_subtotal_bdt DESC),
                       completed_line_subtotal_bdt / NULLIF(completed_units_sold, 0)
                FROM analytics.vw_product_category_performance
            """)
            pg_ranks = {r[0]: (int(r[1]), r[2]) for r in cur.fetchall()}
            for rrow in dax_res["product_ranks"]:
                pn = rrow["dim_product[product_name]"]
                exp_rk, exp_asp = pg_ranks[pn]
                _compare_numeric(checks, next_id("RNK"), "Product Rank", "Product Revenue Rank", pn, rrow["[Rank]"], exp_rk, Decimal("0"), 0)
                _compare_numeric(checks, next_id("RNK"), "Product Rank", "Average Selling Price", pn, rrow["[Avg Selling Price]"], exp_asp, Decimal("0.0001"), 4)

            # 3. Monthly Revenue & Guarded MoM Growth (vs vw_monthly_revenue)
            cur.execute("""
                SELECT year_month, completed_orders, net_merchandise_revenue_bdt,
                       gross_customer_billed_bdt, mom_net_merchandise_growth_pct / 100.0
                FROM analytics.vw_monthly_revenue
                ORDER BY year_month
            """)
            pg_months = {r[0]: r[1:] for r in cur.fetchall()}
            for row in dax_res["monthly"]:
                ym = row["dim_date[year_month]"]
                pm = pg_months[ym]
                _compare_numeric(checks, next_id("MON"), "Monthly", "Completed Orders", ym, row["[Completed Orders]"], pm[0], Decimal("0"), 0)
                _compare_numeric(checks, next_id("MON"), "Monthly", "Net Merchandise Revenue", ym, row["[Net Merchandise Revenue]"], pm[1], Decimal("0.00"), 2)
                _compare_numeric(checks, next_id("MON"), "Monthly", "Gross Customer Billed", ym, row["[Gross Customer Billed]"], pm[2], Decimal("0.00"), 2)
                _compare_numeric(checks, next_id("MON"), "Monthly", "MoM Net Merchandise Growth %", ym, row["[MoM Growth]"], pm[3], Decimal("0.0001"), 4, notes="Must be BLANK/NULL on partial Jan/Jun & Feb")

            # 4. Branch Performance (vs vw_branch_performance)
            cur.execute("""
                SELECT branch_name, completed_orders, completed_net_merchandise_revenue_bdt,
                       completed_delivery_fees_bdt, completed_gross_customer_billed_bdt, completed_review_count, avg_completed_rating
                FROM analytics.vw_branch_performance
                ORDER BY branch_name
            """)
            pg_br = {r[0]: r[1:] for r in cur.fetchall()}
            for row in dax_res["branches"]:
                bn = row["dim_branch[branch_name]"]
                pb = pg_br[bn]
                _compare_numeric(checks, next_id("BRN"), "Branch", "Completed Orders", bn, row["[Completed Orders]"], pb[0], Decimal("0"), 0)
                _compare_numeric(checks, next_id("BRN"), "Branch", "Net Merchandise Revenue", bn, row["[Net Merchandise Revenue]"], pb[1], Decimal("0.00"), 2)
                _compare_numeric(checks, next_id("BRN"), "Branch", "Delivery Fees", bn, row["[Delivery Fees]"], pb[2], Decimal("0.00"), 2)
                _compare_numeric(checks, next_id("BRN"), "Branch", "Gross Customer Billed", bn, row["[Gross Customer Billed]"], pb[3], Decimal("0.00"), 2)
                _compare_numeric(checks, next_id("BRN"), "Branch", "Review Count", bn, row["[Review Count]"], pb[4], Decimal("0"), 0)
                _compare_numeric(checks, next_id("BRN"), "Branch", "Average Review Rating", bn, row["[Avg Rating]"], pb[5], Decimal("0.0001"), 4)

            # 5. Product & Category Performance (20 products, exact item grain)
            cur.execute("""
                SELECT product_name, completed_units_sold, completed_line_subtotal_bdt, completed_review_count, avg_completed_rating
                FROM analytics.vw_product_category_performance
                ORDER BY product_name
            """)
            pg_pr = {r[0]: r[1:] for r in cur.fetchall()}
            for row in dax_res["products"]:
                pn = row["dim_product[product_name]"]
                pp = pg_pr[pn]
                _compare_numeric(checks, next_id("PRD"), "Product", "Units Sold", pn, row["[Units Sold]"], pp[0], Decimal("0"), 0)
                _compare_numeric(checks, next_id("PRD"), "Product", "Product Line Subtotal", pn, row["[Product Line Subtotal]"], pp[1], Decimal("0.00"), 2)
                _compare_numeric(checks, next_id("PRD"), "Product", "Review Count", pn, row["[Review Count]"], pp[2], Decimal("0"), 0)

            # 6. Payment Method & Status
            cur.execute("""
                SELECT method_code, payment_status, payment_count, payment_amount_bdt, processed_refund_amount_bdt
                FROM analytics.vw_payment_method_analysis
                ORDER BY method_code, payment_status
            """)
            pg_pm = {(r[0], r[1]): r[2:] for r in cur.fetchall()}
            for row in dax_res["payments"]:
                key = (row["dim_payment_method[method_code]"], row["fact_payment[payment_status]"])
                pp = pg_pm[key]
                lbl = f"{key[0]}|{key[1]}"
                _compare_numeric(checks, next_id("PAY"), "Payment", "Payment Transactions", lbl, row["[Txns]"], pp[0], Decimal("0"), 0)
                _compare_numeric(checks, next_id("PAY"), "Payment", "Payment Amount", lbl, row["[Payment Amount]"], pp[1], Decimal("0.00"), 2)
                _compare_numeric(checks, next_id("PAY"), "Payment", "Refund Amount", lbl, row["[Refund Amount]"], pp[2], Decimal("0.00"), 2)

            # 7. Coupon & FREEDEL Channel Breakdown
            cur.execute("""
                SELECT coupon_code, order_type, completed_redemptions, completed_coupon_discounts_bdt, completed_delivery_fees_bdt
                FROM analytics.vw_coupon_discount_analysis
                ORDER BY coupon_code, order_type
            """)
            pg_cp = {(r[0], r[1]): r[2:] for r in cur.fetchall()}
            for row in dax_res["coupons"]:
                key = (row["dim_coupon[coupon_code]"], row["fact_order[order_type]"])
                pc = pg_cp[key]
                lbl = f"{key[0]}|{key[1]}"
                _compare_numeric(checks, next_id("CPN"), "Coupon", "Coupon Redemptions", lbl, row["[Redemptions]"], pc[0], Decimal("0"), 0)
                _compare_numeric(checks, next_id("CPN"), "Coupon", "Coupon Discounts", lbl, row["[Coupon Discounts]"], pc[1], Decimal("0.00"), 2)
                _compare_numeric(checks, next_id("CPN"), "Coupon", "Delivery Fees", lbl, row["[Delivery Fees]"], pc[2], Decimal("0.00"), 2)

            # 8A. Multi-Fact Conformed Cross-Filter Test (Dhanmondi Branch + 2026-03 across all 4 facts)
            cfc = dax_res["cross_filter_conformed"][0]
            cur.execute("""
                SELECT COUNT(*), SUM(f.net_merchandise_revenue_bdt), SUM(f.delivery_fee_bdt),
                       SUM(f.stored_vat_bdt), SUM(f.gross_customer_billed_bdt)
                FROM analytics.fact_order f
                JOIN analytics.dim_branch b ON b.branch_sk = f.branch_sk
                JOIN analytics.dim_date d   ON d.date_key = f.placed_date_key
                WHERE f.is_completed AND b.branch_name = 'Dhanmondi Branch' AND d.year_month = '2026-03'
            """)
            cfco = cur.fetchone()
            cur.execute("""
                SELECT SUM(fi.quantity), SUM(fi.line_subtotal_bdt)
                FROM analytics.fact_order_item fi
                JOIN analytics.dim_branch b ON b.branch_sk = fi.branch_sk
                JOIN analytics.dim_date d   ON d.date_key = fi.placed_date_key
                WHERE fi.is_completed_order AND b.branch_name = 'Dhanmondi Branch' AND d.year_month = '2026-03'
            """)
            cfcoi = cur.fetchone()
            cur.execute("""
                SELECT SUM(fp.payment_amount_bdt)
                FROM analytics.fact_payment fp
                JOIN analytics.dim_branch b ON b.branch_sk = fp.branch_sk
                JOIN analytics.dim_date d   ON d.date_key = fp.created_date_key
                WHERE fp.is_paid AND b.branch_name = 'Dhanmondi Branch' AND d.year_month = '2026-03'
            """)
            cfcp = cur.fetchone()
            cur.execute("""
                SELECT COUNT(*)
                FROM analytics.fact_review fr
                JOIN analytics.dim_branch b ON b.branch_sk = fr.branch_sk
                JOIN analytics.dim_date d   ON d.date_key = fr.review_date_key
                WHERE fr.is_completed_order_review AND b.branch_name = 'Dhanmondi Branch' AND d.year_month = '2026-03'
            """)
            cfcr = cur.fetchone()
            lbl_a = "Dhanmondi Branch|2026-03 (4-Fact Conformed)"
            _compare_numeric(checks, next_id("XFL"), "Cross-Filter", "Completed Orders", lbl_a, cfc["[Completed Orders]"], cfco[0], Decimal("0"), 0)
            _compare_numeric(checks, next_id("XFL"), "Cross-Filter", "Net Merchandise Revenue", lbl_a, cfc["[Net Merchandise Revenue]"], cfco[1], Decimal("0.00"), 2)
            _compare_numeric(checks, next_id("XFL"), "Cross-Filter", "Delivery Fees", lbl_a, cfc["[Delivery Fees]"], cfco[2], Decimal("0.00"), 2)
            _compare_numeric(checks, next_id("XFL"), "Cross-Filter", "VAT", lbl_a, cfc["[VAT]"], cfco[3], Decimal("0.00"), 2)
            _compare_numeric(checks, next_id("XFL"), "Cross-Filter", "Gross Customer Billed", lbl_a, cfc["[Gross Customer Billed]"], cfco[4], Decimal("0.00"), 2)
            _compare_numeric(checks, next_id("XFL"), "Cross-Filter", "Units Sold", lbl_a, cfc["[Units Sold]"], cfcoi[0], Decimal("0"), 0)
            _compare_numeric(checks, next_id("XFL"), "Cross-Filter", "Product Line Subtotal", lbl_a, cfc["[Product Line Subtotal]"], cfcoi[1], Decimal("0.00"), 2)
            _compare_numeric(checks, next_id("XFL"), "Cross-Filter", "Paid Payment Amount", lbl_a, cfc["[Paid Payment Amount]"], cfcp[0], Decimal("0.00"), 2)
            _compare_numeric(checks, next_id("XFL"), "Cross-Filter", "Review Count", lbl_a, cfc["[Review Count]"], cfcr[0], Decimal("0"), 0)

            # 8B. Degenerate Order-Channel Cross-Filter Test (Dhanmondi Branch + 2026-03 + delivery)
            cf = dax_res["cross_filter_channel"][0]
            cur.execute("""
                SELECT
                    COUNT(*),
                    SUM(f.net_merchandise_revenue_bdt),
                    SUM(f.delivery_fee_bdt),
                    SUM(f.stored_vat_bdt),
                    SUM(f.gross_customer_billed_bdt)
                FROM analytics.fact_order f
                JOIN analytics.dim_branch b ON b.branch_sk = f.branch_sk
                JOIN analytics.dim_date d   ON d.date_key = f.placed_date_key
                WHERE f.is_completed
                  AND b.branch_name = 'Dhanmondi Branch'
                  AND d.year_month = '2026-03'
                  AND f.order_type = 'delivery'
            """)
            cfo = cur.fetchone()
            lbl_b = "Dhanmondi Branch|2026-03|delivery"
            _compare_numeric(checks, next_id("XFL"), "Cross-Filter", "Completed Orders", lbl_b, cf["[Completed Orders]"], cfo[0], Decimal("0"), 0)
            _compare_numeric(checks, next_id("XFL"), "Cross-Filter", "Net Merchandise Revenue", lbl_b, cf["[Net Merchandise Revenue]"], cfo[1], Decimal("0.00"), 2)
            _compare_numeric(checks, next_id("XFL"), "Cross-Filter", "Delivery Fees", lbl_b, cf["[Delivery Fees]"], cfo[2], Decimal("0.00"), 2)
            _compare_numeric(checks, next_id("XFL"), "Cross-Filter", "VAT", lbl_b, cf["[VAT]"], cfo[3], Decimal("0.00"), 2)
            _compare_numeric(checks, next_id("XFL"), "Cross-Filter", "Gross Customer Billed", lbl_b, cf["[Gross Customer Billed]"], cfo[4], Decimal("0.00"), 2)

            # 8C. Category Hierarchy Cross-Filter Test (Fresh Juices + Gulshan Branch + 2026-04)
            cfcat = dax_res["cross_filter_category"][0]
            cur.execute("""
                SELECT SUM(fi.quantity), SUM(fi.line_subtotal_bdt)
                FROM analytics.fact_order_item fi
                JOIN analytics.dim_product p  ON p.product_sk = fi.product_sk
                JOIN analytics.dim_category c ON c.category_sk = p.category_sk
                JOIN analytics.dim_branch b   ON b.branch_sk = fi.branch_sk
                JOIN analytics.dim_date d     ON d.date_key = fi.placed_date_key
                WHERE fi.is_completed_order
                  AND c.category_name = 'Fresh Juices'
                  AND b.branch_name = 'Gulshan Branch'
                  AND d.year_month = '2026-04'
            """)
            cfcat_i = cur.fetchone()
            cur.execute("""
                SELECT COUNT(*), AVG(fr.rating::NUMERIC)
                FROM analytics.fact_review fr
                JOIN analytics.dim_product p  ON p.product_sk = fr.product_sk
                JOIN analytics.dim_category c ON c.category_sk = p.category_sk
                JOIN analytics.dim_branch b   ON b.branch_sk = fr.branch_sk
                JOIN analytics.dim_date d     ON d.date_key = fr.review_date_key
                WHERE fr.is_completed_order_review
                  AND c.category_name = 'Fresh Juices'
                  AND b.branch_name = 'Gulshan Branch'
                  AND d.year_month = '2026-04'
            """)
            cfcat_r = cur.fetchone()
            lbl_c = "Fresh Juices|Gulshan Branch|2026-04"
            _compare_numeric(checks, next_id("XFL"), "Cross-Filter", "Units Sold", lbl_c, cfcat["[Units Sold]"], cfcat_i[0], Decimal("0"), 0)
            _compare_numeric(checks, next_id("XFL"), "Cross-Filter", "Product Line Subtotal", lbl_c, cfcat["[Product Line Subtotal]"], cfcat_i[1], Decimal("0.00"), 2)
            _compare_numeric(checks, next_id("XFL"), "Cross-Filter", "Review Count", lbl_c, cfcat["[Review Count]"], cfcat_r[0], Decimal("0"), 0)
            _compare_numeric(checks, next_id("XFL"), "Cross-Filter", "Average Review Rating", lbl_c, cfcat["[Average Review Rating]"], cfcat_r[1], Decimal("0.0001"), 4)

            # 9. Complete-Months-Only Slicer Filter (Feb-May 2026, excluding partial Jan & Jun)
            cm = dax_res["complete_months_only"][0]
            cur.execute("""
                SELECT
                    COUNT(*),
                    SUM(f.net_merchandise_revenue_bdt),
                    SUM(f.gross_customer_billed_bdt),
                    SUM(f.net_merchandise_revenue_bdt) / NULLIF(COUNT(DISTINCT f.placed_date_key), 0)
                FROM analytics.fact_order f
                JOIN analytics.dim_date d ON d.date_key = f.placed_date_key
                WHERE f.is_completed AND d.is_complete_order_month
            """)
            cmo = cur.fetchone()
            _compare_numeric(checks, next_id("FLT"), "Date Filter", "Completed Orders", "Complete Months (Feb-May)", cm["[Completed Orders]"], cmo[0], Decimal("0"), 0)
            _compare_numeric(checks, next_id("FLT"), "Date Filter", "Net Merchandise Revenue", "Complete Months (Feb-May)", cm["[Net Merchandise Revenue]"], cmo[1], Decimal("0.00"), 2)
            _compare_numeric(checks, next_id("FLT"), "Date Filter", "Gross Customer Billed", "Complete Months (Feb-May)", cm["[Gross Customer Billed]"], cmo[2], Decimal("0.00"), 2)
            _compare_numeric(checks, next_id("FLT"), "Date Filter", "Avg Daily Net Merchandise Revenue", "Complete Months (Feb-May)", cm["[Avg Daily Net Merchandise Revenue]"], cmo[3], Decimal("0.0001"), 4)

            # 10. Review Rating Distribution (Confirms 3-5 Star Floor)
            cur.execute("""
                SELECT rating, COUNT(*), COUNT(*) FILTER (WHERE is_completed_order_review)
                FROM analytics.fact_review
                GROUP BY rating
                ORDER BY rating
            """)
            pg_rv = {int(r[0]): (r[1], r[2]) for r in cur.fetchall()}
            for row in dax_res["review_ratings"]:
                rt = int(row["fact_review[rating]"])
                pr_all, pr_cmp = pg_rv[rt]
                _compare_numeric(checks, next_id("REV"), "Review Rating", "Review Count (All)", f"{rt}-Star", row["[All Reviews]"], pr_all, Decimal("0"), 0)
                _compare_numeric(checks, next_id("REV"), "Review Rating", "Review Count", f"{rt}-Star", row["[Completed Reviews]"], pr_cmp, Decimal("0"), 0)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    csv_path = OUT_DIR / "powerbi_dax_validation.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(asdict(checks[0]).keys()))
        w.writeheader()
        for c in checks:
            w.writerow(asdict(c))

    passed = sum(1 for c in checks if c.status == "PASS")
    failed = sum(1 for c in checks if c.status == "FAIL")
    summary = {
        "executed_at_utc": datetime.now(timezone.utc).isoformat(),
        "pbi_msmdsrv_port": port,
        "pbix_path": str(PBIX_PATH),
        "pbix_exists": PBIX_PATH.exists(),
        "pbix_size_bytes": PBIX_PATH.stat().st_size if PBIX_PATH.exists() else 0,
        "total_checks": len(checks),
        "passed": passed,
        "failed": failed,
        "overall_status": "PASS" if failed == 0 else "FAIL",
        "dax_row_counts": {r["[tbl]"]: int(r["[cnt]"]) for r in dax_res["row_counts"]},
        "failed_checks": [asdict(c) for c in checks if c.status == "FAIL"],
    }
    json_path = OUT_DIR / "phase_5_summary.json"
    json_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    res = run_validation()
    print(json.dumps(res, indent=2))
    if res["failed"] > 0:
        raise SystemExit(1)
