"""Automated non-destructive tests for Phase 1 EDA extracts, charts, financial assertions, and Excel workbook."""

from __future__ import annotations

from pathlib import Path

import openpyxl
import pandas as pd
import pytest

from foodpulse.eda.config import Phase1Config
from foodpulse.eda.extracts import validate_financial_reconciliation
from foodpulse.eda.run_phase1 import run_phase1


@pytest.fixture()
def mini_phase1_env(tmp_path: Path) -> Phase1Config:
    """Create a self-contained mini dataset matching FoodPulse schema in tmp_path."""
    ds = tmp_path / "dataset"
    ds.mkdir(parents=True)
    p0 = tmp_path / "reports" / "phase_0"
    p0.mkdir(parents=True)

    (ds / "branches.csv").write_text(
        "id,name,address,phone,latitude,longitude,is_active,created_at,updated_at\n"
        "1,Dhanmondi Branch,Road 1,+880111,23.74,90.37,True,2025-11-01,2026-01-01\n"
        "2,Gulshan Branch,Road 2,+880222,23.78,90.41,True,2025-11-01,2026-01-01\n",
        encoding="utf-8",
    )
    (ds / "categories.csv").write_text(
        "id,name,description,display_order,is_active,created_at,updated_at\n"
        "1,Fresh Juices,Juices,1,True,2025-12-01,2026-01-01\n"
        "2,Smoothies,Smoothies,2,True,2025-12-01,2026-01-01\n",
        encoding="utf-8",
    )
    (ds / "products.csv").write_text(
        "id,category_id,name,description,price,discounted_price,is_seasonal,is_available,created_at,updated_at\n"
        "1,1,Mango Juice,Fresh,200.00,180.00,True,True,2025-12-01,2026-01-01\n"
        "2,2,Berry Smoothie,Berry,300.00,,False,True,2025-12-01,2026-01-01\n",
        encoding="utf-8",
    )
    (ds / "delivery_zones.csv").write_text(
        "id,name,delivery_fee,min_order_amount,estimated_minutes,is_active\n"
        "1,Dhanmondi Area,50.00,200.00,30,True\n"
        "2,Uttara Area,100.00,300.00,50,True\n",
        encoding="utf-8",
    )
    (ds / "customer_addresses.csv").write_text(
        "id,customer_id,zone_id,label,recipient_name,recipient_phone,address_line,area,city,postal_code,landmark,delivery_instructions,latitude,longitude,is_default,created_at\n"
        "1,1,1,Home,Alice,01700,Secret St 1,A,Dhaka,1205,LM,,23.7,90.3,True,2026-01-01\n"
        "2,2,2,Home,Bob,01701,Secret St 2,B,Dhaka,1230,LM,,23.8,90.4,True,2026-01-01\n",
        encoding="utf-8",
    )
    (ds / "coupons.csv").write_text(
        "id,code,title,description,discount_type,discount_value,min_order_amount,max_discount,usage_limit,per_customer_limit,used_count,start_date,end_date,is_active,created_at\n"
        "1,FREEDEL,Free Del,Desc,fixed,50.00,200.00,,100,1,5,2026-01-01,2026-12-31,True,2026-01-01\n",
        encoding="utf-8",
    )
    # 4 orders: 3 completed (2 delivery with fee 50 & 60 vs zone 50 & 100; 1 dine_in) + 1 cancelled
    (ds / "orders.csv").write_text(
        "id,order_number,customer_id,branch_id,order_type,table_id,address_id,coupon_id,recipient_name,recipient_phone,address_snapshot,delivery_latitude,delivery_longitude,status,subtotal,discount_amount,coupon_discount,delivery_fee,tax,total_amount,loyalty_earned,loyalty_used,notes,cancellation_reason,placed_at,completed_at,created_at,updated_at\n"
        "1,ORD-1,1,1,delivery,,1,1,Alice,01700,Secret,23.7,90.3,completed,380.00,20.00,50.00,50.00,16.50,396.50,3,0,,,2026-02-01 12:00:00,2026-02-01 12:45:00,2026-02-01 12:00:00,2026-02-01 12:45:00\n"
        "2,ORD-2,2,2,delivery,,2,,Bob,01701,Secret2,23.8,90.4,completed,600.00,0.00,0.00,60.00,30.00,690.00,6,0,,,2026-03-01 13:00:00,2026-03-01 13:45:00,2026-03-01 13:00:00,2026-03-01 13:45:00\n"
        "3,ORD-3,1,1,dine_in,1,,,,, , , ,completed,200.00,0.00,0.00,0.00,10.00,210.00,2,0,,,2026-02-02 14:00:00,2026-02-02 14:30:00,2026-02-02 14:00:00,2026-02-02 14:30:00\n"
        "4,ORD-4,2,2,dine_in,2,,,,, , , ,cancelled,300.00,0.00,0.00,0.00,15.00,315.00,0,0,,Customer cancel,2026-03-02 15:00:00,,2026-03-02 15:00:00,2026-03-02 15:05:00\n",
        encoding="utf-8",
    )
    (ds / "order_items.csv").write_text(
        "id,order_id,product_id,quantity,unit_price,discount,subtotal,special_instructions\n"
        "1,1,1,2,200.00,20.00,380.00,\n"
        "2,2,2,2,300.00,0.00,600.00,\n"
        "3,3,1,1,200.00,0.00,200.00,\n"
        "4,4,2,1,300.00,0.00,300.00,\n",
        encoding="utf-8",
    )
    (ds / "payments.csv").write_text(
        "id,order_id,method,amount,transaction_id,status,paid_at,gateway_response,created_at\n"
        "1,1,bkash,396.50,TX1,paid,2026-02-01 12:01:00,,2026-02-01 12:00:00\n"
        "2,2,cash,690.00,TX2,paid,2026-03-01 13:01:00,,2026-03-01 13:00:00\n"
        "3,3,card,210.00,TX3,paid,2026-02-02 14:01:00,,2026-02-02 14:00:00\n"
        "4,4,nagad,315.00,TX4,refunded,,,2026-03-02 15:00:00\n",
        encoding="utf-8",
    )
    (ds / "refunds.csv").write_text(
        "id,order_id,payment_id,amount,reason,status,processed_by,processed_at,created_at\n"
        "1,4,4,315.00,Cancel,processed,1,2026-03-02 16:00:00,2026-03-02 15:05:00\n",
        encoding="utf-8",
    )
    (ds / "reviews.csv").write_text(
        "id,customer_id,product_id,order_id,rating,comment,is_approved,created_at\n"
        "1,1,1,1,5,Great,True,2026-02-01 15:00:00\n"
        "2,2,2,2,4,Good,True,2026-03-01 16:00:00\n"
        "3,2,2,4,3,Cancelled review,True,2026-03-02 17:00:00\n",
        encoding="utf-8",
    )

    return Phase1Config(
        project_root=tmp_path,
        raw_dataset_dir=ds,
        phase0_reports_dir=p0,
        reports_dir=tmp_path / "reports" / "phase_1",
        excel_path=tmp_path / "excel" / "Test_FoodPulse.xlsx",
        docs_dir=tmp_path / "docs",
        chunk_size=2,
        verify_phase0_benchmarks=False,
    )


def test_financial_reconciliation_catches_double_subtraction() -> None:
    bad_metrics = {
        "completed_gross_item_value_bdt": 1000.00,
        "completed_item_discounts_bdt": 100.00,
        "completed_order_subtotal_bdt": 900.00,
        "completed_coupon_discounts_bdt": 50.00,
        # Deliberately wrong: subtracted item_discounts a second time!
        "completed_net_merchandise_revenue_bdt": 750.00,
        "completed_delivery_fees_bdt": 50.00,
        "completed_vat_tax_bdt": 42.50,
        "completed_gross_billed_bdt": 942.50,
        "paid_payments_total_bdt": 942.50,
    }
    with pytest.raises(AssertionError, match="Net Merchandise identity failed"):
        validate_financial_reconciliation(bad_metrics, benchmarks={})


def test_phase1_pipeline_end_to_end_pii_free_and_excel_formulas(mini_phase1_env: Phase1Config) -> None:
    out = run_phase1(mini_phase1_env, steps=("extracts", "charts", "excel"))

    # 1. Exact financial figures verified (3 completed orders: 396.5 + 690 + 210 = 1296.50)
    assert out["completed_orders"] == 3
    assert out["completed_net_merchandise_revenue_bdt"] == 1130.00  # (380-50) + 600 + 200
    assert out["completed_gross_billed_bdt"] == 1296.50
    assert len(out["charts_generated"]) == 8
    assert all(Path(p).exists() for p in out["charts_generated"])

    # 2. Delivery fee mismatch detected accurately (order 1 matched 50==50, order 2 mismatched 60 vs 100)
    dz = pd.read_csv(mini_phase1_env.extracts_dir / "delivery_zone_summary.csv")
    uttara = dz[dz["zone_name"] == "Uttara Area"].iloc[0]
    assert uttara["pct_matching_zone_fee"] == 0.0
    assert uttara["variance_billed_vs_zone_bdt"] == -40.0

    # 3. Zero PII leaked into any Phase 1 CSV extract
    for csv_file in mini_phase1_env.extracts_dir.glob("*.csv"):
        txt = csv_file.read_text(encoding="utf-8")
        assert "Alice" not in txt and "01700" not in txt and "Secret St" not in txt

    # 4. Excel workbook structure & live formulas verified
    wb = openpyxl.load_workbook(mini_phase1_env.excel_path, data_only=False)
    expected_sheets = {
        "Executive_KPI_Summary",
        "Sales_Analysis",
        "Branch_Performance",
        "Product_Category",
        "Payment_Analysis",
        "Coupon_&_Delivery_Fees",
        "Order_Analysis",
        "Customer_Uniformity",
        "Data_Quality_Observations",
    }
    assert expected_sheets.issubset(set(wb.sheetnames))
    ws_exec = wb["Executive_KPI_Summary"]
    assert str(ws_exec["C7"].value).startswith("=SUM(")
    assert str(ws_exec["E7"].value).startswith("=ROUND(")
    assert str(ws_exec["F7"].value).startswith("=IF(")
