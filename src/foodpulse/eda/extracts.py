"""Phase 1 full-table Python EDA aggregations, statistical tests, and financial reconciliation."""

from __future__ import annotations

import gc
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from .config import COMPLETE_ORDER_MONTHS, PHASE_0_BENCHMARKS, Phase1Config

logger = logging.getLogger("foodpulse.eda.extracts")


def validate_financial_reconciliation(
    metrics: dict[str, Any],
    benchmarks: dict[str, float | int] | None = None,
    tolerance: float = 0.02,
) -> list[dict[str, Any]]:
    """Run explicit assertions verifying Phase 1 KPI totals reconcile cleanly with Phase 0."""
    checks: list[dict[str, Any]] = []
    bm = PHASE_0_BENCHMARKS if benchmarks is None else benchmarks

    # Internal accounting identities (always hold on any valid dataset)
    net_merch = metrics["completed_net_merchandise_revenue_bdt"]
    calc_net_merch = round(
        metrics["completed_order_subtotal_bdt"] - metrics["completed_coupon_discounts_bdt"], 2
    )
    assert abs(net_merch - calc_net_merch) <= tolerance, (
        f"Net Merchandise identity failed: {net_merch} vs {calc_net_merch}"
    )

    calc_gross_billed = round(
        net_merch + metrics["completed_delivery_fees_bdt"] + metrics["completed_vat_tax_bdt"], 2
    )
    assert abs(metrics["completed_gross_billed_bdt"] - calc_gross_billed) <= tolerance, (
        f"Gross Billed identity failed: {metrics['completed_gross_billed_bdt']} vs {calc_gross_billed}"
    )

    calc_subtotal_from_gross = round(
        metrics["completed_gross_item_value_bdt"] - metrics["completed_item_discounts_bdt"], 2
    )
    assert abs(metrics["completed_order_subtotal_bdt"] - calc_subtotal_from_gross) <= tolerance, (
        f"Gross Item - Item Discounts != Subtotal: {calc_subtotal_from_gross} vs {metrics['completed_order_subtotal_bdt']}"
    )

    assert abs(metrics["completed_gross_billed_bdt"] - metrics["paid_payments_total_bdt"]) <= tolerance, (
        f"Completed Billed != Paid Payments: {metrics['completed_gross_billed_bdt']} vs {metrics['paid_payments_total_bdt']}"
    )

    # Benchmark comparisons against Phase 0 (when running against the full official dataset)
    for key, expected in bm.items():
        if key not in metrics:
            continue
        actual = metrics[key]
        diff = round(float(actual) - float(expected), 4)
        passed = abs(diff) <= tolerance
        checks.append(
            {
                "metric_key": key,
                "phase0_verified": expected,
                "phase1_computed": actual,
                "difference": diff,
                "status": "PASS" if passed else "FAIL",
            }
        )
        assert passed, f"Phase 0 benchmark mismatch for {key}: expected={expected}, actual={actual}, diff={diff}"

    return checks


def build_phase1_extracts(config: Phase1Config) -> dict[str, Any]:
    """Read immutable raw CSVs with explicit dtypes, compute all Phase 1 extracts & statistical tests."""
    config.ensure_output_dirs()
    ds = config.raw_dataset_dir
    out = config.extracts_dir

    # 1. Load small lookup dimensions (PII-free columns only!)
    logger.info("Loading PII-free reference tables (branches, categories, products, zones, coupons)")
    branches = pd.read_csv(
        ds / "branches.csv",
        usecols=["id", "name", "latitude", "longitude", "is_active"],
        dtype={"id": "int64", "name": "string"},
    ).rename(columns={"id": "branch_id", "name": "branch_name"})

    categories = pd.read_csv(
        ds / "categories.csv",
        usecols=["id", "name", "display_order"],
        dtype={"id": "int64", "name": "string", "display_order": "int64"},
    ).rename(columns={"id": "category_id", "name": "category_name"})

    products = pd.read_csv(
        ds / "products.csv",
        usecols=["id", "category_id", "name", "price", "discounted_price", "is_seasonal", "is_available"],
        dtype={"id": "int64", "category_id": "int64", "name": "string", "price": "float64"},
    ).rename(columns={"id": "product_id", "name": "product_name"}).merge(
        categories[["category_id", "category_name"]], on="category_id", how="left"
    )

    zones = pd.read_csv(
        ds / "delivery_zones.csv",
        usecols=["id", "name", "delivery_fee", "min_order_amount", "estimated_minutes"],
        dtype={"id": "int64", "name": "string", "delivery_fee": "float64", "min_order_amount": "float64", "estimated_minutes": "int64"},
    ).rename(columns={"id": "zone_id", "name": "zone_name", "delivery_fee": "zone_delivery_fee"})

    addresses = pd.read_csv(
        ds / "customer_addresses.csv",
        usecols=["id", "zone_id"],
        dtype={"id": "int64", "zone_id": "Int64"},
    ).rename(columns={"id": "address_id"})

    coupons = pd.read_csv(
        ds / "coupons.csv",
        usecols=["id", "code", "title", "discount_type", "discount_value", "min_order_amount", "max_discount", "usage_limit", "used_count", "is_active"],
        dtype={"id": "int64", "code": "string", "discount_type": "string"},
    ).rename(columns={"id": "coupon_id", "code": "coupon_code", "used_count": "stale_used_count"})

    # 2. Load orders with explicit dtypes (PII snapshot columns explicitly excluded!)
    logger.info("Loading orders.csv (PII-free columns only)")
    orders = pd.read_csv(
        ds / "orders.csv",
        usecols=[
            "id", "customer_id", "branch_id", "order_type", "address_id", "coupon_id",
            "status", "subtotal", "discount_amount", "coupon_discount", "delivery_fee",
            "tax", "total_amount", "loyalty_earned", "loyalty_used", "placed_at", "completed_at",
        ],
        dtype={
            "id": "int64",
            "customer_id": "int64",
            "branch_id": "int64",
            "order_type": "category",
            "address_id": "Int64",
            "coupon_id": "Int64",
            "status": "category",
            "subtotal": "float64",
            "discount_amount": "float64",
            "coupon_discount": "float64",
            "delivery_fee": "float64",
            "tax": "float64",
            "total_amount": "float64",
            "loyalty_earned": "int64",
            "loyalty_used": "int64",
        },
    )
    orders["placed_dt"] = pd.to_datetime(orders["placed_at"], format="mixed")
    orders["order_date"] = orders["placed_dt"].dt.strftime("%Y-%m-%d")
    orders["year_month"] = orders["placed_dt"].dt.strftime("%Y-%m")
    orders["day_of_week"] = orders["placed_dt"].dt.day_name()
    orders["dow_num"] = orders["placed_dt"].dt.day_of_week
    orders["hour"] = orders["placed_dt"].dt.hour
    orders["is_completed"] = orders["status"] == "completed"
    orders["net_merch_rev"] = orders["subtotal"] - orders["coupon_discount"]
    orders["net_oper_rev"] = orders["net_merch_rev"] + orders["delivery_fee"]
    orders["total_discount"] = orders["discount_amount"] + orders["coupon_discount"]
    orders["gross_item_value_hdr"] = orders["subtotal"] + orders["discount_amount"]

    # Attach branch_name and zone_id (strict 1:1 PK lookups — zero fan-out)
    orders = orders.merge(branches[["branch_id", "branch_name"]], on="branch_id", how="left")
    orders = orders.merge(addresses, on="address_id", how="left")
    orders = orders.merge(zones[["zone_id", "zone_name", "zone_delivery_fee", "estimated_minutes"]], on="zone_id", how="left")

    completed_orders = orders[orders["is_completed"]]

    # 3. Order Status Summary (all 1M orders, authoritative orders.status)
    logger.info("Building order status, daily, monthly, and hourly/DOW extracts")
    status_summary = (
        orders.groupby(["status", "order_type"], observed=True)
        .agg(
            order_count=("id", "count"),
            gross_item_value_bdt=("gross_item_value_hdr", "sum"),
            item_discounts_bdt=("discount_amount", "sum"),
            order_subtotal_bdt=("subtotal", "sum"),
            coupon_discounts_bdt=("coupon_discount", "sum"),
            net_merch_revenue_bdt=("net_merch_rev", "sum"),
            delivery_fees_bdt=("delivery_fee", "sum"),
            vat_tax_bdt=("tax", "sum"),
            gross_billed_bdt=("total_amount", "sum"),
            completed_at_populated=("completed_at", lambda s: int(s.notna().sum())),
        )
        .reset_index()
    )
    status_summary["dq_flag"] = np.where(
        (status_summary["order_type"] == "dine_in") & (status_summary["status"] == "out_for_delivery"),
        "INVALID_CHANNEL_STATUS (6 rows)",
        "OK",
    )
    status_summary.to_csv(out / "order_status_summary.csv", index=False)

    # 4. Daily × Branch × Channel Summary (vectorized: completed orders + total orders)
    daily_tot = (
        orders.groupby(["order_date", "year_month", "branch_id", "branch_name", "order_type"], observed=True)
        .agg(total_orders=("id", "count"))
        .reset_index()
    )
    daily_comp = (
        completed_orders.groupby(["order_date", "year_month", "branch_id", "branch_name", "order_type"], observed=True)
        .agg(
            completed_orders=("id", "count"),
            completed_gross_item_value_bdt=("gross_item_value_hdr", "sum"),
            completed_item_discounts_bdt=("discount_amount", "sum"),
            completed_order_subtotal_bdt=("subtotal", "sum"),
            completed_coupon_discounts_bdt=("coupon_discount", "sum"),
            completed_net_merch_revenue_bdt=("net_merch_rev", "sum"),
            completed_delivery_fees_bdt=("delivery_fee", "sum"),
            completed_net_oper_revenue_bdt=("net_oper_rev", "sum"),
            completed_vat_tax_bdt=("tax", "sum"),
            completed_gross_billed_bdt=("total_amount", "sum"),
        )
        .reset_index()
    )
    daily_bc = daily_tot.merge(
        daily_comp,
        on=["order_date", "year_month", "branch_id", "branch_name", "order_type"],
        how="left",
    ).fillna(0)
    daily_bc["completed_orders"] = daily_bc["completed_orders"].astype("int64")
    daily_bc["is_complete_order_month"] = daily_bc["year_month"].isin(COMPLETE_ORDER_MONTHS)
    daily_bc.to_csv(out / "daily_branch_channel_summary.csv", index=False)

    # 5. Monthly KPI Summary (with active days & daily-normalized averages for honest MoM!)
    monthly_kpi = (
        completed_orders.groupby("year_month")
        .agg(
            active_days=("order_date", "nunique"),
            completed_orders=("id", "count"),
            gross_item_value_bdt=("gross_item_value_hdr", "sum"),
            item_discounts_bdt=("discount_amount", "sum"),
            order_subtotal_bdt=("subtotal", "sum"),
            coupon_discounts_bdt=("coupon_discount", "sum"),
            net_merch_revenue_bdt=("net_merch_rev", "sum"),
            delivery_fees_bdt=("delivery_fee", "sum"),
            net_oper_revenue_bdt=("net_oper_rev", "sum"),
            vat_tax_bdt=("tax", "sum"),
            gross_billed_bdt=("total_amount", "sum"),
        )
        .reset_index()
        .sort_values("year_month")
    )
    monthly_kpi["is_complete_order_month"] = monthly_kpi["year_month"].isin(COMPLETE_ORDER_MONTHS)
    monthly_kpi["avg_daily_orders"] = (monthly_kpi["completed_orders"] / monthly_kpi["active_days"]).round(2)
    monthly_kpi["avg_daily_net_merch_bdt"] = (monthly_kpi["net_merch_revenue_bdt"] / monthly_kpi["active_days"]).round(2)
    monthly_kpi["aov_net_merch_bdt"] = (monthly_kpi["net_merch_revenue_bdt"] / monthly_kpi["completed_orders"]).round(2)
    monthly_kpi["aov_gross_billed_bdt"] = (monthly_kpi["gross_billed_bdt"] / monthly_kpi["completed_orders"]).round(2)
    # Compute MoM growth ONLY across complete months (NaN on partial boundary months)
    full_mask = monthly_kpi["is_complete_order_month"]
    monthly_kpi["mom_net_merch_growth_pct"] = np.nan
    monthly_kpi.loc[full_mask, "mom_net_merch_growth_pct"] = (
        monthly_kpi.loc[full_mask, "net_merch_revenue_bdt"].pct_change() * 100.0
    ).round(2)
    monthly_kpi["mom_daily_avg_net_merch_growth_pct"] = (
        monthly_kpi["avg_daily_net_merch_bdt"].pct_change() * 100.0
    ).round(2)
    monthly_kpi.to_csv(out / "monthly_kpi_summary.csv", index=False)

    # 6. Day-of-Week × Hour-of-Day Summary (completed orders)
    hourly_dow = (
        completed_orders.groupby(["dow_num", "day_of_week", "hour"])
        .agg(
            completed_orders=("id", "count"),
            net_merch_revenue_bdt=("net_merch_rev", "sum"),
            gross_billed_bdt=("total_amount", "sum"),
        )
        .reset_index()
        .sort_values(["dow_num", "hour"])
    )
    hourly_dow["aov_gross_billed_bdt"] = (hourly_dow["gross_billed_bdt"] / hourly_dow["completed_orders"]).round(2)
    hourly_dow.to_csv(out / "hourly_dayofweek_summary.csv", index=False)

    # 7. Branch × Channel Performance Summary + Statistical Parity Tests
    branch_channel = (
        completed_orders.groupby(["branch_id", "branch_name", "order_type"], observed=True)
        .agg(
            completed_orders=("id", "count"),
            gross_item_value_bdt=("gross_item_value_hdr", "sum"),
            item_discounts_bdt=("discount_amount", "sum"),
            order_subtotal_bdt=("subtotal", "sum"),
            coupon_discounts_bdt=("coupon_discount", "sum"),
            net_merch_revenue_bdt=("net_merch_rev", "sum"),
            delivery_fees_bdt=("delivery_fee", "sum"),
            net_oper_revenue_bdt=("net_oper_rev", "sum"),
            vat_tax_bdt=("tax", "sum"),
            gross_billed_bdt=("total_amount", "sum"),
            coupon_orders=("coupon_id", lambda s: int(s.notna().sum())),
        )
        .reset_index()
    )
    branch_channel["aov_net_merch_bdt"] = (branch_channel["net_merch_revenue_bdt"] / branch_channel["completed_orders"]).round(2)
    branch_channel["aov_gross_billed_bdt"] = (branch_channel["gross_billed_bdt"] / branch_channel["completed_orders"]).round(2)
    branch_channel["coupon_usage_rate_pct"] = (branch_channel["coupon_orders"] / branch_channel["completed_orders"] * 100.0).round(2)
    branch_channel["revenue_share_pct"] = (
        branch_channel["net_merch_revenue_bdt"] / branch_channel["net_merch_revenue_bdt"].sum() * 100.0
    ).round(2)
    branch_channel.to_csv(out / "branch_channel_summary.csv", index=False)

    # Statistical tests across branches (Chi-square on order counts; one-way ANOVA on order net_merch_rev)
    branch_totals = completed_orders.groupby("branch_id")["id"].count()
    chi2_branch, p_branch = stats.chisquare(branch_totals.to_numpy())
    branch_groups = [grp["net_merch_rev"].to_numpy() for _, grp in completed_orders.groupby("branch_id")]
    f_branch_aov, p_branch_aov = stats.f_oneway(*branch_groups)

    # 8. Coupon & Discount Analysis (never using stale coupons.used_count!)
    logger.info("Building coupon & discount stacking extracts")
    discount_layer = np.select(
        [
            (completed_orders["discount_amount"] > 0) & (completed_orders["coupon_discount"] > 0),
            (completed_orders["discount_amount"] > 0) & (completed_orders["coupon_discount"] == 0),
            (completed_orders["discount_amount"] == 0) & (completed_orders["coupon_discount"] > 0),
        ],
        ["Both Item + Coupon Discount", "Item Discount Only", "Coupon Discount Only"],
        default="No Discount",
    )
    discount_stack = (
        completed_orders.assign(discount_tier=discount_layer)
        .groupby("discount_tier")
        .agg(
            completed_orders=("id", "count"),
            gross_item_value_bdt=("gross_item_value_hdr", "sum"),
            item_discounts_bdt=("discount_amount", "sum"),
            coupon_discounts_bdt=("coupon_discount", "sum"),
            net_merch_revenue_bdt=("net_merch_rev", "sum"),
            gross_billed_bdt=("total_amount", "sum"),
        )
        .reset_index()
    )
    discount_stack["order_share_pct"] = (discount_stack["completed_orders"] / len(completed_orders) * 100.0).round(2)
    discount_stack["avg_gross_item_bdt"] = (discount_stack["gross_item_value_bdt"] / discount_stack["completed_orders"]).round(2)
    discount_stack["avg_net_merch_bdt"] = (discount_stack["net_merch_revenue_bdt"] / discount_stack["completed_orders"]).round(2)
    discount_stack["effective_discount_rate_pct"] = (
        (discount_stack["item_discounts_bdt"] + discount_stack["coupon_discounts_bdt"])
        / discount_stack["gross_item_value_bdt"]
        * 100.0
    ).round(2)
    discount_stack.to_csv(out / "discount_stacking_summary.csv", index=False)

    coupon_perf = (
        completed_orders[completed_orders["coupon_id"].notna()]
        .groupby("coupon_id")
        .agg(
            completed_redemptions=("id", "count"),
            dine_in_redemptions=("order_type", lambda s: int((s == "dine_in").sum())),
            delivery_redemptions=("order_type", lambda s: int((s == "delivery").sum())),
            total_coupon_discount_bdt=("coupon_discount", "sum"),
            associated_gross_item_bdt=("gross_item_value_hdr", "sum"),
            associated_net_merch_bdt=("net_merch_rev", "sum"),
            associated_gross_billed_bdt=("total_amount", "sum"),
        )
        .reset_index()
        .merge(coupons, on="coupon_id", how="left")
    )
    coupon_perf["avg_coupon_discount_bdt"] = (coupon_perf["total_coupon_discount_bdt"] / coupon_perf["completed_redemptions"]).round(2)
    coupon_perf["avg_order_net_merch_bdt"] = (coupon_perf["associated_net_merch_bdt"] / coupon_perf["completed_redemptions"]).round(2)
    coupon_perf["redemption_share_pct"] = (coupon_perf["completed_redemptions"] / coupon_perf["completed_redemptions"].sum() * 100.0).round(2)
    coupon_perf.to_csv(out / "coupon_discount_summary.csv", index=False)

    # 9. Delivery Fee Mismatch Investigation (objective — do NOT assume which source is correct!)
    logger.info("Investigating delivery_fee vs delivery_zones.delivery_fee mismatch")
    deliv_orders = completed_orders[completed_orders["order_type"] == "delivery"]
    fee_inv = (
        deliv_orders.groupby(["zone_id", "zone_name", "zone_delivery_fee", "delivery_fee", "branch_name"], observed=True)
        .agg(
            delivery_orders=("id", "count"),
            min_subtotal_bdt=("subtotal", "min"),
            median_subtotal_bdt=("subtotal", "median"),
            max_subtotal_bdt=("subtotal", "max"),
            sum_billed_delivery_fee_bdt=("delivery_fee", "sum"),
        )
        .reset_index()
    )
    fee_inv["zone_ref_implied_fee_bdt"] = (fee_inv["delivery_orders"] * fee_inv["zone_delivery_fee"]).round(2)
    fee_inv["fee_diff_billed_minus_zone_ref_bdt"] = (fee_inv["sum_billed_delivery_fee_bdt"] - fee_inv["zone_ref_implied_fee_bdt"]).round(2)
    fee_inv["matches_zone_fee"] = fee_inv["delivery_fee"] == fee_inv["zone_delivery_fee"]
    fee_inv.to_csv(out / "delivery_fee_mismatch_investigation.csv", index=False)

    # Also summarize delivery fee by zone cleanly
    deliv_zone_summary = (
        deliv_orders.groupby(["zone_id", "zone_name", "zone_delivery_fee", "estimated_minutes"], observed=True)
        .agg(
            completed_delivery_orders=("id", "count"),
            orders_billed_50_bdt=("delivery_fee", lambda s: int((s == 50.0).sum())),
            orders_billed_60_bdt=("delivery_fee", lambda s: int((s == 60.0).sum())),
            avg_billed_delivery_fee_bdt=("delivery_fee", "mean"),
            sum_billed_delivery_fee_bdt=("delivery_fee", "sum"),
            net_merch_revenue_bdt=("net_merch_rev", "sum"),
        )
        .reset_index()
    )
    deliv_zone_summary["avg_billed_delivery_fee_bdt"] = deliv_zone_summary["avg_billed_delivery_fee_bdt"].round(2)
    deliv_zone_summary["implied_zone_table_fee_bdt"] = (
        deliv_zone_summary["completed_delivery_orders"] * deliv_zone_summary["zone_delivery_fee"]
    ).round(2)
    deliv_zone_summary["variance_billed_vs_zone_bdt"] = (
        deliv_zone_summary["sum_billed_delivery_fee_bdt"] - deliv_zone_summary["implied_zone_table_fee_bdt"]
    ).round(2)
    deliv_zone_summary["pct_matching_zone_fee"] = np.where(
        deliv_zone_summary["zone_delivery_fee"] == 50.0,
        (deliv_zone_summary["orders_billed_50_bdt"] / deliv_zone_summary["completed_delivery_orders"] * 100.0).round(2),
        np.where(
            deliv_zone_summary["zone_delivery_fee"] == 60.0,
            (deliv_zone_summary["orders_billed_60_bdt"] / deliv_zone_summary["completed_delivery_orders"] * 100.0).round(2),
            0.0,
        ),
    )
    deliv_zone_summary.to_csv(out / "delivery_zone_summary.csv", index=False)

    # 10. Customer Distribution Extract (5,000 anonymized customers — ZERO PII!)
    logger.info("Building anonymized 5,000-customer uniformity extract")
    cust_dist = (
        completed_orders.groupby("customer_id")
        .agg(
            completed_orders=("id", "count"),
            delivery_orders=("order_type", lambda s: int((s == "delivery").sum())),
            coupon_orders=("coupon_id", lambda s: int(s.notna().sum())),
            net_merch_revenue_bdt=("net_merch_rev", "sum"),
            gross_billed_bdt=("total_amount", "sum"),
            active_months=("year_month", "nunique"),
            distinct_branches=("branch_id", "nunique"),
            first_order_date=("order_date", "min"),
            last_order_date=("order_date", "max"),
        )
        .reset_index()
    )
    cust_dist["customer_code"] = cust_dist["customer_id"].map(lambda x: f"CUST-{int(x):05d}")
    cust_dist["delivery_share_pct"] = (cust_dist["delivery_orders"] / cust_dist["completed_orders"] * 100.0).round(2)
    cust_dist["coupon_share_pct"] = (cust_dist["coupon_orders"] / cust_dist["completed_orders"] * 100.0).round(2)
    cust_dist["avg_order_billed_bdt"] = (cust_dist["gross_billed_bdt"] / cust_dist["completed_orders"]).round(2)
    cust_out_cols = [
        "customer_code", "completed_orders", "delivery_orders", "coupon_orders",
        "delivery_share_pct", "coupon_share_pct", "net_merch_revenue_bdt",
        "gross_billed_bdt", "avg_order_billed_bdt", "active_months",
        "distinct_branches", "first_order_date", "last_order_date",
    ]
    cust_dist[cust_out_cols].to_csv(out / "customer_distribution_summary.csv", index=False)

    chi2_cust, p_cust = stats.chisquare(cust_dist["completed_orders"].to_numpy())

    # Map order_id -> (branch_id, is_completed) for chunked order_items & reviews joins without duplicating orders
    max_oid = int(orders["id"].max())
    oid_branch = np.zeros(max_oid + 1, dtype=np.int16)
    oid_completed = np.zeros(max_oid + 1, dtype=bool)
    oid_status_code = np.empty(max_oid + 1, dtype=object)
    oids_np = orders["id"].to_numpy()
    oid_branch[oids_np] = orders["branch_id"].to_numpy()
    oid_completed[oids_np] = orders["is_completed"].to_numpy()
    oid_status_code[oids_np] = orders["status"].astype(str).to_numpy()

    # Save headline order metrics before freeing orders DataFrame
    metrics: dict[str, Any] = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "total_orders": int(len(orders)),
        "completed_orders": int(len(completed_orders)),
        "cancelled_orders": int((orders["status"] == "cancelled").sum()),
        "in_flight_orders": int(len(orders) - len(completed_orders) - (orders["status"] == "cancelled").sum()),
        "completed_delivery_orders": int((completed_orders["order_type"] == "delivery").sum()),
        "completed_dine_in_orders": int((completed_orders["order_type"] == "dine_in").sum()),
        "completed_gross_item_value_bdt": round(float(completed_orders["gross_item_value_hdr"].sum()), 2),
        "completed_item_discounts_bdt": round(float(completed_orders["discount_amount"].sum()), 2),
        "completed_order_subtotal_bdt": round(float(completed_orders["subtotal"].sum()), 2),
        "completed_coupon_discounts_bdt": round(float(completed_orders["coupon_discount"].sum()), 2),
        "completed_net_merchandise_revenue_bdt": round(float(completed_orders["net_merch_rev"].sum()), 2),
        "completed_delivery_fees_bdt": round(float(completed_orders["delivery_fee"].sum()), 2),
        "completed_net_operating_revenue_bdt": round(float(completed_orders["net_oper_rev"].sum()), 2),
        "completed_vat_tax_bdt": round(float(completed_orders["tax"].sum()), 2),
        "completed_gross_billed_bdt": round(float(completed_orders["total_amount"].sum()), 2),
        "all_orders_gross_billed_bdt": round(float(orders["total_amount"].sum()), 2),
        "completed_aov_net_merch_bdt": round(float(completed_orders["net_merch_rev"].mean()), 2),
        "completed_aov_gross_billed_bdt": round(float(completed_orders["total_amount"].mean()), 2),
        "total_customers": int(len(cust_dist)),
        "statistical_tests": {
            "branch_order_uniformity_chi2": round(float(chi2_branch), 4),
            "branch_order_uniformity_p": round(float(p_branch), 4),
            "branch_net_merch_aov_anova_f": round(float(f_branch_aov), 4),
            "branch_net_merch_aov_anova_p": round(float(p_branch_aov), 4),
            "customer_completed_orders_uniformity_chi2": round(float(chi2_cust), 2),
            "customer_completed_orders_uniformity_p": round(float(p_cust), 4),
            "customer_orders_mean": round(float(cust_dist["completed_orders"].mean()), 4),
            "customer_orders_std": round(float(cust_dist["completed_orders"].std(ddof=1)), 4),
            "customer_orders_cv": round(float(cust_dist["completed_orders"].std(ddof=1) / cust_dist["completed_orders"].mean()), 4),
        },
        "delivery_fee_mismatch": {
            "completed_delivery_orders": int(len(deliv_orders)),
            "orders_billed_50_bdt": int((deliv_orders["delivery_fee"] == 50.0).sum()),
            "orders_billed_60_bdt": int((deliv_orders["delivery_fee"] == 60.0).sum()),
            "orders_matching_zone_fee": int((deliv_orders["delivery_fee"] == deliv_orders["zone_delivery_fee"]).sum()),
            "pct_matching_zone_fee": round(float((deliv_orders["delivery_fee"] == deliv_orders["zone_delivery_fee"]).mean() * 100.0), 2),
            "sum_billed_delivery_fees_bdt": round(float(deliv_orders["delivery_fee"].sum()), 2),
            "sum_zone_table_implied_fees_bdt": round(float(deliv_orders["zone_delivery_fee"].sum()), 2),
            "net_variance_billed_minus_zone_bdt": round(float(deliv_orders["delivery_fee"].sum() - deliv_orders["zone_delivery_fee"].sum()), 2),
        },
    }

    del orders, completed_orders, deliv_orders, cust_dist
    gc.collect()

    # 11. Chunked Product × Category × Branch Analysis from order_items.csv (2.5M rows)
    logger.info("Aggregating order_items.csv in chunks (strict item grain)")
    pb_frames = []
    total_oi_rows = 0
    comp_oi_rows = 0
    comp_oi_gross = 0.0
    comp_oi_disc = 0.0
    comp_oi_sub = 0.0

    for chunk in pd.read_csv(
        ds / "order_items.csv",
        usecols=["order_id", "product_id", "quantity", "unit_price", "discount", "subtotal"],
        chunksize=config.chunk_size,
        dtype={"order_id": "int64", "product_id": "int64", "quantity": "int64", "unit_price": "float64", "discount": "float64", "subtotal": "float64"},
    ):
        total_oi_rows += len(chunk)
        oids = chunk["order_id"].to_numpy()
        is_c = oid_completed[oids]
        c_chunk = chunk.loc[is_c].copy()
        comp_oi_rows += len(c_chunk)
        c_chunk["branch_id"] = oid_branch[c_chunk["order_id"].to_numpy()]
        c_chunk["gross_item_value"] = c_chunk["quantity"] * c_chunk["unit_price"]
        comp_oi_gross += float(c_chunk["gross_item_value"].sum())
        comp_oi_disc += float(c_chunk["discount"].sum())
        comp_oi_sub += float(c_chunk["subtotal"].sum())

        grp = c_chunk.groupby(["branch_id", "product_id"], as_index=False).agg(
            order_lines=("order_id", "count"),
            units_sold=("quantity", "sum"),
            gross_item_value_bdt=("gross_item_value", "sum"),
            item_discounts_bdt=("discount", "sum"),
            net_item_subtotal_bdt=("subtotal", "sum"),
        )
        pb_frames.append(grp)

    prod_branch = (
        pd.concat(pb_frames, ignore_index=True)
        .groupby(["branch_id", "product_id"], as_index=False)
        .sum()
        .merge(branches[["branch_id", "branch_name"]], on="branch_id", how="left")
        .merge(products[["product_id", "product_name", "category_id", "category_name", "price", "discounted_price", "is_seasonal"]], on="product_id", how="left")
    )
    prod_branch["avg_unit_price_bdt"] = (prod_branch["gross_item_value_bdt"] / prod_branch["units_sold"]).round(2)
    prod_branch["item_discount_rate_pct"] = (prod_branch["item_discounts_bdt"] / prod_branch["gross_item_value_bdt"] * 100.0).round(2)
    prod_branch["share_of_item_sales_pct"] = (prod_branch["net_item_subtotal_bdt"] / prod_branch["net_item_subtotal_bdt"].sum() * 100.0).round(2)
    prod_branch = prod_branch.sort_values(["branch_id", "net_item_subtotal_bdt"], ascending=[True, False])
    prod_branch.to_csv(out / "product_category_branch_summary.csv", index=False)

    # Product rollup & Category rollup
    prod_summary = (
        prod_branch.groupby(["product_id", "product_name", "category_name", "price", "discounted_price", "is_seasonal"], dropna=False, as_index=False)
        .agg(
            order_lines=("order_lines", "sum"),
            units_sold=("units_sold", "sum"),
            gross_item_value_bdt=("gross_item_value_bdt", "sum"),
            item_discounts_bdt=("item_discounts_bdt", "sum"),
            net_item_subtotal_bdt=("net_item_subtotal_bdt", "sum"),
        )
        .sort_values("net_item_subtotal_bdt", ascending=False)
    )
    prod_summary["item_discount_rate_pct"] = (prod_summary["item_discounts_bdt"] / prod_summary["gross_item_value_bdt"] * 100.0).round(2)
    prod_summary["revenue_share_pct"] = (prod_summary["net_item_subtotal_bdt"] / prod_summary["net_item_subtotal_bdt"].sum() * 100.0).round(2)
    prod_summary.to_csv(out / "product_summary.csv", index=False)

    cat_summary = (
        prod_branch.groupby(["category_id", "category_name"], as_index=False)
        .agg(
            product_count=("product_id", "nunique"),
            order_lines=("order_lines", "sum"),
            units_sold=("units_sold", "sum"),
            gross_item_value_bdt=("gross_item_value_bdt", "sum"),
            item_discounts_bdt=("item_discounts_bdt", "sum"),
            net_item_subtotal_bdt=("net_item_subtotal_bdt", "sum"),
        )
        .sort_values("net_item_subtotal_bdt", ascending=False)
    )
    cat_summary["item_discount_rate_pct"] = (cat_summary["item_discounts_bdt"] / cat_summary["gross_item_value_bdt"] * 100.0).round(2)
    cat_summary["revenue_share_pct"] = (cat_summary["net_item_subtotal_bdt"] / cat_summary["net_item_subtotal_bdt"].sum() * 100.0).round(2)
    cat_summary["units_share_pct"] = (cat_summary["units_sold"] / cat_summary["units_sold"].sum() * 100.0).round(2)
    cat_summary.to_csv(out / "category_summary.csv", index=False)

    metrics["order_items_rows"] = int(total_oi_rows)
    metrics["completed_order_items_rows"] = int(comp_oi_rows)
    metrics["completed_items_gross_check_bdt"] = round(comp_oi_gross, 2)
    metrics["completed_items_disc_check_bdt"] = round(comp_oi_disc, 2)
    metrics["completed_items_subtotal_check_bdt"] = round(comp_oi_sub, 2)
    assert abs(comp_oi_sub - metrics["completed_order_subtotal_bdt"]) <= 0.02, "Item subtotal != Order subtotal!"
    assert abs(comp_oi_gross - metrics["completed_gross_item_value_bdt"]) <= 0.02, "Item gross != Order gross!"

    # 12. Payments & Refunds Summary
    logger.info("Aggregating payments.csv and refunds.csv")
    payments = pd.read_csv(
        ds / "payments.csv",
        usecols=["id", "order_id", "method", "amount", "status"],
        dtype={"id": "int64", "order_id": "int64", "method": "category", "amount": "float64", "status": "category"},
    )
    refunds = pd.read_csv(ds / "refunds.csv", usecols=["id", "order_id", "payment_id", "amount", "status"])
    pay_summary = (
        payments.groupby(["method", "status"], observed=True)
        .agg(payment_count=("id", "count"), total_amount_bdt=("amount", "sum"), avg_amount_bdt=("amount", "mean"))
        .reset_index()
    )
    pay_summary["avg_amount_bdt"] = pay_summary["avg_amount_bdt"].round(2)
    pay_summary["share_of_payments_pct"] = (pay_summary["payment_count"] / len(payments) * 100.0).round(2)
    pay_summary.to_csv(out / "payment_summary.csv", index=False)

    paid_by_method = payments.loc[payments["status"] == "paid"].groupby("method", observed=True)["id"].count()
    chi2_pay, p_pay = stats.chisquare(paid_by_method.to_numpy())

    metrics["paid_payments_total_bdt"] = round(float(payments.loc[payments["status"] == "paid", "amount"].sum()), 2)
    metrics["pending_payments_total_bdt"] = round(float(payments.loc[payments["status"] == "pending", "amount"].sum()), 2)
    metrics["refunded_payments_total_bdt"] = round(float(payments.loc[payments["status"] == "refunded", "amount"].sum()), 2)
    metrics["processed_refunds_bdt"] = round(float(refunds.loc[refunds["status"] == "processed", "amount"].sum()), 2)
    metrics["statistical_tests"]["payment_method_uniformity_chi2"] = round(float(chi2_pay), 4)
    metrics["statistical_tests"]["payment_method_uniformity_p"] = round(float(p_pay), 4)
    del payments, refunds
    gc.collect()

    # 13. Reviews & Ratings Summary (748,743 rows, PII-free, explicit 3-5 star caveat)
    logger.info("Aggregating reviews.csv")
    reviews = pd.read_csv(
        ds / "reviews.csv",
        usecols=["id", "product_id", "order_id", "rating", "is_approved"],
        dtype={"id": "int64", "product_id": "int64", "order_id": "int64", "rating": "int64"},
    )
    reviews["branch_id"] = oid_branch[reviews["order_id"].to_numpy()]
    reviews["is_completed_order_review"] = oid_completed[reviews["order_id"].to_numpy()]
    reviews["linked_order_status"] = oid_status_code[reviews["order_id"].to_numpy()]

    rev_prod = (
        reviews.groupby(["product_id", "is_completed_order_review"], as_index=False)
        .agg(
            review_count=("id", "count"),
            avg_rating=("rating", "mean"),
            rating_5_count=("rating", lambda s: int((s == 5).sum())),
            rating_4_count=("rating", lambda s: int((s == 4).sum())),
            rating_3_count=("rating", lambda s: int((s == 3).sum())),
            rating_1_2_count=("rating", lambda s: int((s <= 2).sum())),
        )
        .merge(products[["product_id", "product_name", "category_name"]], on="product_id", how="left")
    )
    rev_prod["avg_rating"] = rev_prod["avg_rating"].round(4)
    rev_prod.to_csv(out / "review_rating_summary.csv", index=False)

    rev_branch = (
        reviews[reviews["is_completed_order_review"]]
        .groupby("branch_id", as_index=False)
        .agg(
            review_count=("id", "count"),
            avg_rating=("rating", "mean"),
            rating_5_pct=("rating", lambda s: round(float((s == 5).mean() * 100.0), 2)),
            rating_4_pct=("rating", lambda s: round(float((s == 4).mean() * 100.0), 2)),
            rating_3_pct=("rating", lambda s: round(float((s == 3).mean() * 100.0), 2)),
        )
        .merge(branches[["branch_id", "branch_name"]], on="branch_id", how="left")
    )
    rev_branch["avg_rating"] = rev_branch["avg_rating"].round(4)
    rev_branch.to_csv(out / "review_branch_summary.csv", index=False)

    metrics["total_reviews"] = int(len(reviews))
    metrics["completed_order_reviews"] = int(reviews["is_completed_order_review"].sum())
    metrics["non_completed_order_reviews"] = int((~reviews["is_completed_order_review"]).sum())
    metrics["overall_avg_rating"] = round(float(reviews["rating"].mean()), 4)
    metrics["rating_distribution"] = {str(k): int(v) for k, v in reviews["rating"].value_counts().sort_index().items()}
    del reviews
    gc.collect()

    # 14. Run Financial Reconciliation Assertions
    recon_checks = validate_financial_reconciliation(
        metrics,
        benchmarks=PHASE_0_BENCHMARKS if config.verify_phase0_benchmarks else {},
    )
    metrics["reconciliation_checks"] = recon_checks
    pd.DataFrame(recon_checks).to_csv(out / "phase1_reconciliation_checks.csv", index=False)

    (config.reports_dir / "phase_1_reconciliation_metrics.json").write_text(
        json.dumps(metrics, indent=2), encoding="utf-8"
    )
    logger.info("All Phase 1 extracts built and financial assertions PASSED.")
    return metrics
