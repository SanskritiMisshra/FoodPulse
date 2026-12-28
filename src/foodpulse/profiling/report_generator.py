"""Phase 0.3, 0.10, 0.11 — Visual ERD, proposed warehouse model, temporal charts, and mappings."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .config import AuditConfig

logger = logging.getLogger("foodpulse.profiling.report_generator")


TABLE_DOMAINS: dict[str, tuple[str, str]] = {
    # table -> (domain_group, color_hex)
    "branches": ("Branches & Operations", "#2563EB"),
    "operating_hours": ("Branches & Operations", "#2563EB"),
    "holidays": ("Branches & Operations", "#2563EB"),
    "dining_tables": ("Branches & Operations", "#2563EB"),
    "categories": ("Catalog & Menu", "#0D9488"),
    "products": ("Catalog & Menu", "#0D9488"),
    "product_images": ("Catalog & Menu", "#0D9488"),
    "orders": ("Orders & Fulfillment", "#DC2626"),
    "order_items": ("Orders & Fulfillment", "#DC2626"),
    "order_status_history": ("Orders & Fulfillment", "#DC2626"),
    "carts": ("Orders & Fulfillment", "#DC2626"),
    "cart_items": ("Orders & Fulfillment", "#DC2626"),
    "payments": ("Payments & Refunds", "#D97706"),
    "refunds": ("Payments & Refunds", "#D97706"),
    "deliveries": ("Delivery Operations", "#7C3AED"),
    "delivery_tracking": ("Delivery Operations", "#7C3AED"),
    "delivery_personnel": ("Delivery Operations", "#7C3AED"),
    "delivery_zones": ("Delivery Operations", "#7C3AED"),
    "customers": ("Customers & Engagement", "#16A34A"),
    "customer_addresses": ("Customers & Engagement", "#16A34A"),
    "favorites": ("Customers & Engagement", "#16A34A"),
    "reviews": ("Customers & Engagement", "#16A34A"),
    "loyalty_transactions": ("Customers & Engagement", "#16A34A"),
    "referrals": ("Customers & Engagement", "#16A34A"),
    "support_tickets": ("Customers & Engagement", "#16A34A"),
    "ticket_messages": ("Customers & Engagement", "#16A34A"),
    "promotions": ("Promotions & Coupons", "#DB2777"),
    "product_promotions": ("Promotions & Coupons", "#DB2777"),
    "coupons": ("Promotions & Coupons", "#DB2777"),
    "coupon_redemptions": ("Promotions & Coupons", "#DB2777"),
    "ingredients": ("Inventory & Procurement", "#92400E"),
    "product_ingredients": ("Inventory & Procurement", "#92400E"),
    "suppliers": ("Inventory & Procurement", "#92400E"),
    "purchase_orders": ("Inventory & Procurement", "#92400E"),
    "purchase_order_items": ("Inventory & Procurement", "#92400E"),
    "stock_movements": ("Inventory & Procurement", "#92400E"),
    "users": ("Admin, Auth & System", "#475569"),
    "otp_verifications": ("Admin, Auth & System", "#475569"),
    "password_resets": ("Admin, Auth & System", "#475569"),
    "auth_tokens": ("Admin, Auth & System", "#475569"),
    "notifications": ("Admin, Auth & System", "#475569"),
    "banners": ("Admin, Auth & System", "#475569"),
    "activity_logs": ("Admin, Auth & System", "#475569"),
    "settings": ("Admin, Auth & System", "#475569"),
}


def generate_source_erd(
    config: AuditConfig,
    schema_payload: dict[str, Any],
    row_counts: dict[str, int] | None = None,
) -> Path:
    """Render an actual-schema multi-domain ER diagram (44 tables + declared FKs)."""
    sql_tables = schema_payload["sql_schema"]["tables"]
    row_counts = row_counts or {}

    # Organize tables cleanly into domain columns on a large high-DPI canvas
    domain_order = [
        "Branches & Operations",
        "Catalog & Menu",
        "Orders & Fulfillment",
        "Payments & Refunds",
        "Delivery Operations",
        "Customers & Engagement",
        "Promotions & Coupons",
        "Inventory & Procurement",
        "Admin, Auth & System",
    ]
    domain_tables: dict[str, list[str]] = {d: [] for d in domain_order}
    for tname in sorted(sql_tables.keys()):
        dom = TABLE_DOMAINS.get(tname, ("Admin, Auth & System", "#475569"))[0]
        domain_tables[dom].append(tname)

    # 3x3 grid of domain clusters
    fig, ax = plt.subplots(figsize=(26, 20), dpi=160)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")
    fig.patch.set_facecolor("#F8FAFC")

    ax.text(
        50, 98.2,
        "FoodPulse (Juice Corner) — Observed Source Database ER Diagram (44 Tables, Declared PostgreSQL FKs)",
        ha="center", va="top", fontsize=18, fontweight="bold", color="#0F172A",
    )
    ax.text(
        50, 96.3,
        "Generated directly from create_juice_corner_schema_postgreSQL.sql | Arrows point Child (FK) -> Parent (PK)",
        ha="center", va="top", fontsize=11, color="#475569",
    )

    # Position 9 domain panels in 3 columns x 3 rows
    col_x = [2.0, 35.0, 68.0]
    row_y = [64.5, 33.0, 1.5]
    panel_w = 30.0
    panel_h = 29.5

    node_centers: dict[str, tuple[float, float]] = {}
    node_boxes: dict[str, tuple[float, float, float, float]] = {}

    for idx, dom in enumerate(domain_order):
        c_idx = idx % 3
        r_idx = idx // 3
        px, py = col_x[c_idx], row_y[r_idx]
        tables = domain_tables[dom]
        color = TABLE_DOMAINS[tables[0]][1] if tables else "#475569"

        panel = mpatches.FancyBboxPatch(
            (px, py), panel_w, panel_h,
            boxstyle="round,pad=0.4,rounding_size=0.8",
            facecolor="#FFFFFF", edgecolor=color, linewidth=1.8, alpha=0.96, zorder=1,
        )
        ax.add_patch(panel)
        ax.text(
            px + 1.0, py + panel_h - 1.3,
            f"{dom} ({len(tables)})",
            ha="left", va="top", fontsize=11, fontweight="bold", color=color, zorder=3,
        )

        # Lay out table boxes in 2 sub-columns inside each panel
        n = len(tables)
        sub_cols = 2 if n > 4 else 1
        sub_rows = int(np.ceil(n / sub_cols))
        bw = (panel_w - 2.6) / sub_cols - 0.6
        bh = min(4.2, (panel_h - 4.5) / max(sub_rows, 1) - 0.8)

        for ti, tname in enumerate(tables):
            sc = ti % sub_cols
            sr = ti // sub_cols
            bx = px + 1.3 + sc * (bw + 1.0)
            by = py + panel_h - 4.0 - (sr + 1) * bh - sr * 0.85

            tdef = sql_tables[tname]
            ncols = len(tdef["columns"])
            nfks = len(tdef["foreign_keys"])
            rc = row_counts.get(tname)
            rc_str = f"{rc:,} rows" if rc is not None else ""

            box = mpatches.FancyBboxPatch(
                (bx, by), bw, bh,
                boxstyle="round,pad=0.15,rounding_size=0.35",
                facecolor="#F8FAFC", edgecolor=color, linewidth=1.1, zorder=4,
            )
            ax.add_patch(box)
            ax.text(
                bx + bw / 2, by + bh * 0.64,
                tname,
                ha="center", va="center", fontsize=8.3, fontweight="bold", color="#0F172A", zorder=5,
            )
            subtitle = f"cols={ncols} | FKs={nfks}" + (f" | {rc_str}" if rc_str else "")
            ax.text(
                bx + bw / 2, by + bh * 0.25,
                subtitle,
                ha="center", va="center", fontsize=6.7, color="#475569", zorder=5,
            )
            node_centers[tname] = (bx + bw / 2, by + bh / 2)
            node_boxes[tname] = (bx, by, bw, bh)

    # Draw FK edges (subtle curved arrows so dense cross-domain links remain legible)
    edge_count = 0
    for tname, tdef in sql_tables.items():
        if tname not in node_centers:
            continue
        x1, y1 = node_centers[tname]
        color = TABLE_DOMAINS.get(tname, ("", "#64748B"))[1]
        for fk in tdef["foreign_keys"]:
            parent = fk["ref_table"]
            if parent not in node_centers or parent == tname:
                continue
            x2, y2 = node_centers[parent]
            ax.annotate(
                "",
                xy=(x2, y2),
                xytext=(x1, y1),
                arrowprops=dict(
                    arrowstyle="-|>,head_length=0.35,head_width=0.2",
                    color=color,
                    alpha=0.28,
                    lw=0.85,
                    connectionstyle="arc3,rad=0.12",
                    shrinkA=14,
                    shrinkB=14,
                ),
                zorder=2,
            )
            edge_count += 1

    ax.text(
        50, 0.4,
        f"Total Tables: {len(sql_tables)} | Total Declared FK Edges Drawn (excl. self-ref customers.referred_by): {edge_count}",
        ha="center", va="bottom", fontsize=9.5, color="#334155",
    )

    out_path = config.reports_dir / "source_erd.png"
    fig.savefig(out_path, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    logger.info("Saved source ERD to %s", out_path)

    # Also generate focused Core Commerce Domain ERD for high readability
    _generate_core_domain_erd(config, sql_tables, row_counts)
    return out_path


def _generate_core_domain_erd(
    config: AuditConfig,
    sql_tables: dict[str, Any],
    row_counts: dict[str, int],
) -> Path:
    """Render a clean high-readability ERD for the core transactional commerce & delivery tables."""
    core_pos = {
        "branches": (8, 76),
        "dining_tables": (8, 52),
        "categories": (8, 28),
        "products": (26, 28),
        "customers": (26, 76),
        "customer_addresses": (44, 84),
        "delivery_zones": (64, 84),
        "coupons": (44, 64),
        "orders": (48, 44),
        "order_items": (26, 48),
        "order_status_history": (48, 16),
        "coupon_redemptions": (66, 64),
        "payments": (72, 46),
        "refunds": (90, 46),
        "deliveries": (72, 26),
        "delivery_personnel": (90, 26),
        "delivery_tracking": (72, 8),
        "reviews": (26, 10),
    }

    fig, ax = plt.subplots(figsize=(20, 13), dpi=160)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 96)
    ax.axis("off")
    fig.patch.set_facecolor("#FFFFFF")

    ax.text(
        50, 93.5,
        "FoodPulse — Core Transactional & Analytical Source ERD (18 Priority Tables)",
        ha="center", va="top", fontsize=16, fontweight="bold", color="#0F172A",
    )

    bw, bh = 14.5, 8.5
    for tname, (cx, cy) in core_pos.items():
        if tname not in sql_tables:
            continue
        tdef = sql_tables[tname]
        color = TABLE_DOMAINS.get(tname, ("", "#334155"))[1]
        box = mpatches.FancyBboxPatch(
            (cx - bw / 2, cy - bh / 2), bw, bh,
            boxstyle="round,pad=0.2,rounding_size=0.5",
            facecolor="#F8FAFC", edgecolor=color, linewidth=1.8, zorder=4,
        )
        ax.add_patch(box)
        ax.text(cx, cy + 1.8, tname, ha="center", va="center", fontsize=9.5, fontweight="bold", color=color, zorder=5)
        rc = row_counts.get(tname, 0)
        pk = ",".join(tdef["primary_key"])
        ax.text(cx, cy - 0.5, f"PK: {pk} | {len(tdef['columns'])} cols", ha="center", va="center", fontsize=7.5, color="#334155", zorder=5)
        ax.text(cx, cy - 2.6, f"{rc:,} rows", ha="center", va="center", fontsize=7.5, color="#64748B", zorder=5)

    for tname, (x1, y1) in core_pos.items():
        if tname not in sql_tables:
            continue
        color = TABLE_DOMAINS.get(tname, ("", "#475569"))[1]
        for fk in sql_tables[tname]["foreign_keys"]:
            parent = fk["ref_table"]
            if parent in core_pos and parent != tname:
                x2, y2 = core_pos[parent]
                ax.annotate(
                    "",
                    xy=(x2, y2),
                    xytext=(x1, y1),
                    arrowprops=dict(
                        arrowstyle="-|>,head_length=0.5,head_width=0.3",
                        color=color,
                        alpha=0.55,
                        lw=1.3,
                        connectionstyle="arc3,rad=0.08",
                        shrinkA=32,
                        shrinkB=32,
                    ),
                    zorder=2,
                )

    out_path = config.figures_dir / "core_commerce_erd.png"
    fig.savefig(out_path, bbox_inches="tight", facecolor="#FFFFFF")
    plt.close(fig)
    return out_path


def generate_proposed_warehouse_diagram(config: AuditConfig) -> Path:
    """Render the validated star-schema dimensional model proposal."""
    fig, ax = plt.subplots(figsize=(20, 13), dpi=160)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 96)
    ax.axis("off")
    fig.patch.set_facecolor("#F8FAFC")

    ax.text(
        50, 93.8,
        "FoodPulse — Proposed Analytics Warehouse Star Schema (Validated Against Source Schema)",
        ha="center", va="top", fontsize=16, fontweight="bold", color="#0F172A",
    )
    ax.text(
        50, 90.6,
        "Conformed Dimensions (Blue/Teal) | Separate-Grain Fact Tables (Red/Amber) | Prevents Order/Item/Payment/Status Double Counting",
        ha="center", va="top", fontsize=10.5, color="#475569",
    )

    dims = {
        "dim_date": (13, 76, "Role-playing date\n(placed, completed,\npaid, delivered, review)"),
        "dim_branch": (13, 56, "PK: branch_sk\nBK: branches.id\nname, coords, active"),
        "dim_customer": (13, 36, "PK: customer_sk\nBK: customers.id\nPII EXCLUDED/MASKED"),
        "dim_product": (13, 16, "PK: product_sk\nBK: products.id\ncategory, current price"),
        "dim_delivery_agent": (87, 72, "PK: agent_sk\nBK: delivery_personnel.id\nuser_id, vehicle_type"),
        "dim_delivery_zone": (87, 52, "PK: zone_sk\nBK: delivery_zones.id\nfee, min_order, est_min"),
        "dim_payment_method": (87, 32, "PK: method_sk\nBK: payment_method\ncash/card/bkash/nagad..."),
        "dim_coupon": (87, 12, "PK: coupon_sk\nBK: coupons.id\ncode, type, value, limits"),
    }

    facts = {
        "fact_order": (50, 74, "Grain: 1 row / order\nMeasures: subtotal, discount,\ncoupon_disc, fee, tax, total"),
        "fact_order_item": (38, 48, "Grain: 1 row / order line\nMeasures: quantity, unit_price,\nline_discount, line_subtotal"),
        "fact_payment": (62, 48, "Grain: 1 row / payment txn\nMeasures: payment_amount,\nrefunded_amount, is_paid"),
        "fact_delivery": (62, 24, "Grain: 1 row / delivery\nMeasures: total_min, pickup_min,\ntransit_min, status"),
        "fact_order_status_history": (38, 24, "Grain: 1 row / status event\nMeasures: stage_duration_min,\nstatus_seq_num"),
        "fact_review": (50, 7, "Grain: 1 row / product review\nMeasures: rating (1-5),\nis_approved"),
    }

    # Draw Dimensions
    for name, (cx, cy, desc) in dims.items():
        box = mpatches.FancyBboxPatch(
            (cx - 10.5, cy - 6.0), 21.0, 12.0,
            boxstyle="round,pad=0.2,rounding_size=0.6",
            facecolor="#EFF6FF", edgecolor="#2563EB", linewidth=1.8, zorder=4,
        )
        ax.add_patch(box)
        ax.text(cx, cy + 3.4, name, ha="center", va="center", fontsize=10, fontweight="bold", color="#1D4ED8", zorder=5)
        ax.text(cx, cy - 1.5, desc, ha="center", va="center", fontsize=7.6, color="#334155", zorder=5)

    # Draw Facts
    for name, (cx, cy, desc) in facts.items():
        box = mpatches.FancyBboxPatch(
            (cx - 10.8, cy - 6.2), 21.6, 12.4,
            boxstyle="round,pad=0.2,rounding_size=0.6",
            facecolor="#FEF2F2", edgecolor="#DC2626", linewidth=2.0, zorder=4,
        )
        ax.add_patch(box)
        ax.text(cx, cy + 3.6, name, ha="center", va="center", fontsize=9.8, fontweight="bold", color="#B91C1C", zorder=5)
        ax.text(cx, cy - 1.4, desc, ha="center", va="center", fontsize=7.5, color="#334155", zorder=5)

    # Fact -> Dim links
    links = [
        ("fact_order", "dim_date"), ("fact_order", "dim_branch"), ("fact_order", "dim_customer"),
        ("fact_order", "dim_delivery_zone"), ("fact_order", "dim_coupon"),
        ("fact_order_item", "dim_date"), ("fact_order_item", "dim_branch"), ("fact_order_item", "dim_product"), ("fact_order_item", "dim_customer"),
        ("fact_payment", "dim_date"), ("fact_payment", "dim_branch"), ("fact_payment", "dim_payment_method"),
        ("fact_delivery", "dim_date"), ("fact_delivery", "dim_branch"), ("fact_delivery", "dim_delivery_agent"), ("fact_delivery", "dim_delivery_zone"),
        ("fact_order_status_history", "dim_date"), ("fact_order_status_history", "dim_branch"),
        ("fact_review", "dim_date"), ("fact_review", "dim_customer"), ("fact_review", "dim_product"),
    ]
    for f, d in links:
        fx, fy, _ = facts[f]
        dx, dy, _ = dims[d]
        ax.annotate(
            "",
            xy=(dx, dy),
            xytext=(fx, fy),
            arrowprops=dict(arrowstyle="-|>,head_length=0.4,head_width=0.25", color="#64748B", alpha=0.45, lw=1.1, shrinkA=38, shrinkB=38),
            zorder=2,
        )

    out_path = config.reports_dir / "proposed_warehouse_model.png"
    fig.savefig(out_path, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    logger.info("Saved proposed warehouse diagram to %s", out_path)
    return out_path


def generate_temporal_visualizations(
    config: AuditConfig,
    monthly_df: pd.DataFrame,
    daily_orders: dict[str, int],
    column_profiles: list[dict[str, Any]],
) -> list[Path]:
    """Generate required temporal coverage charts in reports/phase_0/figures/."""
    created: list[Path] = []
    config.ensure_output_dirs()

    # 1. Records by month for major transactional tables
    focus_pairs = [
        ("orders", "placed_at", "Orders (placed_at)"),
        ("order_status_history", "created_at", "Order Status History (created_at)"),
        ("payments", "created_at", "Payments (created_at)"),
        ("deliveries", "assigned_at", "Deliveries (assigned_at)"),
        ("reviews", "created_at", "Reviews (created_at)"),
        ("coupon_redemptions", "redeemed_at", "Coupon Redemptions (redeemed_at)"),
    ]
    fig, ax = plt.subplots(figsize=(14, 6), dpi=140)
    for tname, cname, label in focus_pairs:
        sub = monthly_df[(monthly_df["table_name"] == tname) & (monthly_df["column_name"] == cname)].sort_values("year_month")
        if len(sub) > 0:
            ax.plot(sub["year_month"], sub["record_count"], marker="o", linewidth=2, markersize=4, label=label)
    ax.set_title("Monthly Record Coverage Across Major Transactional Tables", fontsize=13, fontweight="bold")
    ax.set_xlabel("Year-Month")
    ax.set_ylabel("Record Count (log scale)")
    ax.set_yscale("log")
    ax.grid(True, alpha=0.3)
    plt.xticks(rotation=45, ha="right", fontsize=8)
    ax.legend(loc="best", fontsize=8.5)
    p1 = config.figures_dir / "monthly_records_by_table.png"
    fig.savefig(p1, bbox_inches="tight")
    plt.close(fig)
    created.append(p1)

    # 2. Daily orders trend & activity gaps
    if daily_orders:
        ds = pd.Series(daily_orders)
        ds.index = pd.to_datetime(ds.index)
        full_idx = pd.date_range(ds.index.min(), ds.index.max(), freq="D")
        ds_full = ds.reindex(full_idx, fill_value=0)
        rolling_7 = ds_full.rolling(7, min_periods=1).mean()

        fig, ax = plt.subplots(figsize=(14, 5.5), dpi=140)
        ax.plot(ds_full.index, ds_full.values, color="#93C5FD", linewidth=0.9, label="Daily orders")
        ax.plot(rolling_7.index, rolling_7.values, color="#1D4ED8", linewidth=2.0, label="7-day moving average")
        zero_days = ds_full[ds_full == 0]
        if len(zero_days) > 0:
            ax.scatter(zero_days.index, zero_days.values, color="#DC2626", s=25, zorder=5, label=f"Zero-order gap days ({len(zero_days)})")
        ax.set_title("Daily Order Volume Trend & Activity Continuity (orders.placed_at)", fontsize=13, fontweight="bold")
        ax.set_xlabel("Date")
        ax.set_ylabel("Orders per Day")
        ax.grid(True, alpha=0.3)
        ax.legend()
        p2 = config.figures_dir / "orders_by_date.png"
        fig.savefig(p2, bbox_inches="tight")
        plt.close(fig)
        created.append(p2)

    # 3. Missing timestamps by table/column
    ts_profs = [
        p for p in column_profiles
        if p["inferred_logical_type"] in ("timestamp", "date") and p["null_pct"] > 0
    ]
    ts_profs = sorted(ts_profs, key=lambda x: x["null_pct"], reverse=True)[:25]
    if ts_profs:
        labels = [f"{p['table_name']}.{p['column_name']}" for p in ts_profs][::-1]
        vals = [p["null_pct"] for p in ts_profs][::-1]
        fig, ax = plt.subplots(figsize=(12, max(5, len(labels) * 0.34)), dpi=140)
        bars = ax.barh(labels, vals, color="#F59E0B", edgecolor="#B45309")
        ax.set_xlim(0, 108)
        for bar, v in zip(bars, vals):
            ax.text(v + 1.0, bar.get_y() + bar.get_height() / 2, f"{v:.1f}%", va="center", fontsize=8)
        ax.set_title("Missing Timestamp / Date Percentage by Table & Column (Non-Zero Only)", fontsize=12, fontweight="bold")
        ax.set_xlabel("Null / Missing Percentage (%)")
        ax.grid(axis="x", alpha=0.3)
        p3 = config.figures_dir / "missing_timestamps_by_table.png"
        fig.savefig(p3, bbox_inches="tight")
        plt.close(fig)
        created.append(p3)

    # 4. Activity coverage span (Gantt-like earliest-to-latest date coverage across tables)
    primary_ts_rows = []
    for tname in sorted({p["table_name"] for p in column_profiles}):
        cands = [p for p in column_profiles if p["table_name"] == tname and p["ts_earliest_date"]]
        if not cands:
            continue
        # Prefer placed_at / created_at / assigned_at / redeemed_at / recorded_at / order_date
        pref = ("placed_at", "created_at", "assigned_at", "redeemed_at", "recorded_at", "order_date", "sent_at", "holiday_date")
        chosen = None
        for pname in pref:
            for c in cands:
                if c["column_name"] == pname:
                    chosen = c
                    break
            if chosen:
                break
        if chosen is None:
            chosen = cands[0]
        primary_ts_rows.append(chosen)

    if primary_ts_rows:
        primary_ts_rows = sorted(primary_ts_rows, key=lambda x: x["ts_earliest_date"])
        fig, ax = plt.subplots(figsize=(14, max(6, len(primary_ts_rows) * 0.32)), dpi=140)
        y_pos = np.arange(len(primary_ts_rows))
        for i, row in enumerate(primary_ts_rows):
            start = pd.Timestamp(row["ts_earliest_date"])
            end = pd.Timestamp(row["ts_latest_date"])
            ax.plot([start, end], [i, i], linewidth=5, solid_capstyle="round", color="#0EA5E9")
            ax.scatter([start, end], [i, i], color="#0369A1", s=18, zorder=5)
        ax.set_yticks(y_pos)
        ax.set_yticklabels([f"{r['table_name']}.{r['column_name']} (n={r['non_null_count']:,})" for r in primary_ts_rows], fontsize=8)
        ax.set_title("Observed Date Coverage Span Across Source Tables (Activity Gaps & Alignment)", fontsize=12, fontweight="bold")
        ax.set_xlabel("Date")
        ax.grid(axis="x", alpha=0.3)
        p4 = config.figures_dir / "activity_gaps_and_coverage.png"
        fig.savefig(p4, bbox_inches="tight")
        plt.close(fig)
        created.append(p4)

    return created


def generate_source_to_target_mapping(config: AuditConfig) -> list[dict[str, Any]]:
    """Generate validated source-to-target mapping CSV for the proposed analytics warehouse."""
    mappings = [
        # Dimensions
        ("dim_date", "Dimension", "Generated calendar spine", "Derived from min/max observed order & event dates", "date_key (YYYYMMDD)", "date, year, quarter, month, week, day_of_week, is_weekend, is_holiday (from holidays)", "Phase 1 (Core)"),
        ("dim_branch", "Dimension", "branches", "branches.id -> branch_bk", "branch_sk (surrogate)", "name, latitude, longitude, is_active (exclude/mask branch phone if needed)", "Phase 1 (Core)"),
        ("dim_customer", "Dimension", "customers", "customers.id -> customer_bk", "customer_sk (surrogate)", "phone_verified, email_verified, loyalty_balance, referred_by_customer_bk, created_at; EXCLUDE PII (name, phone, email, password_hash)", "Phase 1 (Core)"),
        ("dim_product", "Dimension", "products, categories", "products.id -> product_bk; JOIN categories ON category_id", "product_sk (surrogate)", "product_name, category_id, category_name, current_price, discounted_price, is_seasonal, is_available", "Phase 1 (Core)"),
        ("dim_delivery_agent", "Dimension", "delivery_personnel, users", "delivery_personnel.id -> agent_bk; JOIN users ON user_id", "agent_sk (surrogate)", "branch_id, vehicle_type, availability, is_active; EXCLUDE PII (name, phone, email, password_hash, license_number, vehicle_number)", "Phase 1 (Core)"),
        ("dim_delivery_zone", "Dimension", "delivery_zones", "delivery_zones.id -> zone_bk", "zone_sk (surrogate)", "zone_name, delivery_fee, min_order_amount, estimated_minutes, is_active", "Phase 1 (Core)"),
        ("dim_payment_method", "Dimension", "payments (enum payment_method)", "DISTINCT payments.method -> method_bk", "payment_method_sk (surrogate)", "method_code, method_group (cash vs digital/card)", "Phase 1 (Core)"),
        ("dim_coupon", "Dimension", "coupons", "coupons.id -> coupon_bk", "coupon_sk (surrogate)", "code, title, discount_type, discount_value, min_order_amount, max_discount, start_date, end_date, is_active", "Phase 1 (Core)"),
        # Facts
        ("fact_order", "Fact", "orders, customer_addresses (for zone_id)", "1 row per order (orders.id)", "order_sk / order_id (degenerate order_number)", "FKs: placed_date_key, completed_date_key, branch_sk, customer_sk (nullable walk-in), zone_sk, coupon_sk; Measures: subtotal, discount_amount, coupon_discount, delivery_fee, tax, total_amount, loyalty_earned, loyalty_used; Attrs: order_type, status, is_completed, is_cancelled, cancellation_reason", "Phase 1 (Core)"),
        ("fact_order_item", "Fact", "order_items, orders (for date/branch/customer/status)", "1 row per order line (order_items.id)", "order_item_id", "FKs: order_id, placed_date_key, branch_sk, customer_sk, product_sk; Measures: quantity, unit_price, item_discount, line_subtotal, gross_item_sales (=qty*unit_price); NEVER store order-level total_amount here", "Phase 1 (Core)"),
        ("fact_payment", "Fact", "payments, refunds (aggregated to payment_id), orders (for branch/date)", "1 row per payment attempt (payments.id)", "payment_id", "FKs: order_id, paid_date_key, created_date_key, branch_sk, payment_method_sk; Measures: payment_amount, refunded_amount, is_paid, is_failed; Degenerate: transaction_id, payment_status", "Phase 1 (Core)"),
        ("fact_delivery", "Fact", "deliveries, orders, customer_addresses", "1 row per delivery dispatch (deliveries.id; 1:1 with delivery order)", "delivery_id", "FKs: order_id, assigned_date_key, delivered_date_key, branch_sk, agent_sk, zone_sk; Measures: placed_to_delivered_min, assign_to_pickup_min, pickup_to_delivered_min, is_delivered, is_failed; Attrs: delivery_status, failure_reason", "Phase 1 (Core)"),
        ("fact_order_status_history", "Fact", "order_status_history, orders", "1 row per order status event (order_status_history.id)", "status_event_id", "FKs: order_id, event_date_key, branch_sk; Measures: stage_duration_min (derived via LEAD), status_sequence_num; Attrs: status", "Phase 2 (Optional/Operational)"),
        ("fact_review", "Fact", "reviews, orders (for branch_id & order_status)", "1 row per product review (reviews.id)", "review_id", "FKs: review_date_key, customer_sk, product_sk, order_id, branch_sk; Measures: rating (1-5), is_approved; Attrs: linked_order_status", "Phase 1 (Core)"),
        ("fact_coupon_redemption", "Fact", "coupon_redemptions, orders", "1 row per coupon redemption (coupon_redemptions.id)", "redemption_id", "FKs: redeemed_date_key, coupon_sk, customer_sk, order_id, branch_sk; Measures: discount_amount", "Phase 2 (Optional)"),
        # Excluded / Operational tables
        ("EXCLUDED_FROM_WAREHOUSE", "Excluded (Operational/Auth/Sparse)", "auth_tokens, otp_verifications, password_resets, banners, settings, activity_logs, product_images, carts, cart_items, notifications, delivery_tracking, favorites, dining_tables, operating_hours, promotions, product_promotions, referrals, loyalty_transactions, support_tickets, ticket_messages, ingredients, product_ingredients, suppliers, purchase_orders, purchase_order_items, stock_movements", "N/A", "N/A", "Security/auth tables (PII risk, zero BI value), GPS telemetry (delivery_tracking), sparse inventory/PO snapshots, or Phase 2+ optional domains (loyalty, support_tickets, promotions).", "Deferred / Excluded"),
    ]
    cols = [
        "target_table", "target_type", "source_tables", "grain_and_join_logic",
        "key_design", "mapped_attributes_and_transformations", "implementation_priority",
    ]
    rows = [dict(zip(cols, m)) for m in mappings]
    config.ensure_output_dirs()
    pd.DataFrame(rows).to_csv(config.reports_dir / "source_to_target_mapping.csv", index=False)
    return rows
