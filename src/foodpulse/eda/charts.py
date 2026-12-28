"""Phase 1 business visualizations answering core FoodPulse analytical questions."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd
import seaborn as sns
from scipy import stats

from .config import Phase1Config

logger = logging.getLogger("foodpulse.eda.charts")

sns.set_theme(style="whitegrid", context="notebook")
PALETTE = {
    "navy": "#0F172A",
    "blue": "#2563EB",
    "teal": "#0D9488",
    "amber": "#D97706",
    "red": "#DC2626",
    "green": "#16A34A",
    "slate": "#64748B",
    "purple": "#7C3AED",
}


def generate_phase1_charts(config: Phase1Config, metrics: dict[str, Any] | None = None) -> list[Path]:
    """Generate 8 business-focused visualizations from Phase 1 extracts."""
    config.ensure_output_dirs()
    ext = config.extracts_dir
    fig_dir = config.figures_dir
    if metrics is None:
        metrics = json.loads((config.reports_dir / "phase_1_reconciliation_metrics.json").read_text(encoding="utf-8"))

    created: list[Path] = []

    # ------------------------------------------------------------------
    # Chart 1: Daily & Monthly Net Merchandise Revenue Trend (Partial Months Flagged)
    # ------------------------------------------------------------------
    daily_bc = pd.read_csv(ext / "daily_branch_channel_summary.csv")
    monthly = pd.read_csv(ext / "monthly_kpi_summary.csv").sort_values("year_month")
    daily = (
        daily_bc.groupby("order_date", as_index=False)
        .agg(completed_orders=("completed_orders", "sum"), net_merch=("completed_net_merch_revenue_bdt", "sum"))
        .sort_values("order_date")
    )
    daily["dt"] = pd.to_datetime(daily["order_date"])
    daily["ma7"] = daily["net_merch"].rolling(7, min_periods=1).mean()

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 5.6), dpi=150, gridspec_kw={"width_ratios": [1.45, 1]})
    ax1.plot(daily["dt"], daily["net_merch"] / 1e6, color="#93C5FD", lw=1.0, label="Daily Net Merch Revenue")
    ax1.plot(daily["dt"], daily["ma7"] / 1e6, color=PALETTE["blue"], lw=2.2, label="7-Day Moving Avg")
    ax1.axvspan(pd.Timestamp("2026-01-11"), pd.Timestamp("2026-01-31"), color="#FEF3C7", alpha=0.45, label="Partial Boundary Months (Jan/Jun)")
    ax1.axvspan(pd.Timestamp("2026-06-01"), pd.Timestamp("2026-06-21"), color="#FEF3C7", alpha=0.45)
    ax1.set_title("Daily Net Merchandise Revenue (BDT Millions)", fontsize=12, fontweight="bold")
    ax1.set_ylabel("BDT (Millions)")
    ax1.set_xlabel("Order Date (162 Consecutive Days, 0 Gaps)")
    ax1.legend(loc="lower center", fontsize=8.5)
    ax1.tick_params(axis="x", rotation=30)

    bar_colors = [PALETTE["blue"] if ok else "#F59E0B" for ok in monthly["is_complete_order_month"]]
    bars = ax2.bar(monthly["year_month"], monthly["net_merch_revenue_bdt"] / 1e6, color=bar_colors, edgecolor="#1E293B", lw=0.6)
    ax2_twin = ax2.twinx()
    ax2_twin.plot(monthly["year_month"], monthly["avg_daily_net_merch_bdt"] / 1e6, color=PALETTE["red"], marker="o", lw=2.0, label="Avg Daily Rev (BDT M)")
    ax2_twin.set_ylabel("Avg Daily Net Merch Rev (BDT M)", color=PALETTE["red"])
    ax2_twin.set_ylim(0, max(monthly["avg_daily_net_merch_bdt"] / 1e6) * 1.35)
    ax2_twin.grid(False)
    m_max = max(monthly["net_merch_revenue_bdt"] / 1e6) if len(monthly) else 1.0
    for bar, (_, r) in zip(bars, monthly.iterrows()):
        tag = f"{r['net_merch_revenue_bdt']/1e6:.1f}M\n({int(r['active_days'])}d)"
        ax2.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + m_max * 0.02, tag, ha="center", va="bottom", fontsize=7.8)
    ax2.set_title("Monthly Totals vs. Daily-Normalized Run Rate", fontsize=12, fontweight="bold")
    ax2.set_ylabel("Monthly Net Merch Revenue (BDT M)")
    ax2.set_ylim(0, m_max * 1.22)
    fig.suptitle("FoodPulse (Simulated) — Order & Net Merchandise Revenue Trends (Jan–Jun 2026)", fontsize=14, fontweight="bold", y=1.02)
    p1 = fig_dir / "01_daily_monthly_revenue_trend.png"
    fig.savefig(p1, bbox_inches="tight")
    plt.close(fig)
    created.append(p1)

    # ------------------------------------------------------------------
    # Chart 2: Day-of-Week × Hour-of-Day Demand Heatmap
    # ------------------------------------------------------------------
    hd = pd.read_csv(ext / "hourly_dayofweek_summary.csv")
    dow_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    piv = hd.pivot(index="day_of_week", columns="hour", values="completed_orders").reindex(dow_order)
    fig, ax = plt.subplots(figsize=(15, 5.2), dpi=150)
    sns.heatmap(piv / 1000.0, annot=True, fmt=".1f", cmap="YlGnBu", cbar_kws={"label": "Completed Orders (Thousands)"}, ax=ax, annot_kws={"size": 7.5})
    ax.set_title("Completed Order Volume by Day of Week & Hour of Day (Thousands | Timestamps Timezone-Naive)", fontsize=12.5, fontweight="bold")
    ax.set_xlabel("Hour of Day (0–23, Presumed Local Time)")
    ax.set_ylabel("")
    p2 = fig_dir / "02_hourly_dow_demand_heatmap.png"
    fig.savefig(p2, bbox_inches="tight")
    plt.close(fig)
    created.append(p2)

    # ------------------------------------------------------------------
    # Chart 3: Canonical Financial Waterfall (Gross Item Value -> Gross Billed)
    # ------------------------------------------------------------------
    steps_lbl = [
        "Gross Item\nValue",
        "Item\nDiscounts",
        "Order\nSubtotal",
        "Coupon\nDiscounts",
        "Net Merch\nRevenue",
        "Delivery\nFees",
        "VAT Tax\n(5.0%)",
        "Gross Customer\nBilled",
    ]
    vals = [
        metrics["completed_gross_item_value_bdt"] / 1e6,
        -metrics["completed_item_discounts_bdt"] / 1e6,
        metrics["completed_order_subtotal_bdt"] / 1e6,
        -metrics["completed_coupon_discounts_bdt"] / 1e6,
        metrics["completed_net_merchandise_revenue_bdt"] / 1e6,
        metrics["completed_delivery_fees_bdt"] / 1e6,
        metrics["completed_vat_tax_bdt"] / 1e6,
        metrics["completed_gross_billed_bdt"] / 1e6,
    ]
    is_total = [True, False, True, False, True, False, False, True]
    bottoms = []
    running = 0.0
    colors = []
    for v, tot in zip(vals, is_total):
        if tot:
            bottoms.append(0.0)
            running = v
            colors.append(PALETTE["blue"])
        else:
            if v >= 0:
                bottoms.append(running)
                running += v
                colors.append(PALETTE["teal"])
            else:
                running += v
                bottoms.append(running)
                colors.append(PALETTE["red"])

    fig, ax = plt.subplots(figsize=(13.5, 5.8), dpi=150)
    heights = [abs(v) for v in vals]
    bars = ax.bar(steps_lbl, heights, bottom=bottoms, color=colors, edgecolor="#0F172A", lw=0.7, width=0.58)
    max_v = max(abs(v) for v in vals) if vals else 1.0
    for bar, v, b, tot in zip(bars, vals, bottoms, is_total):
        y_txt = (b + abs(v)) + max_v * 0.015
        txt = f"{v:,.1f}M" if tot else (f"+{v:,.1f}M" if v > 0 else f"{v:,.1f}M")
        ax.text(bar.get_x() + bar.get_width() / 2, y_txt, txt, ha="center", va="bottom", fontsize=8.8, fontweight="bold" if tot else "normal")
    ax.set_ylim(0, max_v * 1.15)
    ax.set_ylabel("BDT (Millions)")
    ax.set_title("Completed Orders Financial Reconciliation Waterfall (N = 999,950 | 0.00 BDT Unexplained Variance)", fontsize=12.5, fontweight="bold")
    p3 = fig_dir / "03_revenue_waterfall_discounts.png"
    fig.savefig(p3, bbox_inches="tight")
    plt.close(fig)
    created.append(p3)

    # ------------------------------------------------------------------
    # Chart 4: Branch × Channel Performance (Revenue & AOV)
    # ------------------------------------------------------------------
    bc = pd.read_csv(ext / "branch_channel_summary.csv")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.5, 5.2), dpi=150)
    sns.barplot(data=bc, x="branch_name", y=bc["net_merch_revenue_bdt"] / 1e6, hue="order_type", palette=[PALETTE["blue"], PALETTE["teal"]], ax=ax1)
    ax1.set_title("Net Merchandise Revenue by Branch & Channel (BDT M)", fontsize=11.5, fontweight="bold")
    ax1.set_ylabel("Net Merchandise Revenue (BDT M)")
    ax1.set_xlabel("")
    for container in ax1.containers:
        ax1.bar_label(container, fmt="%.1fM", fontsize=8.5, padding=2)

    sns.barplot(data=bc, x="branch_name", y="aov_gross_billed_bdt", hue="order_type", palette=[PALETTE["amber"], PALETTE["purple"]], ax=ax2)
    ax2.set_title("Gross Billed AOV by Branch & Channel (BDT)", fontsize=11.5, fontweight="bold")
    ax2.set_ylabel("AOV (BDT)")
    ax2.set_xlabel("")
    ax2.set_ylim(0, bc["aov_gross_billed_bdt"].max() * 1.2)
    for container in ax2.containers:
        ax2.bar_label(container, fmt="%.1f", fontsize=8.5, padding=2)

    st = metrics["statistical_tests"]
    fig.suptitle(
        f"Branch & Channel Performance (Simulated Parity: Branch Volume Chi2 p={st['branch_order_uniformity_p']:.3f}, AOV ANOVA p={st['branch_net_merch_aov_anova_p']:.3f})",
        fontsize=12.5, fontweight="bold", y=1.02,
    )
    p4 = fig_dir / "04_branch_channel_performance.png"
    fig.savefig(p4, bbox_inches="tight")
    plt.close(fig)
    created.append(p4)

    # ------------------------------------------------------------------
    # Chart 5: Category Share & All 20 Products Ranking (Item Grain)
    # ------------------------------------------------------------------
    cat = pd.read_csv(ext / "category_summary.csv").sort_values("net_item_subtotal_bdt", ascending=True)
    prod = pd.read_csv(ext / "product_summary.csv").sort_values("net_item_subtotal_bdt", ascending=True)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 7.2), dpi=150, gridspec_kw={"width_ratios": [1, 1.55]})
    cat_max = max(cat["net_item_subtotal_bdt"].max() / 1e6, 1e-6)
    bars1 = ax1.barh(cat["category_name"], cat["net_item_subtotal_bdt"] / 1e6, color=PALETTE["teal"], edgecolor="#0F172A", lw=0.6)
    for bar, (_, r) in zip(bars1, cat.iterrows()):
        ax1.text(bar.get_width() + cat_max * 0.015, bar.get_y() + bar.get_height() / 2, f"{r['net_item_subtotal_bdt']/1e6:.1f}M ({r['revenue_share_pct']:.1f}%)", va="center", fontsize=8.5)
    ax1.set_xlim(0, cat_max * 1.35)
    ax1.set_title("Net Item Sales by Category (BDT M)", fontsize=11.5, fontweight="bold")
    ax1.set_xlabel("Net Item Subtotal (BDT M)")

    prod_max = max(prod["net_item_subtotal_bdt"].max() / 1e6, 1e-6)
    prod_colors = [PALETTE["amber"] if r["item_discount_rate_pct"] > 0 else PALETTE["blue"] for _, r in prod.iterrows()]
    bars2 = ax2.barh(prod["product_name"], prod["net_item_subtotal_bdt"] / 1e6, color=prod_colors, edgecolor="#0F172A", lw=0.5)
    for bar, (_, r) in zip(bars2, prod.iterrows()):
        disc_tag = f" | disc {r['item_discount_rate_pct']:.1f}%" if r["item_discount_rate_pct"] > 0 else ""
        ax2.text(bar.get_width() + prod_max * 0.015, bar.get_y() + bar.get_height() / 2, f"{r['net_item_subtotal_bdt']/1e6:.1f}M ({int(r['units_sold']/1000)}k u{disc_tag})", va="center", fontsize=7.6)
    ax2.set_xlim(0, prod_max * 1.40)
    ax2.set_title("All 20 Products by Net Item Subtotal (Amber = Item-Discounted)", fontsize=11.5, fontweight="bold")
    ax2.set_xlabel("Net Item Subtotal (BDT M)")
    fig.suptitle("Menu & Product Performance (Completed Orders, Strict Item Grain — 2.50M Order Lines)", fontsize=13.5, fontweight="bold", y=1.01)
    p5 = fig_dir / "05_category_product_pareto.png"
    fig.savefig(p5, bbox_inches="tight")
    plt.close(fig)
    created.append(p5)

    # ------------------------------------------------------------------
    # Chart 6: Coupon & Discount Stacking Analysis (Observational Only)
    # ------------------------------------------------------------------
    ds_df = pd.read_csv(ext / "discount_stacking_summary.csv").sort_values("completed_orders", ascending=False)
    cp_df = pd.read_csv(ext / "coupon_discount_summary.csv").sort_values("total_coupon_discount_bdt", ascending=True)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15.5, 5.4), dpi=150)
    ds_max = max(ds_df["completed_orders"].max() / 1000.0, 1e-6)
    bars1 = ax1.bar(ds_df["discount_tier"], ds_df["completed_orders"] / 1000.0, color=[PALETTE["blue"], PALETTE["purple"], PALETTE["slate"], PALETTE["teal"]], edgecolor="#0F172A", lw=0.6)
    for bar, (_, r) in zip(bars1, ds_df.iterrows()):
        ax1.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + ds_max * 0.02, f"{r['order_share_pct']:.1f}%\nAvg Gross: {r['avg_gross_item_bdt']:.0f}", ha="center", va="bottom", fontsize=8.0)
    ax1.set_ylim(0, ds_max * 1.26)
    ax1.set_ylabel("Completed Orders (Thousands)")
    ax1.set_title("Non-Overlapping Discount Stacking Tiers (Observational Only)", fontsize=11.2, fontweight="bold")
    ax1.tick_params(axis="x", rotation=15)

    cp_max = max(cp_df["total_coupon_discount_bdt"].max() / 1e6, 1e-6) if len(cp_df) else 1.0
    bars2 = ax2.barh(cp_df["coupon_code"], cp_df["total_coupon_discount_bdt"] / 1e6, color=PALETTE["amber"], edgecolor="#0F172A", lw=0.6)
    for bar, (_, r) in zip(bars2, cp_df.iterrows()):
        ax2.text(bar.get_width() + cp_max * 0.02, bar.get_y() + bar.get_height() / 2, f"{r['total_coupon_discount_bdt']/1e6:.2f}M BDT ({int(r['completed_redemptions']/1000)}k uses, avg {r['avg_coupon_discount_bdt']:.1f})", va="center", fontsize=8.0)
    ax2.set_xlim(0, cp_max * 1.50)
    ax2.set_xlabel("Total Coupon Discount Distributed (BDT M)")
    ax2.set_title("Coupon Discount Cost by Code (Source: orders / redemptions, NOT stale used_count)", fontsize=10.8, fontweight="bold")
    p6 = fig_dir / "06_coupon_discount_analysis.png"
    fig.savefig(p6, bbox_inches="tight")
    plt.close(fig)
    created.append(p6)

    # ------------------------------------------------------------------
    # Chart 7: Payment Method Mix & Delivery Fee vs Zone Fee Mismatch
    # ------------------------------------------------------------------
    pay = pd.read_csv(ext / "payment_summary.csv")
    pay_paid = pay[pay["status"] == "paid"].sort_values("payment_count", ascending=True)
    dz = pd.read_csv(ext / "delivery_zone_summary.csv").sort_values("zone_id")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 5.4), dpi=150)
    pay_max = max(pay_paid["payment_count"].max() / 1000.0, 1e-6) if len(pay_paid) else 1.0
    bars1 = ax1.barh(pay_paid["method"], pay_paid["payment_count"] / 1000.0, color=PALETTE["blue"], edgecolor="#0F172A", lw=0.6)
    for bar, (_, r) in zip(bars1, pay_paid.iterrows()):
        ax1.text(bar.get_width() + pay_max * 0.015, bar.get_y() + bar.get_height() / 2, f"{r['payment_count']/1000:.1f}k ({r['share_of_payments_pct']:.2f}%)", va="center", fontsize=8.5)
    ax1.set_xlim(0, pay_max * 1.30)
    ax1.set_xlabel("Paid Transactions (Thousands)")
    ax1.set_title(f"Paid Payment Method Mix (Uniform Chi2 p={st['payment_method_uniformity_p']:.3f}; 0 Failed)", fontsize=11.0, fontweight="bold")

    x = np.arange(len(dz))
    w = 0.36
    b_bill = ax2.bar(x - w / 2, dz["avg_billed_delivery_fee_bdt"], w, label="Avg Billed orders.delivery_fee (50–60 BDT)", color=PALETTE["teal"])
    b_zone = ax2.bar(x + w / 2, dz["zone_delivery_fee"], w, label="delivery_zones.delivery_fee (50–100 BDT)", color=PALETTE["red"])
    ax2.bar_label(b_bill, fmt="%.1f", fontsize=8.2, padding=2)
    ax2.bar_label(b_zone, fmt="%.0f", fontsize=8.2, padding=2)
    ax2.set_xticks(x)
    ax2.set_xticklabels([n.replace(" / ", "\n") for n in dz["zone_name"]], fontsize=8.2)
    ax2.set_ylabel("Delivery Fee (BDT)")
    ax2.set_ylim(0, 118)
    ax2.set_title("Delivery Fee Mismatch: Billed Fee vs. Zone Table Reference (38.5% Match)", fontsize=11.0, fontweight="bold")
    ax2.legend(loc="upper left", fontsize=8.2)
    p7 = fig_dir / "07_payment_method_and_delivery_fee.png"
    fig.savefig(p7, bbox_inches="tight")
    plt.close(fig)
    created.append(p7)

    # ------------------------------------------------------------------
    # Chart 8: Reviews Rating Truncation (3-5★ Only) & Customer Uniformity Proof
    # ------------------------------------------------------------------
    cust = pd.read_csv(ext / "customer_distribution_summary.csv")
    rdist = metrics["rating_distribution"]
    stars = ["1 Star", "2 Stars", "3 Stars", "4 Stars", "5 Stars"]
    rcounts = [rdist.get("1", 0), rdist.get("2", 0), rdist.get("3", 0), rdist.get("4", 0), rdist.get("5", 0)]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15.5, 5.4), dpi=150)
    r_colors = ["#CBD5E1", "#CBD5E1", PALETTE["amber"], PALETTE["teal"], PALETTE["green"]]
    rc_max = max(max(rcounts) / 1000.0, 1e-6)
    bars = ax1.bar(stars, [c / 1000.0 for c in rcounts], color=r_colors, edgecolor="#0F172A", lw=0.7)
    for bar, c in zip(bars, rcounts):
        pct = c / sum(rcounts) * 100.0 if sum(rcounts) else 0
        ax1.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + rc_max * 0.02, f"{c/1000:.1f}k\n({pct:.1f}%)", ha="center", va="bottom", fontsize=8.5)
    ax1.set_ylim(0, rc_max * 1.24)
    ax1.set_ylabel("Reviews (Thousands)")
    ax1.set_title(f"Product Review Distribution (N={sum(rcounts):,} | Mean={metrics['overall_avg_rating']:.3f} | Zero 1-2 Star)", fontsize=10.8, fontweight="bold")

    vals_c = cust["completed_orders"].to_numpy()
    ax2.hist(vals_c, bins=min(30, max(5, len(np.unique(vals_c)))), density=True, color="#93C5FD", edgecolor="#1E3A8A", alpha=0.75, label=f"Observed (N={len(cust):,} customers)")
    if len(cust) > 1 and vals_c.max() > vals_c.min():
        xs = np.linspace(vals_c.min(), vals_c.max(), 200)
        n_c = len(cust)
        theo_std = max(np.sqrt(metrics["completed_orders"] * (1 / n_c) * ((n_c - 1) / n_c)), 1e-6)
        ax2.plot(xs, stats.norm.pdf(xs, loc=metrics["completed_orders"] / n_c, scale=theo_std), color=PALETTE["red"], lw=2.3, label=f"Theoretical i.i.d. Uniform (μ={metrics['completed_orders']/n_c:.1f}, σ={theo_std:.2f})")
    ax2.set_xlabel("Completed Orders per Customer")
    ax2.set_ylabel("Density")
    ax2.set_title(f"Customer Order Uniformity Proof (Chi2 p={st['customer_completed_orders_uniformity_p']:.4f}, CV={st['customer_orders_cv']*100:.1f}%)", fontsize=10.8, fontweight="bold")
    ax2.legend(fontsize=8.2)
    p8 = fig_dir / "08_reviews_and_customer_uniformity.png"
    fig.savefig(p8, bbox_inches="tight")
    plt.close(fig)
    created.append(p8)

    logger.info("Generated %d Phase 1 charts in %s", len(created), fig_dir)
    return created
