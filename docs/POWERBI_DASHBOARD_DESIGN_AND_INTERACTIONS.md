# FoodPulse — Enterprise Dashboard Design System & Interactions Guide

## 1. Visual Design System (`FoodPulseTheme.json`)

| Design Element | Specification | Rationale |
|---|---|---|
| **Canvas Dimensions** | `1440 × 810` (16:9 widescreen, `FitToPage`) | Provides clean breathing room for the `208px` sidebar plus 5–8 KPI cards and multi-chart grids without overlapping labels |
| **Navigation Sidebar** | `208px` Deep Navy (`#0F1E3A`) persistent left panel | Unified enterprise shell across all 6 main pages with `FP FoodPulse` brand mark, white rounded active pill (`#FFFFFF`), 6 interactive `PageNavigation` links, and dataset context footer |
| **Report Canvas** | Light Blue-Grey (`#EEF2F7`) | High contrast behind crisp white containers without visual glare |
| **Visual Containers** | `#FFFFFF` fill, `10px` corner radius, `#DDE5EF` hairline border, soft outer drop shadow (`92%` transparency) | Clean enterprise card hierarchy and consistent alignment |
| **Typography** | `Segoe UI` / `Segoe UI Semibold` / `Segoe UI Bold` | Page titles `16pt` bold Navy; KPI values `15–19pt` bold Navy; KPI labels `9pt` muted `#5B6B82`; chart titles `10pt` semibold Navy |

### Semantic Color Palette
- **Navy (`#0F1E3A`):** Navigation shell, primary text, waterfall Total bar
- **Teal (`#0D9488`):** Revenue & positive financial metrics (`Net Merchandise Revenue`, `Net Operating Revenue`, `Paid Payment Amount`, waterfall increases)
- **Blue (`#2563EB`):** Orders & operational volume (`Completed Orders`, `Units Sold`, `Payment Transactions`, `AOV`)
- **Purple (`#7C3AED`):** Product/category sales & review ratings (`Product Line Subtotal`, `Average Review Rating`)
- **Orange (`#EA580C`):** Discounts & coupon costs (`Item Discounts`, `Coupon Discounts`, waterfall deductions)
- **Red (`#DC2626`):** Exceptions, refunds & data-quality floor alerts (`Refunded Payment Amount`, `Low-Star Reviews (1–2★)`)
- **Slate Grey (`#64748B`):** Muted labels, VAT reference, neutral context

---

## 2. Page-by-Page Architecture (6 Main Pages + 2 Hidden Drill-Through Pages)

| # | Page Name | Slicers | KPI Cards | Core Analytical Visuals & Governance |
|---:|---|---|---|---|
| **1** | **Executive Overview** | Month, Branch, Order Channel, Order Status + `↺ Reset` | Completed Orders (`999,950`), Net Merchandise Rev, Net Operating Rev, Gross Customer Billed, Avg Order Value (`৳1,062.54`), Avg Rating (`4.3334`) | Amber **Partial-Month Notice** (Jan & Jun = 21d), Monthly Revenue column, Branch Revenue bar, Channel donut, All-1M Order Status table, Branch Performance Summary table |
| **2** | **Sales & Revenue Analytics** | Month, Branch, Order Channel + `↺ Reset` | Gross Item Value, Item Discounts, Coupon Discounts, Net Merchandise Rev, Delivery Fees, Net Operating Rev, Stored VAT (5%), Gross Customer Billed | Daily Net Merch Area trend (162d), Monthly Revenue column, **5-Step Financial Waterfall** (`Gross Item Value` → `Gross Customer Billed`), Daily Order Volume line, Branch Revenue vs Delivery Fees, AOV by Branch, Channel Revenue donut, Monthly Pipeline + Guarded MoM table |
| **3** | **Product & Category Analytics** | Category, Product, Branch, Month + `↺ Reset` | Total Units Sold (`4,995,130`), Gross Item Value, Item Discounts, Net Item Sales (Line Subtotal), Active Products (`20`), Menu Categories (`5`) | Top Products by Line Subtotal (Purple), Top Products by Units Sold (Blue), Category Revenue donut, Category Units bar, Product Item Discounts (Orange), Avg Realized Selling Price (Teal), Ranked 20-Product Contribution Matrix |
| **4** | **Branch Performance** | Month, Order Channel, Order Status + `↺ Reset` | Completed Orders (`999,950`), Net Merchandise Rev, Net Operating Rev, Avg Order Value (`৳1,062.54`), Avg Rating (`4.3334`) | Revenue by Branch, Orders by Branch, Branch Contribution donut, AOV by Branch, Order Channel Mix stacked bar (`barChart`), Avg Rating by Branch, Executive Branch Scorecard (zero multi-fact fan-out) |
| **5** | **Payment & Coupon Analytics** | Month, Payment Method, Coupon, Order Channel + `↺ Reset` | Total Payment Amount, Paid Payment Amount, Pending Payment Amount, Refunded Payment Amount, Completed Coupon Discounts | Paid Volume by Method, Txn Count by Method, Payment Status donut, Coupon Usage (actual redemptions), Coupon Discount Cost, **`FREEDEL` by Order Channel** (`delivery` vs `dine_in`), Paid/Pending/Refunded & Coupon Governance tables |
| **6** | **Customer Feedback** | Branch, Category, Product, Completed Only + `↺ Reset` | Completed Reviews (`748,710`), Avg Rating (`4.3334`), 5★ (`374,273`), 4★ (`249,782`), **1–2★ Floor (`0`)** | Amber **Data Integrity Disclosure** (3–5★ simulated floor; does NOT prove perfect satisfaction), Rating Distribution column, Avg Rating by Branch, Monthly Review Count, Review Volume by Product, Stacked Rating Mix by Product (`barChart`), Branch × Rating Scorecard |
| **7** | **Branch Detail** *(Hidden Drill-Through)* | Drill-through on `dim_branch[branch_name]` + `← Back` | 6 Branch KPIs | Monthly Branch Revenue, Branch Top Products, Complete Branch Menu Performance table |
| **8** | **Product Detail** *(Hidden Drill-Through)* | Drill-through on `dim_product[product_name]` + `← Back` | 6 Product KPIs | Monthly Product Net Item Sales, Branch Sales Breakdown, Branch Sales & Rating table |

---

## 3. Filters, Bookmarks, Tooltips & Interaction Rules

1. **Page-Scoped Slicers:** Slicers are intentionally NOT synced across pages by default so exploring a single branch or channel on one page does not silently contaminate another page when navigating via the sidebar.
2. **Reset Filters Bookmarks (`bm_reset_p1`..`bm_reset_p6`):** Every main page includes a top-right `↺ Reset` action button wired to a dedicated PBIR v2.0 bookmark that clears all slicers and active chart highlights on that page.
3. **Rich Multi-Component Tooltips:** Hovering over any revenue, branch, or monthly bar displays all 8 financial components (`Gross Item Value`, `Item Discounts`, `Order Subtotal`, `Coupon Discounts`, `Net Merchandise Revenue`, `Delivery Fees`, `VAT`, `Gross Customer Billed`).
4. **Drill-Through:** Right-clicking any branch on Page 1 or Page 4 opens `BranchDetailDrillthrough`; right-clicking any product on Page 3 or Page 6 opens `ProductDetailDrillthrough`. Both hidden pages feature a `← Back` action button.
5. **Sentinel Exclusion Filters:** Visual-level filters cleanly hide `-1` sentinel rows (`dim_branch[is_unknown_sentinel] = false`, `dim_coupon[is_unknown_sentinel] = false`) on slicers and operational charts while preserving `-1` in the warehouse for referential safety (W-02).
6. **Star-Schema Filter Propagation Rule:** Conformed dimensions (`dim_date`, `dim_branch`, `dim_product`, `dim_category`) cross-filter all connected fact tables simultaneously. Degenerate `fact_order[order_type]` filters `fact_order` measures only (preventing fact-to-fact fan-out).
