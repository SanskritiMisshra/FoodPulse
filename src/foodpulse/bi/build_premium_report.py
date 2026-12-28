r"""Premium Enterprise Power BI Dashboard Redesign Generator (PBIR v2.0) for FoodPulse.

Generates a polished, industry-grade PBIR v2.0 report inside `D:\FoodPulse\powerbi\FoodPulse.Report`
while leaving the validated PostgreSQL warehouse, Import Mode M queries, star-schema relationships,
and 45+10 validated DAX measures completely intact.

Visual Design System:
  - Canvas: 1440x810 (16:9 widescreen, FitToPage), light blue-grey `#EEF2F7`.
  - Sidebar: 208px deep navy `#0F1E3A` persistent vertical navigation with brand mark,
    active white rounded pill indicator, 6 interactive PageNavigation buttons, and context footer.
  - Containers: crisp white `#FFFFFF` rounded cards (`radius: 10px`), `#DDE5EF` hairline border,
    subtle outer drop shadow, and semantic accent colors:
      * Navy   `#0F1E3A` — navigation & primary text
      * Teal   `#0D9488` — revenue & positive financial metrics
      * Blue   `#2563EB` — orders & operational volume
      * Purple `#7C3AED` — products, categories & ratings
      * Orange `#EA580C` — discounts & coupons
      * Red    `#DC2626` — cancellations, refunds & exceptions
      * Grey   `#64748B` — muted labels & neutral references
  - Interactions:
      * 6 main pages + 2 hidden Drill-Through pages (Branch Detail & Product Detail)
      * Reset Filters bookmark button on every main page
      * Rich multi-component financial tooltips on revenue & operational visuals
      * Zero persisted cross-filter state on default page load
"""

from __future__ import annotations

import json
import shutil
import uuid
from pathlib import Path
from typing import Any

# ---- Design System Tokens ----
CANVAS_W = 1440
CANVAS_H = 810
SIDEBAR_W = 208

NAVY = "#0F1E3A"
NAVY_CARD = "#172B4D"
NAVY_BORDER = "#243B63"
CANVAS_BG = "#EEF2F7"
CARD_BG = "#FFFFFF"
CARD_BORDER = "#DDE5EF"
TEXT_PRIMARY = "#0F1E3A"
TEXT_MUTED = "#5B6B82"
TEXT_LIGHT = "#CBD5E1"

TEAL = "#0D9488"
BLUE = "#2563EB"
PURPLE = "#7C3AED"
ORANGE = "#EA580C"
RED = "#DC2626"
SLATE = "#64748B"
EMERALD = "#059669"
AMBER_BG = "#FEF3C7"
AMBER_BORDER = "#F59E0B"
AMBER_TEXT = "#92400E"

NAV_PAGES = [
    ("ExecutiveOverview", "Executive Overview", "◫  Executive Overview"),
    ("SalesRevenue", "Sales & Revenue Analytics", "↗  Sales & Revenue"),
    ("ProductCategory", "Product & Category Analytics", "⬡  Product & Category"),
    ("BranchPerformance", "Branch Performance", "⌖  Branch Performance"),
    ("PaymentCoupon", "Payment & Coupon Analytics", "◈  Payment & Coupons"),
    ("CustomerFeedback", "Customer Feedback", "★  Customer Feedback"),
]

FINANCIAL_TOOLTIPS = [
    "Gross Item Value",
    "Item Discounts",
    "Order Subtotal",
    "Coupon Discounts",
    "Net Merchandise Revenue",
    "Delivery Fees",
    "VAT",
    "Gross Customer Billed",
]


def _guid(seed: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"foodpulse.pbir.v2.{seed}"))


def _lit(val: str) -> dict[str, Any]:
    return {"expr": {"Literal": {"Value": val}}}


def _solid(hex_color: str) -> dict[str, Any]:
    return {"solid": {"color": _lit(f"'{hex_color}'")}}


def _col_field(entity: str, prop: str) -> dict[str, Any]:
    return {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def _msr_field(prop: str) -> dict[str, Any]:
    return {"Measure": {"Expression": {"SourceRef": {"Entity": "_Measures"}}, "Property": prop}}


def _bool_filter(entity: str, prop: str, value: bool = False) -> dict[str, Any]:
    v = "true" if value else "false"
    return {
        "name": _guid(f"flt.{entity}.{prop}.{v}"),
        "field": _col_field(entity, prop),
        "type": "Categorical",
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
                            "Values": [[{"Literal": {"Value": v}}]],
                        }
                    }
                }
            ],
        },
        "howCreated": "User",
    }


def _str_in_filter(entity: str, prop: str, values: list[str]) -> dict[str, Any]:
    return {
        "name": _guid(f"flt.{entity}.{prop}.{','.join(values)}"),
        "field": _col_field(entity, prop),
        "type": "Categorical",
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
                            "Values": [[{"Literal": {"Value": f"'{v}'"}}] for v in values],
                        }
                    }
                }
            ],
        },
        "howCreated": "User",
    }


def _container_style(
    *,
    title: str | None = None,
    bg: str = CARD_BG,
    bg_transparency: int = 0,
    border_show: bool = True,
    border_color: str = CARD_BORDER,
    radius: int = 10,
    shadow: bool = True,
    title_size: int = 10,
    title_color: str = TEXT_PRIMARY,
) -> dict[str, Any]:
    vco: dict[str, Any] = {
        "background": [{"properties": {"show": _lit("true"), "color": _solid(bg), "transparency": _lit(f"{bg_transparency}D")}}],
        "border": [
            {
                "properties": {
                    "show": _lit("true" if border_show else "false"),
                    "color": _solid(border_color),
                    "radius": _lit(f"{radius}D"),
                }
            }
        ],
    }
    if shadow:
        vco["dropShadow"] = [
            {
                "properties": {
                    "show": _lit("true"),
                    "color": _solid("#0F172A"),
                    "position": _lit("'Outer'"),
                    "preset": _lit("'BottomRight'"),
                    "transparency": _lit("92D"),
                }
            }
        ]
    if title is not None:
        vco["title"] = [
            {
                "properties": {
                    "show": _lit("true"),
                    "text": _lit(f"'{title}'"),
                    "fontColor": _solid(title_color),
                    "fontSize": _lit(f"{title_size}D"),
                    "bold": _lit("true"),
                    "fontFamily": _lit("'Segoe UI Semibold', wf_segoe-ui_semibold, helvetica, arial, sans-serif"),
                }
            }
        ]
    else:
        vco["title"] = [{"properties": {"show": _lit("false")}}]
    return vco


def _visual_wrap(
    vid: str,
    x: int,
    y: int,
    w: int,
    h: int,
    z: int,
    visual_obj: dict[str, Any],
    *,
    filters: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    out: dict[str, Any] = {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.16.0/schema.json",
        "name": vid,
        "position": {"x": x, "y": y, "z": z, "height": h, "width": w, "tabOrder": z},
        "visual": visual_obj,
    }
    if filters:
        out["filterConfig"] = {"filters": filters}
    return out


def _shape(
    vid: str, x: int, y: int, w: int, h: int, z: int,
    fill_color: str, *, radius: int = 0, border_color: str | None = None, shadow: bool = False,
) -> dict[str, Any]:
    props: dict[str, Any] = {
        "shape": [{"properties": {"tileShape": _lit("'rectangle'"), "roundEdge": _lit(f"{radius}D")}}],
        "fill": [
            {
                "properties": {"show": _lit("true"), "fillColor": _solid(fill_color), "transparency": _lit("0D")},
                "selector": {"id": "default"},
            }
        ],
        "outline": [
            {
                "properties": {
                    "show": _lit("true" if border_color else "false"),
                    "lineColor": _solid(border_color or fill_color),
                    "weight": _lit("1D"),
                },
                "selector": {"id": "default"},
            }
        ],
    }
    vco = _container_style(title=None, bg=fill_color, bg_transparency=100, border_show=False, radius=0, shadow=shadow)
    return _visual_wrap(
        vid, x, y, w, h, z,
        {"visualType": "shape", "objects": props, "visualContainerObjects": vco, "drillFilterOtherVisuals": True},
    )


def _textbox(
    vid: str, x: int, y: int, w: int, h: int, z: int,
    runs_by_para: list[list[tuple[str, dict[str, Any]]]],
    *,
    bg: str = CARD_BG,
    bg_transparency: int = 100,
    border_show: bool = False,
    border_color: str = CARD_BORDER,
    radius: int = 8,
    shadow: bool = False,
) -> dict[str, Any]:
    paras = [
        {"textRuns": [{"value": txt, "textStyle": style} for txt, style in para]}
        for para in runs_by_para
    ]
    vco = _container_style(
        title=None, bg=bg, bg_transparency=bg_transparency,
        border_show=border_show, border_color=border_color, radius=radius, shadow=shadow,
    )
    return _visual_wrap(
        vid, x, y, w, h, z,
        {
            "visualType": "textbox",
            "objects": {"general": [{"properties": {"paragraphs": paras}}]},
            "visualContainerObjects": vco,
            "drillFilterOtherVisuals": True,
        },
    )


def _nav_button(
    vid: str, x: int, y: int, w: int, h: int, z: int,
    label: str, target_page: str, is_active: bool,
) -> dict[str, Any]:
    fill_hex = "#FFFFFF" if is_active else NAVY
    txt_hex = NAVY if is_active else "#E2E8F0"
    vco = _container_style(title=None, bg=NAVY, bg_transparency=100, border_show=False, radius=0, shadow=False)
    vco["visualLink"] = [
        {
            "properties": {
                "show": _lit("true"),
                "type": _lit("'PageNavigation'"),
                "navigationSection": _lit(f"'{target_page}'"),
                "tooltip": _lit(f"'Navigate to {label.strip()}'"),
            }
        }
    ]
    objs: dict[str, Any] = {
        "icon": [{"properties": {"show": _lit("false")}}],
        "shape": [{"properties": {"tileShape": _lit("'rectangle'"), "roundEdge": _lit("10D")}}],
        "text": [
            {"properties": {"show": _lit("true")}},
            {
                "properties": {
                    "text": _lit(f"'{label}'"),
                    "fontColor": _solid(txt_hex),
                    "fontSize": _lit("10D"),
                    "bold": _lit("true" if is_active else "false"),
                    "horizontalAlignment": _lit("'left'"),
                    "leftMargin": _lit("10D"),
                },
                "selector": {"id": "default"},
            },
        ],
        "fill": [
            {"properties": {"show": _lit("true" if is_active else "false")}},
            {
                "properties": {
                    "fillColor": _solid(fill_hex),
                    "transparency": _lit("0D"),
                },
                "selector": {"id": "default"},
            },
        ],
        "outline": [{"properties": {"show": _lit("false")}}],
    }
    return _visual_wrap(
        vid, x, y, w, h, z,
        {"visualType": "actionButton", "objects": objs, "visualContainerObjects": vco, "drillFilterOtherVisuals": True},
    )


def _reset_button(vid: str, x: int, y: int, w: int, h: int, z: int, bookmark_name: str) -> dict[str, Any]:
    vco = _container_style(title=None, bg=CARD_BG, bg_transparency=100, border_show=False, radius=0, shadow=False)
    vco["visualLink"] = [
        {
            "properties": {
                "show": _lit("true"),
                "type": _lit("'Bookmark'"),
                "bookmark": _lit(f"'{bookmark_name}'"),
                "tooltip": _lit("'Clear all slicers and filters on this page'"),
            }
        }
    ]
    objs: dict[str, Any] = {
        "icon": [{"properties": {"show": _lit("false")}}],
        "shape": [{"properties": {"tileShape": _lit("'rectangle'"), "roundEdge": _lit("8D")}}],
        "text": [
            {"properties": {"show": _lit("true")}},
            {
                "properties": {
                    "text": _lit("'↺ Reset'"),
                    "fontColor": _solid(NAVY),
                    "fontSize": _lit("9.5D"),
                    "bold": _lit("true"),
                },
                "selector": {"id": "default"},
            },
        ],
        "fill": [
            {"properties": {"show": _lit("true")}},
            {"properties": {"fillColor": _solid(CARD_BG), "transparency": _lit("0D")}, "selector": {"id": "default"}},
        ],
        "outline": [
            {"properties": {"show": _lit("true")}},
            {"properties": {"lineColor": _solid("#CBD5E1"), "weight": _lit("1D")}, "selector": {"id": "default"}},
        ],
    }
    return _visual_wrap(
        vid, x, y, w, h, z,
        {"visualType": "actionButton", "objects": objs, "visualContainerObjects": vco, "drillFilterOtherVisuals": True},
    )


def _back_button(vid: str, x: int, y: int, w: int, h: int, z: int) -> dict[str, Any]:
    vco = _container_style(title=None, bg=CARD_BG, bg_transparency=100, border_show=False, radius=0, shadow=False)
    vco["visualLink"] = [{"properties": {"show": _lit("true"), "type": _lit("'Back'"), "tooltip": _lit("'Return to previous page'")}}]
    objs: dict[str, Any] = {
        "icon": [{"properties": {"show": _lit("false")}}],
        "shape": [{"properties": {"tileShape": _lit("'rectangle'"), "roundEdge": _lit("8D")}}],
        "text": [
            {"properties": {"show": _lit("true")}},
            {"properties": {"text": _lit("'← Back'"), "fontColor": _solid("#FFFFFF"), "fontSize": _lit("10D"), "bold": _lit("true")}, "selector": {"id": "default"}},
        ],
        "fill": [
            {"properties": {"show": _lit("true")}},
            {"properties": {"fillColor": _solid(NAVY), "transparency": _lit("0D")}, "selector": {"id": "default"}},
        ],
        "outline": [{"properties": {"show": _lit("false")}}],
    }
    return _visual_wrap(
        vid, x, y, w, h, z,
        {"visualType": "actionButton", "objects": objs, "visualContainerObjects": vco, "drillFilterOtherVisuals": True},
    )


def _sidebar(prefix: str, active_page: str) -> list[dict[str, Any]]:
    visuals: list[dict[str, Any]] = [
        _shape(f"{prefix}_sb_bg", 0, 0, SIDEBAR_W, CANVAS_H, 100, NAVY),
        _shape(f"{prefix}_sb_logo_sq", 16, 18, 36, 36, 200, TEAL, radius=8),
        _textbox(
            f"{prefix}_sb_logo_txt", 14, 21, 40, 30, 300,
            [[("FP", {"fontWeight": "bold", "fontSize": "12pt", "color": "#FFFFFF"})]],
        ),
        _textbox(
            f"{prefix}_sb_brand", 58, 15, 140, 44, 310,
            [
                [("FoodPulse", {"fontWeight": "bold", "fontSize": "14pt", "color": "#FFFFFF"})],
                [("BI Analytics Platform", {"fontSize": "8pt", "color": "#94A3B8"})],
            ],
        ),
        _shape(f"{prefix}_sb_div", 16, 68, 176, 1, 210, NAVY_BORDER),
        _textbox(
            f"{prefix}_sb_sec", 16, 78, 176, 22, 320,
            [[("DASHBOARDS", {"fontWeight": "bold", "fontSize": "7.5pt", "color": "#64748B"})]],
        ),
    ]
    for idx, (pid, _disp, nav_lbl) in enumerate(NAV_PAGES):
        visuals.append(
            _nav_button(f"{prefix}_nav_{idx+1}", 12, 104 + idx * 48, 184, 40, 400 + idx * 10, nav_lbl, pid, pid == active_page)
        )
    # Sidebar bottom footer context card
    visuals.append(_shape(f"{prefix}_sb_ftr_bg", 12, 688, 184, 106, 220, NAVY_CARD, radius=8, border_color=NAVY_BORDER))
    visuals.append(
        _textbox(
            f"{prefix}_sb_ftr_txt", 18, 694, 172, 94, 330,
            [
                [("Juice Corner BD", {"fontWeight": "bold", "fontSize": "9pt", "color": "#FFFFFF"})],
                [("Simulated Dataset · 3 Dhaka Branches · BDT (৳)", {"fontSize": "7.5pt", "color": "#CBD5E1"})],
                [("Jan 11 – Jun 21, 2026 (162d)", {"fontSize": "7.5pt", "color": "#94A3B8"})],
                [("PostgreSQL Import · bi_ro", {"fontSize": "7pt", "color": "#64748B"})],
            ],
        )
    )
    return visuals


def _page_header(
    prefix: str, title: str, subtitle: str, *, title_w: int = 500,
) -> dict[str, Any]:
    return _textbox(
        f"{prefix}_title", SIDEBAR_W + 14, 10, title_w, 58, 1000,
        [
            [(title, {"fontWeight": "bold", "fontSize": "16pt", "color": TEXT_PRIMARY})],
            [(subtitle, {"fontSize": "8.5pt", "color": TEXT_MUTED})],
        ],
    )


def _notice_pill(vid: str, x: int, y: int, w: int, h: int, z: int, text: str) -> dict[str, Any]:
    return _textbox(
        vid, x, y, w, h, z,
        [[(text, {"fontSize": "8pt", "fontWeight": "bold", "color": AMBER_TEXT})]],
        bg=AMBER_BG, bg_transparency=0, border_show=True, border_color=AMBER_BORDER, radius=6, shadow=False,
    )


def _slicer(
    vid: str, x: int, y: int, w: int, h: int, z: int,
    entity: str, col: str, title: str,
    *, filters: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    vco = _container_style(title=title, radius=8, title_size=8, title_color=TEXT_MUTED)
    vis = {
        "visualType": "slicer",
        "query": {
            "queryState": {
                "Values": {
                    "projections": [{"field": _col_field(entity, col), "queryRef": f"{entity}.{col}", "active": True}]
                }
            }
        },
        "objects": {
            "data": [{"properties": {"mode": _lit("'Dropdown'")}}],
            "header": [{"properties": {"show": _lit("false")}}],
            "items": [{"properties": {"fontColor": _solid(TEXT_PRIMARY), "textSize": _lit("9D")}}],
        },
        "visualContainerObjects": vco,
        "drillFilterOtherVisuals": True,
    }
    return _visual_wrap(vid, x, y, w, h, z, vis, filters=filters)


def _kpi_card(
    vid: str, x: int, y: int, w: int, h: int, z: int,
    measure: str, label: str, accent: str,
    *, font_size: int = 20, display_units: int | None = None,
) -> list[dict[str, Any]]:
    vco = _container_style(title=label, radius=10, title_size=9, title_color=TEXT_MUTED)
    lbl_props: dict[str, Any] = {
        "fontSize": _lit(f"{font_size}D"),
        "color": _solid(TEXT_PRIMARY),
        "bold": _lit("true"),
    }
    if display_units is not None:
        lbl_props["labelDisplayUnits"] = _lit(f"{display_units}D")
    vis = {
        "visualType": "card",
        "query": {
            "queryState": {
                "Values": {"projections": [{"field": _msr_field(measure), "queryRef": f"_Measures.{measure}"}]}
            }
        },
        "objects": {
            "labels": [{"properties": lbl_props}],
            "categoryLabels": [{"properties": {"show": _lit("false")}}],
        },
        "visualContainerObjects": vco,
        "drillFilterOtherVisuals": True,
    }
    # Top semantic accent bar cleanly inset inside top of card
    bar = _shape(f"{vid}_bar", x + 10, y + 1, w - 20, 3, z + 5, accent, radius=2)
    return [_visual_wrap(vid, x, y, w, h, z, vis), bar]


def _chart(
    vid: str, x: int, y: int, w: int, h: int, z: int,
    vtype: str, cat_entity: str, cat_col: str, measures: list[str], title: str,
    *,
    legend: tuple[str, str] | None = None,
    tooltips: list[str] | None = None,
    primary_color: str | None = None,
    filters: list[dict[str, Any]] | None = None,
    show_data_labels: bool = False,
    sort_desc_measure: str | None = None,
) -> dict[str, Any]:
    qstate: dict[str, Any] = {
        "Category": {"projections": [{"field": _col_field(cat_entity, cat_col), "queryRef": f"{cat_entity}.{cat_col}", "active": True}]},
        "Y": {"projections": [{"field": _msr_field(m), "queryRef": f"_Measures.{m}"} for m in measures]},
    }
    if legend:
        qstate["Series"] = {"projections": [{"field": _col_field(legend[0], legend[1]), "queryRef": f"{legend[0]}.{legend[1]}"}]}
    if tooltips:
        qstate["Tooltips"] = {"projections": [{"field": _msr_field(tm), "queryRef": f"_Measures.{tm}"} for tm in tooltips]}

    objs: dict[str, Any] = {
        "categoryAxis": [{"properties": {"showAxisTitle": _lit("false"), "labelColor": _solid(TEXT_MUTED), "fontSize": _lit("8.5D")}}],
        "valueAxis": [{"properties": {"showAxisTitle": _lit("false"), "labelColor": _solid(TEXT_MUTED), "fontSize": _lit("8.5D"), "gridlineColor": _solid("#E2E8F0")}}],
        "labels": [{"properties": {"show": _lit("true" if show_data_labels else "false"), "color": _solid(TEXT_PRIMARY), "fontSize": _lit("8.5D")}}],
    }
    if primary_color and not legend and len(measures) == 1 and vtype != "donutChart":
        objs["dataPoint"] = [{"properties": {"fill": _solid(primary_color)}}]
    if vtype == "donutChart":
        objs = {
            "legend": [{"properties": {"show": _lit("true"), "position": _lit("'Right'"), "labelColor": _solid(TEXT_PRIMARY), "fontSize": _lit("8.5D")}}],
            "labels": [{"properties": {"show": _lit("true"), "labelStyle": _lit("'Percent of total'"), "color": _solid(TEXT_PRIMARY), "fontSize": _lit("8.5D")}}],
        }
    elif legend:
        objs["legend"] = [{"properties": {"show": _lit("true"), "position": _lit("'Top'"), "labelColor": _solid(TEXT_MUTED), "fontSize": _lit("8.5D")}}]

    query_obj: dict[str, Any] = {"queryState": qstate}
    if sort_desc_measure:
        query_obj["sortDefinition"] = {
            "sort": [{"field": _msr_field(sort_desc_measure), "direction": "Descending"}],
            "isDefaultSort": False,
        }

    vco = _container_style(title=title, radius=10, title_size=10)
    return _visual_wrap(
        vid, x, y, w, h, z,
        {
            "visualType": vtype,
            "query": query_obj,
            "objects": objs,
            "visualContainerObjects": vco,
            "drillFilterOtherVisuals": True,
        },
        filters=filters,
    )


def _waterfall(
    vid: str, x: int, y: int, w: int, h: int, z: int, title: str,
) -> dict[str, Any]:
    qstate: dict[str, Any] = {
        "Category": {"projections": [{"field": _col_field("_WaterfallStep", "step_label"), "queryRef": "_WaterfallStep.step_label", "active": True}]},
        "Y": {"projections": [{"field": _msr_field("Waterfall Component (BDT)"), "queryRef": "_Measures.Waterfall Component (BDT)"}]},
        "Tooltips": {"projections": [{"field": _msr_field(tm), "queryRef": f"_Measures.{tm}"} for tm in FINANCIAL_TOOLTIPS]},
    }
    objs = {
        "sentimentColors": [
            {
                "properties": {
                    "increaseFill": _solid(TEAL),
                    "decreaseFill": _solid(ORANGE),
                    "totalFill": _solid(NAVY),
                }
            }
        ],
        "categoryAxis": [{"properties": {"showAxisTitle": _lit("false"), "labelColor": _solid(TEXT_MUTED), "fontSize": _lit("8.5D")}}],
        "valueAxis": [{"properties": {"showAxisTitle": _lit("false"), "labelColor": _solid(TEXT_MUTED), "fontSize": _lit("8.5D")}}],
        "labels": [{"properties": {"show": _lit("true"), "color": _solid(TEXT_PRIMARY), "fontSize": _lit("8D")}}],
        "legend": [{"properties": {"show": _lit("true"), "position": _lit("'Top'"), "fontSize": _lit("8D")}}],
    }
    vco = _container_style(title=title, radius=10, title_size=10)
    return _visual_wrap(
        vid, x, y, w, h, z,
        {
            "visualType": "waterfallChart",
            "query": {"queryState": qstate},
            "objects": objs,
            "visualContainerObjects": vco,
            "drillFilterOtherVisuals": True,
        },
    )


def _table(
    vid: str, x: int, y: int, w: int, h: int, z: int,
    cols: list[tuple[str, str]], measures: list[str], title: str,
    *,
    filters: list[dict[str, Any]] | None = None,
    sort_desc_measure: str | None = None,
) -> dict[str, Any]:
    projs: list[dict[str, Any]] = [
        {"field": _col_field(ent, col), "queryRef": f"{ent}.{col}"} for ent, col in cols
    ] + [
        {"field": _msr_field(m), "queryRef": f"_Measures.{m}"} for m in measures
    ]
    objs = {
        "grid": [{"properties": {"gridHorizontal": _lit("true"), "gridHorizontalColor": _solid("#EDF2F7"), "gridVertical": _lit("false"), "textSize": _lit("8.5D")}}],
        "columnHeaders": [{"properties": {"fontColor": _solid(NAVY), "backColor": _solid("#F1F5F9"), "bold": _lit("true"), "fontSize": _lit("8.5D")}}],
        "values": [{"properties": {"fontColorPrimary": _solid(TEXT_PRIMARY), "backColorPrimary": _solid("#FFFFFF"), "fontColorSecondary": _solid(TEXT_PRIMARY), "backColorSecondary": _solid("#F8FAFC")}}],
        "total": [{"properties": {"totals": _lit("true"), "fontColor": _solid(NAVY), "backColor": _solid("#EFF6FF"), "bold": _lit("true")}}],
    }
    query_obj: dict[str, Any] = {"queryState": {"Values": {"projections": projs}}}
    if sort_desc_measure:
        query_obj["sortDefinition"] = {
            "sort": [{"field": _msr_field(sort_desc_measure), "direction": "Descending"}],
            "isDefaultSort": False,
        }
    vco = _container_style(title=title, radius=10, title_size=10)
    return _visual_wrap(
        vid, x, y, w, h, z,
        {
            "visualType": "tableEx",
            "query": query_obj,
            "objects": objs,
            "visualContainerObjects": vco,
            "drillFilterOtherVisuals": True,
        },
        filters=filters,
    )


def _build_theme() -> dict[str, Any]:
    return {
        "name": "FoodPulse Executive Enterprise Theme",
        "dataColors": [
            TEAL,    # Primary revenue / positive
            BLUE,    # Orders / operational volume
            PURPLE,  # Products / categories / ratings
            ORANGE,  # Discounts / coupons
            RED,     # Cancellations / exceptions
            SLATE,   # Neutral / secondary
            EMERALD, # Complementary positive
            "#0284C7",
        ],
        "background": CANVAS_BG,
        "foreground": TEXT_PRIMARY,
        "tableAccent": TEAL,
        "good": TEAL,
        "neutral": ORANGE,
        "bad": RED,
        "textClasses": {
            "callout": {"fontSize": 20, "fontFace": "Segoe UI Bold", "color": TEXT_PRIMARY},
            "title": {"fontSize": 10, "fontFace": "Segoe UI Semibold", "color": TEXT_PRIMARY},
            "header": {"fontSize": 9, "fontFace": "Segoe UI Semibold", "color": TEXT_PRIMARY},
            "label": {"fontSize": 8.5, "fontFace": "Segoe UI", "color": TEXT_MUTED},
        },
        "visualStyles": {
            "*": {
                "*": {
                    "background": [{"color": {"solid": {"color": CARD_BG}}, "transparency": 0}],
                    "border": [{"show": True, "color": {"solid": {"color": CARD_BORDER}}, "radius": 10}],
                    "visualHeader": [{"show": True}],
                }
            }
        },
    }


def _page_spec(
    name: str,
    display_name: str,
    visuals: list[dict[str, Any]],
    *,
    width: int = CANVAS_W,
    height: int = CANVAS_H,
    visibility: str | None = None,
    page_filters: list[dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    pjson: dict[str, Any] = {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.2.0/schema.json",
        "name": name,
        "displayName": display_name,
        "displayOption": "FitToPage",
        "height": height,
        "width": width,
        "objects": {
            "background": [{"properties": {"color": _solid(CANVAS_BG), "transparency": _lit("0D")}}]
        },
    }
    if visibility:
        pjson["visibility"] = visibility
    if page_filters:
        pjson["filterConfig"] = {"filters": page_filters}
    return pjson, visuals


def _build_all_pages() -> list[tuple[dict[str, Any], list[dict[str, Any]]]]:
    X0 = SIDEBAR_W + 14  # 222
    W_MAIN = CANVAS_W - X0 - 14  # 1204
    br_flt = [_bool_filter("dim_branch", "is_unknown_sentinel", False)]
    cp_flt = [_bool_filter("dim_coupon", "is_unknown_sentinel", False)]
    pages: list[tuple[dict[str, Any], list[dict[str, Any]]]] = []

    # =========================================================================
    # PAGE 1: Executive Overview
    # =========================================================================
    v1: list[dict[str, Any]] = [
        *_sidebar("p1", "ExecutiveOverview"),
        _page_header("p1", "Executive Overview", "Juice Corner BD (Simulated) · Completed-Order Scope · Currency: BDT (৳)", title_w=470),
        _slicer("p1_s1", 704, 14, 144, 52, 1100, "dim_date", "year_month", "Month"),
        _slicer("p1_s2", 856, 14, 166, 52, 1110, "dim_branch", "branch_name", "Branch", filters=br_flt),
        _slicer("p1_s3", 1030, 14, 146, 52, 1120, "fact_order", "order_type", "Order Channel"),
        _slicer("p1_s4", 1184, 14, 152, 52, 1130, "fact_order", "order_status", "Order Status"),
        _reset_button("p1_rst", 1344, 18, 82, 44, 1140, "bm_reset_p1"),
        _notice_pill("p1_note", X0, 72, W_MAIN, 30, 1150, "ⓘ  Partial-Month Notice: January 2026 (Jan 11–31, 21d) and June 2026 (Jun 1–21, 21d) are partial boundary months. Compare Feb–May for full-month trends."),
    ]
    # 6 KPI cards across 1204px: 6 * 192 + 5 * 10 = 1202px
    p1_kpis = [
        ("p1_k1", "Completed Orders", "Completed Orders", BLUE, 1),
        ("p1_k2", "Net Merchandise Revenue", "Net Merchandise Revenue", TEAL, None),
        ("p1_k3", "Net Operating Revenue", "Net Operating Revenue", TEAL, None),
        ("p1_k4", "Gross Customer Billed", "Gross Customer Billed", TEAL, None),
        ("p1_k5", "Average Order Value", "Average Order Value (Net)", BLUE, 1),
        ("p1_k6", "Average Review Rating", "Avg Review Rating (3–5★)", PURPLE, None),
    ]
    for i, (kid, msr, lbl, acc, du) in enumerate(p1_kpis):
        v1.extend(_kpi_card(kid, X0 + i * 202, 108, 192, 82, 2000 + i * 20, msr, lbl, acc, font_size=18, display_units=du))

    # Row 1 Charts (y=200, h=284): Monthly Revenue (680w) + Branch Revenue (512w)
    v1.append(_chart("p1_c1", X0, 200, 680, 284, 3000, "clusteredColumnChart", "dim_date", "year_month", ["Net Merchandise Revenue"], "Monthly Net Merchandise Revenue (BDT — Jan & Jun Partial 21d)", tooltips=FINANCIAL_TOOLTIPS, primary_color=TEAL, show_data_labels=True))
    v1.append(_chart("p1_c2", X0 + 692, 200, 512, 284, 3010, "clusteredBarChart", "dim_branch", "branch_name", ["Net Merchandise Revenue"], "Net Merchandise Revenue by Branch (BDT)", tooltips=FINANCIAL_TOOLTIPS, primary_color=TEAL, filters=br_flt, show_data_labels=True, sort_desc_measure="Net Merchandise Revenue"))

    # Row 2 Charts (y=496, h=300): Channel Donut (310w) + Order Status Table (420w) + Branch Summary Table (450w)
    v1.append(_chart("p1_c3", X0, 496, 310, 300, 3020, "donutChart", "fact_order", "order_type", ["Completed Orders"], "Completed Orders by Channel", tooltips=["Net Merchandise Revenue", "Delivery Fees", "Gross Customer Billed"]))
    v1.append(_table("p1_t1", X0 + 322, 496, 420, 300, 3030, [("fact_order", "order_type"), ("fact_order", "order_status")], ["Total Orders (All)", "All-Orders Gross Billed"], "Order Status Breakdown (All 1,000,000 Orders)", sort_desc_measure="Total Orders (All)"))
    v1.append(_table("p1_t2", X0 + 754, 496, 450, 300, 3040, [("dim_branch", "branch_name")], ["Completed Orders", "Net Merchandise Revenue", "Gross Customer Billed", "Average Order Value"], "Revenue & Order Performance Summary by Branch", filters=br_flt, sort_desc_measure="Net Merchandise Revenue"))
    pages.append(_page_spec("ExecutiveOverview", "Executive Overview", v1))

    # =========================================================================
    # PAGE 2: Sales & Revenue Analytics
    # =========================================================================
    v2: list[dict[str, Any]] = [
        *_sidebar("p2", "SalesRevenue"),
        _page_header("p2", "Sales & Revenue Analytics", "9-Component Financial Pipeline · Authoritative Stored 5% VAT (Verbatim) · Zero Double-Counting", title_w=540),
        _slicer("p2_s1", 780, 14, 174, 52, 1100, "dim_date", "year_month", "Month"),
        _slicer("p2_s2", 964, 14, 188, 52, 1110, "dim_branch", "branch_name", "Branch", filters=br_flt),
        _slicer("p2_s3", 1162, 14, 174, 52, 1120, "fact_order", "order_type", "Order Channel"),
        _reset_button("p2_rst", 1344, 18, 82, 44, 1140, "bm_reset_p2"),
    ]
    # 8 KPI cards across 1204px: 8 * 143 + 7 * 8 = 1200px
    p2_kpis = [
        ("p2_k1", "Gross Item Value", "Gross Item Value", TEAL),
        ("p2_k2", "Item Discounts", "Item Discounts", ORANGE),
        ("p2_k3", "Coupon Discounts", "Coupon Discounts", ORANGE),
        ("p2_k4", "Net Merchandise Revenue", "Net Merchandise Rev", TEAL),
        ("p2_k5", "Delivery Fees", "Delivery Fees", BLUE),
        ("p2_k6", "Net Operating Revenue", "Net Operating Rev", TEAL),
        ("p2_k7", "VAT", "Stored VAT (5%)", SLATE),
        ("p2_k8", "Gross Customer Billed", "Gross Customer Billed", NAVY),
    ]
    for i, (kid, msr, lbl, acc) in enumerate(p2_kpis):
        v2.extend(_kpi_card(kid, X0 + i * 151, 76, 143, 76, 2000 + i * 20, msr, lbl, acc, font_size=15))

    # Row 1 (y=162, h=206): Daily Revenue Trend (490w) + Monthly Revenue Trend (352w) + Waterfall (342w)
    v2.append(_chart("p2_c1", X0, 162, 490, 206, 3000, "areaChart", "dim_date", "full_date", ["Net Merchandise Revenue"], "Daily Net Merchandise Revenue Trend (162 Active Days)", tooltips=FINANCIAL_TOOLTIPS, primary_color=TEAL))
    v2.append(_chart("p2_c2", X0 + 500, 162, 344, 206, 3010, "clusteredColumnChart", "dim_date", "year_month", ["Net Merchandise Revenue"], "Monthly Revenue Trend (Jan & Jun Partial)", tooltips=FINANCIAL_TOOLTIPS, primary_color=TEAL))
    v2.append(_waterfall("p2_c3", X0 + 854, 162, 350, 206, 3020, "Revenue Composition Waterfall (to Gross Billed)"))

    # Row 2 (y=378, h=202): Daily Order Volume (490w) + Branch Revenue Comparison (344w) + AOV by Branch (350w)
    v2.append(_chart("p2_c4", X0, 378, 490, 202, 3030, "lineChart", "dim_date", "full_date", ["Completed Orders"], "Daily Completed Order Volume (162 Active Days)", tooltips=["Net Merchandise Revenue", "Average Order Value"], primary_color=BLUE))
    v2.append(_chart("p2_c5", X0 + 500, 378, 344, 202, 3040, "clusteredBarChart", "dim_branch", "branch_name", ["Net Merchandise Revenue", "Delivery Fees"], "Branch-Wise Revenue & Delivery Fees (BDT)", tooltips=FINANCIAL_TOOLTIPS, filters=br_flt))
    v2.append(_chart("p2_c6", X0 + 854, 378, 350, 202, 3050, "clusteredBarChart", "dim_branch", "branch_name", ["Average Order Value"], "Average Order Value by Branch (BDT)", tooltips=FINANCIAL_TOOLTIPS, primary_color=BLUE, filters=br_flt, show_data_labels=True))

    # Row 3 (y=590, h=206): Channel Contribution Donut (330w) + Monthly Financial Pipeline Table (862w)
    v2.append(_chart("p2_c7", X0, 590, 330, 206, 3060, "donutChart", "fact_order", "order_type", ["Net Merchandise Revenue"], "Revenue Contribution by Order Channel", tooltips=FINANCIAL_TOOLTIPS))
    v2.append(_table("p2_t1", X0 + 342, 590, 862, 206, 3070, [("dim_date", "year_month"), ("dim_date", "is_complete_order_month")], ["Completed Orders", "Gross Item Value", "Item Discounts", "Coupon Discounts", "Net Merchandise Revenue", "Delivery Fees", "VAT", "Gross Customer Billed", "MoM Net Merchandise Growth %"], "Monthly Financial Pipeline & Guarded MoM Growth (BLANK on Partial Months)"))
    pages.append(_page_spec("SalesRevenue", "Sales & Revenue Analytics", v2))

    # =========================================================================
    # PAGE 3: Product & Category Analytics
    # =========================================================================
    v3: list[dict[str, Any]] = [
        *_sidebar("p3", "ProductCategory"),
        _page_header("p3", "Product & Category Analytics", "Strict Item Grain (fact_order_item) · Line Subtotal Prevents Coupon Double-Counting · Revenue ≠ Demand", title_w=540),
        _slicer("p3_s1", 766, 14, 144, 52, 1100, "dim_category", "category_name", "Category"),
        _slicer("p3_s2", 918, 14, 152, 52, 1110, "dim_product", "product_name", "Product"),
        _slicer("p3_s3", 1078, 14, 134, 52, 1120, "dim_branch", "branch_name", "Branch", filters=br_flt),
        _slicer("p3_s4", 1220, 14, 116, 52, 1130, "dim_date", "year_month", "Month"),
        _reset_button("p3_rst", 1344, 18, 82, 44, 1140, "bm_reset_p3"),
    ]
    # 6 KPI cards across 1204px
    p3_kpis = [
        ("p3_k1", "Units Sold", "Total Units Sold", BLUE),
        ("p3_k2", "Product Gross Item Value", "Gross Item Value", TEAL),
        ("p3_k3", "Product Item Discounts", "Item Discounts", ORANGE),
        ("p3_k4", "Product Line Subtotal", "Net Item Sales (Subtotal)", PURPLE),
        ("p3_k5", "Number of Products", "Active Products", PURPLE),
        ("p3_k6", "Number of Categories", "Menu Categories", SLATE),
    ]
    for i, (kid, msr, lbl, acc) in enumerate(p3_kpis):
        v3.extend(_kpi_card(kid, X0 + i * 202, 76, 192, 76, 2000 + i * 20, msr, lbl, acc, font_size=18))

    # Row 1 (y=162, h=208): Top Products by Net Item Sales (430w) + Top Products by Units Sold (430w) + Category Revenue Donut (324w)
    prod_tips = ["Units Sold", "Product Gross Item Value", "Product Item Discounts", "Product Line Subtotal", "Average Selling Price", "Average Review Rating"]
    v3.append(_chart("p3_c1", X0, 162, 430, 208, 3000, "clusteredBarChart", "dim_product", "product_name", ["Product Line Subtotal"], "Top Products by Net Item Sales (Line Subtotal, BDT)", tooltips=prod_tips, primary_color=PURPLE, sort_desc_measure="Product Line Subtotal"))
    v3.append(_chart("p3_c2", X0 + 440, 162, 430, 208, 3010, "clusteredBarChart", "dim_product", "product_name", ["Units Sold"], "Top Products by Units Sold (Demand Volume)", tooltips=prod_tips, primary_color=BLUE, sort_desc_measure="Units Sold"))
    v3.append(_chart("p3_c3", X0 + 880, 162, 324, 208, 3020, "donutChart", "dim_category", "category_name", ["Product Line Subtotal"], "Category Revenue Contribution", tooltips=prod_tips))

    # Row 2 (y=380, h=196): Category Unit Contribution (360w) + Product Discounts (410w) + Avg Selling Price (414w)
    v3.append(_chart("p3_c4", X0, 380, 360, 196, 3030, "clusteredBarChart", "dim_category", "category_name", ["Units Sold"], "Category Unit Contribution (Units Sold)", tooltips=prod_tips, primary_color=BLUE, show_data_labels=True, sort_desc_measure="Units Sold"))
    v3.append(_chart("p3_c5", X0 + 370, 380, 410, 196, 3040, "clusteredBarChart", "dim_product", "product_name", ["Product Item Discounts"], "Product-Level Item Discount Comparison (BDT)", tooltips=prod_tips, primary_color=ORANGE, sort_desc_measure="Product Item Discounts"))
    v3.append(_chart("p3_c6", X0 + 790, 380, 414, 196, 3050, "clusteredColumnChart", "dim_product", "product_name", ["Average Selling Price"], "Average Realized Selling Price by Product (BDT)", tooltips=prod_tips, primary_color=TEAL, sort_desc_measure="Average Selling Price"))

    # Row 3 (y=586, h=210): Ranked Product Revenue Contribution Matrix (1204w)
    v3.append(_table("p3_t1", X0, 586, W_MAIN, 210, 3060, [("dim_category", "category_name"), ("dim_product", "product_name")], ["Product Revenue Rank", "Units Sold", "Average Selling Price", "Product Gross Item Value", "Product Item Discounts", "Product Line Subtotal", "Category Subtotal Share %", "Category Unit Share %", "Average Review Rating"], "Ranked Product Revenue & Demand Contribution Matrix (Right-Click Any Product for Drill-Through)", sort_desc_measure="Product Line Subtotal"))
    pages.append(_page_spec("ProductCategory", "Product & Category Analytics", v3))

    # =========================================================================
    # PAGE 4: Branch Performance
    # =========================================================================
    v4: list[dict[str, Any]] = [
        *_sidebar("p4", "BranchPerformance"),
        _page_header("p4", "Branch Performance", "Juice Corner BD — Dhanmondi, Gulshan & Banani · Right-Click Any Branch for Drill-Through Detail", title_w=540),
        _slicer("p4_s1", 780, 14, 174, 52, 1100, "dim_date", "year_month", "Month"),
        _slicer("p4_s2", 964, 14, 180, 52, 1110, "fact_order", "order_type", "Order Channel"),
        _slicer("p4_s3", 1154, 14, 182, 52, 1120, "fact_order", "order_status", "Order Status"),
        _reset_button("p4_rst", 1344, 18, 82, 44, 1140, "bm_reset_p4"),
    ]
    # 5 KPI cards across 1204px: 5 * 232 + 4 * 11 = 1204px
    p4_kpis = [
        ("p4_k1", "Completed Orders", "Completed Orders", BLUE, 1),
        ("p4_k2", "Net Merchandise Revenue", "Net Merchandise Revenue", TEAL, None),
        ("p4_k3", "Net Operating Revenue", "Net Operating Revenue", TEAL, None),
        ("p4_k4", "Average Order Value", "Average Order Value (Net)", BLUE, 1),
        ("p4_k5", "Average Review Rating", "Avg Review Rating (3–5★)", PURPLE, None),
    ]
    for i, (kid, msr, lbl, acc, du) in enumerate(p4_kpis):
        v4.extend(_kpi_card(kid, X0 + i * 243, 76, 232, 78, 2000 + i * 20, msr, lbl, acc, font_size=18, display_units=du))

    # Row 1 (y=164, h=212): Revenue by Branch (394w) + Orders by Branch (394w) + Branch Contribution Donut (394w)
    v4.append(_chart("p4_c1", X0, 164, 394, 212, 3000, "clusteredColumnChart", "dim_branch", "branch_name", ["Net Merchandise Revenue"], "Net Merchandise Revenue by Branch (BDT)", tooltips=FINANCIAL_TOOLTIPS, primary_color=TEAL, filters=br_flt, show_data_labels=True))
    v4.append(_chart("p4_c2", X0 + 405, 164, 394, 212, 3010, "clusteredColumnChart", "dim_branch", "branch_name", ["Completed Orders"], "Completed Orders by Branch", tooltips=FINANCIAL_TOOLTIPS, primary_color=BLUE, filters=br_flt, show_data_labels=True))
    v4.append(_chart("p4_c3", X0 + 810, 164, 394, 212, 3020, "donutChart", "dim_branch", "branch_name", ["Net Merchandise Revenue"], "Branch Revenue Contribution Share", tooltips=FINANCIAL_TOOLTIPS, filters=br_flt))

    # Row 2 (y=386, h=202): AOV by Branch (394w) + Order Channel Mix by Branch (394w) + Review Rating by Branch (394w)
    v4.append(_chart("p4_c4", X0, 386, 394, 202, 3030, "clusteredBarChart", "dim_branch", "branch_name", ["Average Order Value"], "Average Order Value by Branch (BDT)", tooltips=FINANCIAL_TOOLTIPS, primary_color=TEAL, filters=br_flt, show_data_labels=True))
    v4.append(_chart("p4_c5", X0 + 405, 386, 394, 202, 3040, "barChart", "dim_branch", "branch_name", ["Completed Orders"], "Order Channel Mix by Branch", legend=("fact_order", "order_type"), tooltips=["Delivery Share %", "Net Merchandise Revenue"], filters=br_flt))
    v4.append(_chart("p4_c6", X0 + 810, 386, 394, 202, 3050, "clusteredBarChart", "dim_branch", "branch_name", ["Average Review Rating"], "Average Completed-Order Rating by Branch", tooltips=["Review Count", "Five-Star Reviews", "Four-Star Reviews"], primary_color=PURPLE, filters=br_flt, show_data_labels=True))

    # Row 3 (y=598, h=198): Order Status & Financial Scorecard by Branch (1204w)
    v4.append(_table("p4_t1", X0, 598, W_MAIN, 198, 3060, [("dim_branch", "branch_name")], ["Completed Orders", "In-Flight Orders", "Cancelled Orders", "Order Cancellation Rate", "Delivery Share %", "Net Merchandise Revenue", "Branch Revenue Share %", "Delivery Fees", "Gross Customer Billed", "Review Count", "Average Review Rating"], "Order Status Distribution & Executive Branch Scorecard (Zero Multi-Fact Fan-Out)", filters=br_flt, sort_desc_measure="Net Merchandise Revenue"))
    pages.append(_page_spec("BranchPerformance", "Branch Performance", v4))

    # =========================================================================
    # PAGE 5: Payment & Coupon Analytics
    # =========================================================================
    v5: list[dict[str, Any]] = [
        *_sidebar("p5", "PaymentCoupon"),
        _page_header("p5", "Payment & Coupon Analytics", "Settlement Volume ≠ Revenue · Paid = Gross Billed · FREEDEL = Fixed ৳50 Discount", title_w=540),
        _slicer("p5_s1", 766, 14, 134, 52, 1100, "dim_date", "year_month", "Month"),
        _slicer("p5_s2", 908, 14, 146, 52, 1110, "dim_payment_method", "method_code", "Payment Method"),
        _slicer("p5_s3", 1062, 14, 134, 52, 1120, "dim_coupon", "coupon_code", "Coupon", filters=cp_flt),
        _slicer("p5_s4", 1204, 14, 132, 52, 1130, "fact_order", "order_type", "Order Channel"),
        _reset_button("p5_rst", 1344, 18, 82, 44, 1140, "bm_reset_p5"),
    ]
    # 5 KPI cards across 1204px
    p5_kpis = [
        ("p5_k1", "Payment Amount", "Total Payment Amount", NAVY),
        ("p5_k2", "Paid Payment Amount", "Paid Payment Amount", TEAL),
        ("p5_k3", "Pending Payment Amount", "Pending Payment Amount", ORANGE),
        ("p5_k4", "Refunded Payment Amount", "Refunded Payment Amount", RED),
        ("p5_k5", "Coupon Discounts", "Completed Coupon Discounts", ORANGE),
    ]
    for i, (kid, msr, lbl, acc) in enumerate(p5_kpis):
        v5.extend(_kpi_card(kid, X0 + i * 243, 76, 232, 78, 2000 + i * 20, msr, lbl, acc, font_size=18))

    # Row 1 (y=164, h=208): Payment Amount by Method (430w) + Payment Count by Method (430w) + Payment Status Donut (324w)
    pay_tips = ["Payment Transactions", "Paid Payment Amount", "Pending Payment Amount", "Refund Amount"]
    v5.append(_chart("p5_c1", X0, 164, 430, 208, 3000, "clusteredBarChart", "dim_payment_method", "method_code", ["Paid Payment Amount"], "Settled Paid Volume by Payment Method (BDT)", tooltips=pay_tips, primary_color=TEAL, sort_desc_measure="Paid Payment Amount"))
    v5.append(_chart("p5_c2", X0 + 440, 164, 430, 208, 3010, "clusteredBarChart", "dim_payment_method", "method_code", ["Payment Transactions"], "Payment Transaction Count by Method", tooltips=pay_tips, primary_color=BLUE, sort_desc_measure="Payment Transactions"))
    v5.append(_chart("p5_c3", X0 + 880, 164, 324, 208, 3020, "donutChart", "fact_payment", "payment_status", ["Payment Amount"], "Payment Status Distribution (Amount)", tooltips=["Payment Transactions", "Refund Amount"]))

    # Row 2 (y=382, h=204): Coupon Usage by Coupon (394w) + Coupon Discount Cost (394w) + FREEDEL by Order Channel (394w)
    cp_tips = ["Coupon Redemptions (Completed)", "Coupon Discounts", "Avg Coupon Discount", "Delivery Fees", "Net Merchandise Revenue"]
    v5.append(_chart("p5_c4", X0, 382, 394, 204, 3030, "clusteredBarChart", "dim_coupon", "coupon_code", ["Coupon Redemptions (Completed)"], "Coupon Usage by Code (Actual Completed Redemptions)", tooltips=cp_tips, primary_color=BLUE, filters=cp_flt, show_data_labels=True, sort_desc_measure="Coupon Redemptions (Completed)"))
    v5.append(_chart("p5_c5", X0 + 405, 382, 394, 204, 3040, "clusteredBarChart", "dim_coupon", "coupon_code", ["Coupon Discounts"], "Coupon Discount Cost by Code (BDT)", tooltips=cp_tips, primary_color=ORANGE, filters=cp_flt, show_data_labels=True, sort_desc_measure="Coupon Discounts"))
    freedel_flt = [_str_in_filter("dim_coupon", "coupon_code", ["FREEDEL"])]
    v5.append(_chart("p5_c6", X0 + 810, 382, 394, 204, 3050, "clusteredColumnChart", "fact_order", "order_type", ["Coupon Discounts", "Delivery Fees"], "FREEDEL Analysis by Channel (Fixed ৳50 Discount vs Delivery Fees)", tooltips=cp_tips, filters=freedel_flt, show_data_labels=True))

    # Row 3 (y=596, h=200): Paid vs Pending vs Refunded Reconciliation Table (596w) + Coupon & FREEDEL Channel Table (596w)
    v5.append(_table("p5_t1", X0, 596, 596, 200, 3060, [("dim_payment_method", "method_code"), ("fact_payment", "payment_status")], ["Payment Transactions", "Paid Payment Amount", "Pending Payment Amount", "Refunded Payment Amount", "Refund Amount"], "Paid vs Pending vs Refunded Payment Reconciliation", sort_desc_measure="Payment Transactions"))
    v5.append(_table("p5_t2", X0 + 608, 596, 596, 200, 3070, [("dim_coupon", "coupon_code"), ("fact_order", "order_type")], ["Coupon Redemptions (Completed)", "Coupon Discounts", "Avg Coupon Discount", "Delivery Fees"], "Coupon Discount Cost & Channel Governance (Excludes Stale used_count)", filters=cp_flt, sort_desc_measure="Coupon Discounts"))
    pages.append(_page_spec("PaymentCoupon", "Payment & Coupon Analytics", v5))

    # =========================================================================
    # PAGE 6: Customer Feedback
    # =========================================================================
    v6: list[dict[str, Any]] = [
        *_sidebar("p6", "CustomerFeedback"),
        _page_header("p6", "Customer Feedback & Ratings", "Completed-Order Reviews · Simulated 3–5★ Floor (Zero 1–2★ Reviews) · No Churn/LTV/Retention Claims", title_w=540),
        _slicer("p6_s1", 766, 14, 144, 52, 1100, "dim_branch", "branch_name", "Branch", filters=br_flt),
        _slicer("p6_s2", 918, 14, 144, 52, 1110, "dim_category", "category_name", "Category"),
        _slicer("p6_s3", 1070, 14, 140, 52, 1120, "dim_product", "product_name", "Product"),
        _slicer("p6_s4", 1218, 14, 118, 52, 1130, "fact_review", "is_completed_order_review", "Completed Only"),
        _reset_button("p6_rst", 1344, 18, 82, 44, 1140, "bm_reset_p6"),
        _notice_pill("p6_note", X0, 72, W_MAIN, 30, 1150, "ⓘ  Data Integrity Disclosure: The simulated dataset contains 0 reviews at 1–2★ (ratings span 3–5★ only) and 33 flagged non-completed-order reviews. This does NOT prove perfect customer satisfaction."),
    ]
    # 5 KPI cards across 1204px
    p6_kpis = [
        ("p6_k1", "Review Count", "Completed-Order Reviews", PURPLE),
        ("p6_k2", "Average Review Rating", "Average Review Rating", PURPLE),
        ("p6_k3", "Five-Star Reviews", "Five-Star Reviews (5★)", TEAL),
        ("p6_k4", "Four-Star Reviews", "Four-Star Reviews (4★)", BLUE),
        ("p6_k5", "Low-Star Reviews (1-2 Star)", "Low-Star Reviews (1–2★ Floor)", RED),
    ]
    for i, (kid, msr, lbl, acc) in enumerate(p6_kpis):
        v6.extend(_kpi_card(kid, X0 + i * 243, 108, 232, 78, 2000 + i * 20, msr, lbl, acc, font_size=19))

    # Row 1 (y=196, h=194): Rating Distribution (340w) + Avg Rating by Branch (380w) + Review Count by Month (464w)
    rev_tips = ["Review Count", "Five-Star Reviews", "Four-Star Reviews", "Three-Star Reviews", "Average Review Rating"]
    v6.append(_chart("p6_c1", X0, 196, 340, 194, 3000, "clusteredColumnChart", "fact_review", "rating", ["Review Count"], "Review Rating Distribution (3–5★ Floor; 0 at 1–2★)", tooltips=rev_tips, primary_color=PURPLE, show_data_labels=True))
    v6.append(_chart("p6_c2", X0 + 350, 196, 380, 194, 3010, "clusteredBarChart", "dim_branch", "branch_name", ["Average Review Rating"], "Average Rating by Branch", tooltips=rev_tips, primary_color=PURPLE, filters=br_flt, show_data_labels=True))
    v6.append(_chart("p6_c3", X0 + 740, 196, 464, 194, 3020, "clusteredColumnChart", "dim_date", "year_month", ["Review Count"], "Review Count by Month (Jan & Jun Partial 21d)", tooltips=rev_tips, primary_color=BLUE, show_data_labels=True))

    # Row 2 (y=400, h=198): Review Volume by Product (596w) + Rating Distribution by Product (596w)
    v6.append(_chart("p6_c4", X0, 400, 596, 198, 3030, "clusteredBarChart", "dim_product", "product_name", ["Review Count"], "Review Volume by Product", tooltips=rev_tips, primary_color=BLUE, sort_desc_measure="Review Count"))
    v6.append(_chart("p6_c5", X0 + 608, 400, 596, 198, 3040, "barChart", "dim_product", "product_name", ["Review Count"], "Rating Distribution by Product (3★ / 4★ / 5★)", legend=("fact_review", "rating"), tooltips=rev_tips, sort_desc_measure="Review Count"))

    # Row 3 (y=608, h=188): Reviews by Rating & Branch Table (1204w)
    v6.append(_table("p6_t1", X0, 608, W_MAIN, 188, 3050, [("dim_branch", "branch_name")], ["Review Count", "Five-Star Reviews", "Four-Star Reviews", "Three-Star Reviews", "Low-Star Reviews (1-2 Star)", "Non-Completed Order Reviews", "Average Review Rating"], "Reviews by Rating & Branch (Strict Review Grain — Zero Revenue Fan-Out)", filters=br_flt, sort_desc_measure="Review Count"))
    pages.append(_page_spec("CustomerFeedback", "Customer Feedback", v6))

    # =========================================================================
    # HIDDEN DRILL-THROUGH PAGE 7: Branch Detail
    # =========================================================================
    dt_branch_flt = [
        {
            "name": _guid("dt.branch.branch_name"),
            "field": _col_field("dim_branch", "branch_name"),
            "type": "Categorical",
            "howCreated": "Drillthrough",
        }
    ]
    v7: list[dict[str, Any]] = [
        _shape("dt1_hdr_bg", 0, 0, CANVAS_W, 74, 100, NAVY),
        _back_button("dt1_back", 18, 17, 96, 40, 200),
        _textbox("dt1_title", 128, 14, 900, 48, 210, [
            [("FoodPulse — Branch Drill-Through Detail", {"fontWeight": "bold", "fontSize": "16pt", "color": "#FFFFFF"})],
            [("Filtered to selected branch · Use ← Back to return to previous dashboard page", {"fontSize": "9pt", "color": "#CBD5E1"})],
        ]),
    ]
    dt1_kpis = [
        ("dt1_k1", "Completed Orders", "Completed Orders", BLUE),
        ("dt1_k2", "Net Merchandise Revenue", "Net Merchandise Revenue", TEAL),
        ("dt1_k3", "Delivery Fees", "Delivery Fees", BLUE),
        ("dt1_k4", "Gross Customer Billed", "Gross Customer Billed", TEAL),
        ("dt1_k5", "Average Order Value", "Average Order Value", BLUE),
        ("dt1_k6", "Average Review Rating", "Avg Review Rating", PURPLE),
    ]
    for i, (kid, msr, lbl, acc) in enumerate(dt1_kpis):
        v7.extend(_kpi_card(kid, 18 + i * 236, 90, 224, 82, 2000 + i * 20, msr, lbl, acc, font_size=19))
    v7.append(_chart("dt1_c1", 18, 184, 700, 290, 3000, "clusteredColumnChart", "dim_date", "year_month", ["Net Merchandise Revenue"], "Selected Branch — Monthly Net Merchandise Revenue", tooltips=FINANCIAL_TOOLTIPS, primary_color=TEAL, show_data_labels=True))
    v7.append(_chart("dt1_c2", 730, 184, 692, 290, 3010, "clusteredBarChart", "dim_product", "product_name", ["Product Line Subtotal"], "Selected Branch — Top Products by Net Item Sales", tooltips=prod_tips, primary_color=PURPLE, sort_desc_measure="Product Line Subtotal"))
    v7.append(_table("dt1_t1", 18, 486, 1404, 306, 3020, [("dim_category", "category_name"), ("dim_product", "product_name")], ["Units Sold", "Average Selling Price", "Product Item Discounts", "Product Line Subtotal", "Review Count", "Average Review Rating"], "Selected Branch — Complete Menu Performance", sort_desc_measure="Product Line Subtotal"))
    pages.append(_page_spec("BranchDetailDrillthrough", "Branch Detail (Drill-Through)", v7, visibility="HiddenInViewMode", page_filters=dt_branch_flt))

    # =========================================================================
    # HIDDEN DRILL-THROUGH PAGE 8: Product Detail
    # =========================================================================
    dt_prod_flt = [
        {
            "name": _guid("dt.product.product_name"),
            "field": _col_field("dim_product", "product_name"),
            "type": "Categorical",
            "howCreated": "Drillthrough",
        }
    ]
    v8: list[dict[str, Any]] = [
        _shape("dt2_hdr_bg", 0, 0, CANVAS_W, 74, 100, NAVY),
        _back_button("dt2_back", 18, 17, 96, 40, 200),
        _textbox("dt2_title", 128, 14, 900, 48, 210, [
            [("FoodPulse — Product Drill-Through Detail", {"fontWeight": "bold", "fontSize": "16pt", "color": "#FFFFFF"})],
            [("Filtered to selected product · Strict item-grain & review-grain metrics · Use ← Back to return", {"fontSize": "9pt", "color": "#CBD5E1"})],
        ]),
    ]
    dt2_kpis = [
        ("dt2_k1", "Units Sold", "Units Sold", BLUE),
        ("dt2_k2", "Product Gross Item Value", "Gross Item Value", TEAL),
        ("dt2_k3", "Product Item Discounts", "Item Discounts", ORANGE),
        ("dt2_k4", "Product Line Subtotal", "Net Item Sales (Subtotal)", PURPLE),
        ("dt2_k5", "Average Selling Price", "Avg Selling Price", TEAL),
        ("dt2_k6", "Average Review Rating", "Avg Review Rating", PURPLE),
    ]
    for i, (kid, msr, lbl, acc) in enumerate(dt2_kpis):
        v8.extend(_kpi_card(kid, 18 + i * 236, 90, 224, 82, 2000 + i * 20, msr, lbl, acc, font_size=19))
    v8.append(_chart("dt2_c1", 18, 184, 700, 290, 3000, "clusteredColumnChart", "dim_date", "year_month", ["Product Line Subtotal"], "Selected Product — Monthly Net Item Sales (BDT)", tooltips=prod_tips, primary_color=PURPLE, show_data_labels=True))
    v8.append(_chart("dt2_c2", 730, 184, 692, 290, 3010, "clusteredBarChart", "dim_branch", "branch_name", ["Product Line Subtotal"], "Selected Product — Net Item Sales by Branch", tooltips=prod_tips, primary_color=TEAL, filters=br_flt, show_data_labels=True))
    v8.append(_table("dt2_t1", 18, 486, 1404, 306, 3020, [("dim_branch", "branch_name")], ["Units Sold", "Product Gross Item Value", "Product Item Discounts", "Product Line Subtotal", "Review Count", "Five-Star Reviews", "Four-Star Reviews", "Average Review Rating"], "Selected Product — Branch Sales & Rating Breakdown", filters=br_flt))
    pages.append(_page_spec("ProductDetailDrillthrough", "Product Detail (Drill-Through)", v8, visibility="HiddenInViewMode", page_filters=dt_prod_flt))

    return pages


def _build_bookmarks(report_def_dir: Path) -> None:
    """Write native PBIR v2.0 bookmarks for Reset Filters buttons on all 6 main pages."""
    bm_dir = report_def_dir / "bookmarks"
    bm_dir.mkdir(parents=True, exist_ok=True)
    items = []
    for idx, (pid, disp, _nav) in enumerate(NAV_PAGES):
        bname = f"bm_reset_p{idx+1}"
        items.append({"name": bname})
        bm_obj = {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/bookmark/1.4.0/schema.json",
            "displayName": f"Reset {disp}",
            "name": bname,
            "options": {"targetVisualNames": [], "suppressDisplay": False, "suppressData": False, "suppressActiveSection": False},
            "explorationState": {
                "version": "1.3",
                "activeSection": pid,
                "sections": {pid: {"visualContainers": {}}},
            },
        }
        (bm_dir / f"{bname}.bookmark.json").write_text(json.dumps(bm_obj, indent=2), encoding="utf-8")

    meta = {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/bookmarksMetadata/1.0.0/schema.json",
        "items": items,
    }
    (bm_dir / "bookmarks.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")


def build_premium_pbir_report(report_dir: Path = Path(r"D:\FoodPulse\powerbi\FoodPulse.Report")) -> dict[str, Any]:
    """Rebuild `FoodPulse.Report` in native PBIR v2.0 with the premium enterprise redesign."""
    def_dir = report_dir / "definition"
    pages_dir = def_dir / "pages"
    res_dir = report_dir / "StaticResources" / "RegisteredResources"

    # Clean old page/bookmark definitions while preserving .pbi/ and .platform
    if pages_dir.exists():
        shutil.rmtree(pages_dir)
    if (def_dir / "bookmarks").exists():
        shutil.rmtree(def_dir / "bookmarks")
    pages_dir.mkdir(parents=True, exist_ok=True)
    res_dir.mkdir(parents=True, exist_ok=True)

    # 1. Theme JSON
    (res_dir / "FoodPulseTheme.json").write_text(json.dumps(_build_theme(), indent=2) + "\n", encoding="utf-8")

    # 2. definition.pbir (v4.0 -> PBIR v2.0)
    (report_dir / "definition.pbir").write_text(
        json.dumps({"version": "4.0", "datasetReference": {"byPath": {"path": "../FoodPulse.SemanticModel"}}}, indent=2) + "\n",
        encoding="utf-8",
    )

    # 3. definition/version.json
    (def_dir / "version.json").write_text(
        json.dumps(
            {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/versionMetadata/1.0.0/schema.json",
                "version": "2.0.0",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    # 4. definition/report.json
    report_json = {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/report/3.5.0/schema.json",
        "themeCollection": {
            "baseTheme": {
                "name": "CY24SU10",
                "reportVersionAtImport": {"visual": "1.8.95", "report": "2.0.95", "page": "1.3.95"},
                "type": "SharedResources",
            },
            "customTheme": {
                "name": "FoodPulseTheme.json",
                "reportVersionAtImport": {"visual": "1.8.95", "report": "2.0.95", "page": "1.3.95"},
                "type": "RegisteredResources",
            },
        },
        "resourcePackages": [
            {
                "name": "RegisteredResources",
                "type": "RegisteredResources",
                "items": [{"name": "FoodPulseTheme.json", "path": "FoodPulseTheme.json", "type": "BaseTheme"}],
            },
            {
                "name": "SharedResources",
                "type": "SharedResources",
                "items": [{"name": "CY24SU10", "path": "BaseThemes/CY24SU10.json", "type": "BaseTheme"}],
            },
        ],
        "settings": {
            "defaultDrillFilterOtherVisuals": True,
            "allowChangeFilterTypes": True,
            "useEnhancedTooltips": True,
        },
        "linguisticSchemaSyncVersion": 2,
    }
    (def_dir / "report.json").write_text(json.dumps(report_json, indent=2) + "\n", encoding="utf-8")

    # 5. All pages & visuals
    pages = _build_all_pages()
    page_order = []
    total_visuals = 0
    for pjson, visuals in pages:
        pname = pjson["name"]
        page_order.append(pname)
        pdir = pages_dir / pname
        vdir = pdir / "visuals"
        vdir.mkdir(parents=True, exist_ok=True)
        (pdir / "page.json").write_text(json.dumps(pjson, indent=2), encoding="utf-8")
        for vis in visuals:
            vd = vdir / vis["name"]
            vd.mkdir(parents=True, exist_ok=True)
            (vd / "visual.json").write_text(json.dumps(vis, indent=2), encoding="utf-8")
            total_visuals += 1

    # 6. definition/pages/pages.json
    pages_meta = {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json",
        "pageOrder": page_order,
        "activePageName": "ExecutiveOverview",
    }
    (pages_dir / "pages.json").write_text(json.dumps(pages_meta, indent=2) + "\n", encoding="utf-8")

    # 7. Bookmarks for Reset Filters buttons
    _build_bookmarks(def_dir)

    return {
        "report_dir": str(report_dir),
        "pages": page_order,
        "main_pages": 6,
        "drillthrough_pages": 2,
        "total_visuals": total_visuals,
        "bookmarks": 6,
    }


if __name__ == "__main__":
    summary = build_premium_pbir_report()
    print(json.dumps(summary, indent=2))
