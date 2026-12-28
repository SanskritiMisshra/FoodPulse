"""Automated governance, semantic-model, PBIR v2.0, and reconciliation tests for FoodPulse Phase 5."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(r"D:\FoodPulse")
PBI_DIR = ROOT / "powerbi"
SM_DEF = PBI_DIR / "FoodPulse.SemanticModel" / "definition"
REP_DEF = PBI_DIR / "FoodPulse.Report" / "definition"
PHASE5_REPORTS = ROOT / "reports" / "phase_5"
SCREENSHOT_DIR = PHASE5_REPORTS / "screenshots"

EXPECTED_TABLES = {
    "dim_date",
    "dim_restaurant",
    "dim_branch",
    "dim_customer",
    "dim_category",
    "dim_product",
    "dim_payment_method",
    "dim_coupon",
    "dim_delivery_zone",
    "fact_order",
    "fact_order_item",
    "fact_payment",
    "fact_review",
    "_Measures",
    "_WaterfallStep",
}

MAIN_PAGES = [
    "ExecutiveOverview",
    "SalesRevenue",
    "ProductCategory",
    "BranchPerformance",
    "PaymentCoupon",
    "CustomerFeedback",
]

DRILLTHROUGH_PAGES = [
    "BranchDetailDrillthrough",
    "ProductDetailDrillthrough",
]

SCREENSHOTS = [
    "01_executive_overview.png",
    "02_sales_revenue_analytics.png",
    "03_product_category_analytics.png",
    "04_branch_performance.png",
    "05_payment_coupon_analytics.png",
    "06_customer_feedback.png",
]


def test_pbip_and_tmdl_semantic_model_structure() -> None:
    assert (PBI_DIR / "FoodPulse.pbip").exists()
    tables_dir = SM_DEF / "tables"
    found_tables = {p.stem for p in tables_dir.glob("*.tmdl")}
    assert EXPECTED_TABLES.issubset(found_tables), f"Missing TMDL tables: {EXPECTED_TABLES - found_tables}"

    # dim_date must be marked as Time and filter date_key > 0
    dim_date_txt = (tables_dir / "dim_date.tmdl").read_text(encoding="utf-8")
    assert "dataCategory: Time" in dim_date_txt
    assert "[date_key] > 0" in dim_date_txt

    # Relationships: exactly 21 star-schema relationships, zero fact-to-fact links
    rel_txt = (SM_DEF / "relationships.tmdl").read_text(encoding="utf-8")
    rels = re.findall(r"fromColumn:\s+(\w+)\.\w+\s+toColumn:\s+(\w+)\.\w+", rel_txt)
    assert len(rels) == 21, f"Expected 21 relationships, got {len(rels)}"
    for src_tbl, dst_tbl in rels:
        assert not (src_tbl.startswith("fact_") and dst_tbl.startswith("fact_")), (
            f"Forbidden fact-to-fact relationship detected: {src_tbl} -> {dst_tbl}"
        )


def test_strict_analytics_only_sources_and_zero_hardcoded_credentials() -> None:
    secret_patterns = [
        re.compile(r"PGPASSWORD|PG_BI_PASSWORD", re.IGNORECASE),
        re.compile(r"password\s*=", re.IGNORECASE),
        re.compile(r"KGAT_[A-Za-z0-9]+"),
    ]
    for tmdl in (SM_DEF / "tables").glob("*.tmdl"):
        txt = tmdl.read_text(encoding="utf-8")
        for pat in secret_patterns:
            assert not pat.search(txt), f"Credential leak pattern {pat.pattern} found in {tmdl.name}"
        if "PostgreSQL.Database" in txt:
            assert 'Schema="analytics"' in txt, f"Non-analytics schema reference in {tmdl.name}"
            assert 'Schema="raw"' not in txt
            assert 'Schema="staging"' not in txt


def test_all_55_measures_present_and_no_unsupported_kpis() -> None:
    m_txt = (SM_DEF / "tables" / "_Measures.tmdl").read_text(encoding="utf-8")
    measures = re.findall(r"^\s*measure\s+(?:'([^']+)'|([A-Za-z0-9_]+))\s*=", m_txt, flags=re.MULTILINE)
    measure_names = [a or b for a, b in measures]
    assert len(measure_names) == 55, f"Expected 55 DAX measures, found {len(measure_names)}"

    # Verify boolean-safe MoM DAX, verbatim stored VAT, and explicit 0 on 1-2 star floor
    assert "MINX(dim_date, INT(dim_date[is_complete_order_month])) = 1" in m_txt
    assert "stored_vat_bdt" in m_txt
    assert "fact_review[rating] IN {1, 2}) + 0" in m_txt

    # Ensure zero unsupported/prohibited KPIs were introduced
    forbidden_terms = ["churn", "retention", "lifetime value", "ltv", "delivery time", "delivery sla", "forecast", "rider"]
    lower_names = " | ".join(measure_names).lower()
    for term in forbidden_terms:
        assert term not in lower_names, f"Prohibited/unsupported metric term '{term}' found in DAX measures"


def test_pbir_v2_pages_visuals_drillthrough_and_bookmarks() -> None:
    pages_meta = json.loads((REP_DEF / "pages" / "pages.json").read_text(encoding="utf-8"))
    assert pages_meta["pageOrder"] == MAIN_PAGES + DRILLTHROUGH_PAGES
    assert pages_meta["activePageName"] == "ExecutiveOverview"

    # Verify hidden drill-through pages & zero invalid stackedBarChart types
    for dt_page in DRILLTHROUGH_PAGES:
        pjson = json.loads((REP_DEF / "pages" / dt_page / "page.json").read_text(encoding="utf-8"))
        assert pjson.get("visibility") == "HiddenInViewMode"

    visual_files = list((REP_DEF / "pages").glob("*/visuals/*/visual.json"))
    assert len(visual_files) >= 250
    for vf in visual_files:
        vjson = json.loads(vf.read_text(encoding="utf-8"))
        vtype = vjson["visual"]["visualType"]
        assert vtype != "stackedBarChart", f"Invalid custom visualType 'stackedBarChart' in {vf}"

    # Verify 6 Reset Filters bookmarks
    bm_meta = json.loads((REP_DEF / "bookmarks" / "bookmarks.json").read_text(encoding="utf-8"))
    assert len(bm_meta["items"]) == 6


def test_live_dax_reconciliation_and_six_screenshots_verified() -> None:
    summary_path = PHASE5_REPORTS / "phase_5_summary.json"
    csv_path = PHASE5_REPORTS / "powerbi_dax_validation.csv"
    assert summary_path.exists(), "phase_5_summary.json missing"
    assert csv_path.exists(), "powerbi_dax_validation.csv missing"

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert summary["overall_status"] == "PASS"
    assert summary["failed"] == 0
    assert summary["passed"] >= 330
    assert summary["dax_row_counts"]["fact_order"] == 1_000_000
    assert summary["dax_row_counts"]["fact_order_item"] == 2_498_660
    assert summary["dax_row_counts"]["fact_payment"] == 1_000_000
    assert summary["dax_row_counts"]["fact_review"] == 748_743

    for fname in SCREENSHOTS:
        p = SCREENSHOT_DIR / fname
        assert p.exists(), f"Missing genuine dashboard screenshot: {p}"
        assert p.stat().st_size > 50_000, f"Screenshot suspiciously small: {p}"
