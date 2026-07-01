# Drishti — Category Intelligence Dashboard
## Complete Feature & Calculation Reference

> This document is a full specification of the Drishti dashboard — layout, features, UI behaviour, and every calculation formula — intended as a reference for building the system from scratch.

---

## App Identity

- **Name:** Drishti (दृष्टि — Sanskrit for "vision/insight")
- **Tagline:** Category Intelligence
- **Logo:** The Devanagari letter **द** in an indigo rounded square
- **Theme:** Light mode by default, Dark mode toggle in top-right header
- **Primary colour:** Indigo (`#4f46e5`)
- **Top-right header info:** `session · {N} datasets · 🌙 Dark`

---

## Navigation Structure

Five tabs in a persistent top nav bar:

```
[ Upload ]  [ Overview ]  [ Single Dimension ]  [ Cross Dimension ]  [ Action Plan ]
```

The active tab has an indigo underline. Switching tabs never resets uploaded data — the combined DataFrame stays in memory for the session.

---

## Tab 1 — Upload

### Purpose
Entry point. User selects all CSV files at once; the app detects category and type from each filename automatically.

### UI Elements

**Header section:**
- Title: **"Upload your category data"**
- Subtitle: *"Export each Google Sheet tab as CSV, then drop them all in at once. Drishti detects the category and type from each filename and combines everything automatically — no Python, no manual merging."*

**Drop zone:**
- Large rounded card with dashed border
- Indigo down-arrow icon in centre
- Text: **"Drag & drop CSV files here"**
- Sub-text: *"Select all your tabs in one go — .csv only"*
- **"Browse files"** button (indigo, filled)
- File count indicator: green dot + **"9 files selected"** (updates live as files are added)

**Detection Preview Table** (appears after files are selected, before processing):

| Column | Description |
|---|---|
| FILENAME | The original filename |
| CATEGORY | Auto-detected category (Lehenga / Salwar / etc.) |
| TYPE | Orders or Spends |
| STATUS | ✓ Ready (green pill) or ⚠ Unknown (yellow) |
| × | Remove button per row |

Label top-right: **"Confirm before processing"**

**Analyse button** (appears below table): triggers processing → navigates to Overview.

### Filename Detection Logic

Detection is **case-insensitive keyword matching** on the filename:

**Category keywords:**
- `lehenga` → Lehenga
- `salwar` → Salwar
- `islamic` → Islamic
- `kids` → Kids
- `men` → Men
- `saree` → Saree
- `kurti` → Kurti
- `jewellery` → Jewellery

**Type keywords:**
- filename contains `overall` OR `order` → type = **Orders**
- filename contains `spend` → type = **Spends**

**Examples:**
```
Overall_Lehenga_Data.csv   → Lehenga, Orders
Lehenga_Spends_Data.csv    → Lehenga, Spends
Overall_Saree_Data.csv     → Saree, Orders
Saree_Spends_Data.csv      → Saree, Spends
```

If neither type keyword matches → STATUS = ⚠ Unknown → user manually assigns category + type via dropdown in that row.

### Orders CSV — Required Columns

| Column | Notes |
|---|---|
| `order_date` | Any standard date format — parsed with `pd.to_datetime(errors='coerce')` |
| `revenue` | Numeric. Coerced, NaN → 0 |
| `payout` | Numeric. Coerced, NaN → 0. margin = revenue − payout |
| `sell_count` | Numeric. Units sold |
| `country` | String. Blank/null → "Unknown" |
| `vendor_name` | String. Blank/null → "Unknown" |
| `subcategory` | String. Blank/null → "Unknown" |
| `app_source` | String. iOS / Android / Web etc. Blank/null → "Unknown" |
| `utm_source` | String. Canonicalized (see UTM rules below) |

Column names are **normalized before use**: stripped, lowercased, spaces → underscores. So `"Order Date"`, `"order date"`, `"ORDER_DATE"` all work.

### Spends CSV — Required Columns

| Column | Notes |
|---|---|
| `order_date` | Date |
| `total_spends` | Total ad spend for that day |
| `google_spend` | Google Ads spend (optional — defaults to 0 if missing) |
| `fb_spend` | Facebook Ads spend (optional — defaults to 0 if missing) |

Spends CSV is **optional**. If not uploaded: ROAS and spend KPIs show N/A.

### Post-Upload Processing

After the user confirms detection and clicks Analyse:

1. **Add `category` column** to each orders file based on detected category
2. **Stack all orders files** vertically → single combined orders DataFrame
3. **Stack all spends files** and aggregate: group by `order_date` (+ `category` if present), sum all numeric spend columns
4. **Compute `margin`**: `margin = revenue − payout`
5. **Compute `asp`**: `asp = revenue / sell_count` (0 if sell_count = 0)
6. **Canonicalize UTM sources** (see UTM rules)
7. **Replace invalid dimension values** with "Unknown":
   - Invalid values set: `{"", "nan", "none", "null", "n/a", "na", "nat", "0"}`
   - Applied to: country, vendor_name, subcategory, utm_source, app_source

### UTM Canonicalization Rules

```
"Facebook", "facebook", "fb", "facebook ads", "fb ads" → "facebook"
"google", "google ads", "adwords"                       → "google"
"bing"                                                  → "bing"
"yahoo"                                                 → "yahoo"
"direct"                                                → "direct"
"inapp", "in_app"                                       → "inapp"
"cart"                                                  → "cart"
"wallet_mailer"                                         → "wallet_mailer"
"order_mailer"                                          → "order_mailer"
```

Any value not in the map is kept as-is (lowercased + stripped).

---

## Global Controls (persistent across Overview, Single Dimension, Cross Dimension)

### Date Window Selector

5 options — appears as a pill-tab selector:

| Label | Logic |
|---|---|
| Yesterday | Last 1 day in the data |
| Last 7 Days | Last 7 days in the data |
| Last 15 Days | Last 15 days in the data |
| Last 30 Days | Last 30 days in the data |
| WoW (7-day) | This week vs last week |

**CY (Current Year) window:** The N most recent days in the dataset.
**PY (Prior Year) window:** The same N days exactly 365 days earlier.

### Category Filter

Dropdown: **All** + each category that was actually uploaded (only shows categories present in data). Filters every section on every page globally.

---

## Tab 2 — Overview

### KPI Cards (6 cards, 3 per row)

Each card shows:
- **Metric name** (top label)
- **CY value** (large, bold)
- **Growth % badge** — green background if ≥ 0%, red background if < 0%
- **PY value** (smaller, below)

| Card | CY Metric | Growth Formula |
|---|---|---|
| Revenue | Sum of `revenue` in CY window | `((cy_rev − py_rev) / py_rev) × 100` |
| Orders | Sum of `sell_count` in CY window | `((cy_orders − py_orders) / py_orders) × 100` |
| Margin | Sum of `margin` in CY window | `((cy_margin − py_margin) / py_margin) × 100` |
| ASP | `cy_revenue / cy_sell_count` | `((cy_asp − py_asp) / py_asp) × 100` |
| Total Spends | Sum of `total_spends` in CY window | `((cy_spend − py_spend) / py_spend) × 100` |
| ROAS | `cy_revenue / cy_spend` | `((cy_roas − py_roas) / py_roas) × 100` |

**Growth % edge cases:**
- If PY = 0: returns `None` → displayed as "N/A"
- All growth values rounded to 1 decimal place
- ROAS = 0 if cy_spend = 0

### Category Health Strip

Horizontal row of cards — **one per uploaded category** — between the KPI cards and the charts.

Each category card shows:
- Category name (e.g., "Lehenga")
- CY revenue for that category in the selected window
- Growth % (colored: green if up, red if down, grey if flat/N/A)
- Status pill: **▲ Growing** (green) / **▼ Dropping** (red) / **→ Flat** (grey)

**Status thresholds:**
- Growth > 0% → Growing
- Growth < 0% → Dropping
- Growth = 0% or N/A → Flat

**Summary line below strip:** `"X categories growing · Y dropping · Z flat"`

Health strip always shows **all categories** regardless of the category filter selector.

### Charts (6 charts in a 2-column grid)

| Chart | Type | Data |
|---|---|---|
| Revenue Trend | Line chart | Daily revenue CY vs PY overlay — two lines, same date axis |
| Margin Trend | Line chart | Daily margin CY vs PY overlay |
| Country Revenue | Horizontal bar | Top 10 countries by CY revenue in window |
| Vendor Revenue | Horizontal bar | Top 10 vendors by CY revenue in window |
| App Source | Bar chart | Revenue by app_source |
| UTM Source | Bar chart | Revenue by utm_source |

Chart theme: dark background (`rgba(0,0,0,0)`), white text, Plotly dark template.

### AI Overview Card

Full-width card at bottom of Overview:
- Generated by LLM (SambaNova / Meta-Llama-3.3-70B-Instruct)
- 3–4 bullet points covering: biggest winner this period, biggest risk, top recommendation
- Shows a loading spinner while generating
- Scoped to the selected window + category

---

## Tab 3 — Single Dimension

One tab covers **all five dimension analyses** via a sub-tab selector within the page:

```
[ Country ]  [ Vendor ]  [ Subcategory ]  [ App Source ]  [ UTM Source ]
```

Each sub-tab has identical structure — only the grouping column changes.

### Summary Bar (top of each dimension)

One line: `"{N} {dimension}s active · {X}% growing · {Y}% dropping"`

### Main Dimension Table

Sortable by any column header click. Full-width.

| Column | Value | Notes |
|---|---|---|
| Dimension value | e.g. "India", "Anantesh", "Bridal" | |
| Revenue CY | Sum revenue in CY window | Formatted as ₹ with commas |
| Revenue PY | Sum revenue in PY window | |
| Growth % | `pct_change(cy_rev, py_rev)` | Colored text: green ≥0%, red <0% |
| Orders | Sum `sell_count` CY | |
| Margin % | `(margin_cy / revenue_cy) × 100` | Rounded to 1 decimal |
| ASP | `revenue_cy / sell_count_cy` | |
| Status | Performance badge | See badge logic below |

**Performance Badge Logic:**

```python
def classify_performance(growth_pct):
    if growth_pct is None or math.isnan(growth_pct):  # PY = 0
        return "new"           # ✦ New  — indigo pill
    if growth_pct > 10:
        return "top_performer" # Top Performer — gold pill
    if growth_pct > 5:
        return "stable"        # Stable — green pill
    if growth_pct >= 0:
        return "underperforming" # Underperforming — amber pill
    return "worst_performing"  # Worst Performing — red pill
```

**Badge colours:**
- `top_performer` → gold background `rgba(234,179,8,0.15)`, gold text `#ca8a04`
- `stable` → green background `rgba(34,197,94,0.15)`, green text `#16a34a`
- `underperforming` → amber background `rgba(245,158,11,0.15)`, amber text `#d97706`
- `worst_performing` → red background `rgba(239,68,68,0.15)`, red text `#dc2626`
- `new` → indigo background `rgba(99,102,241,0.15)`, indigo text `#818cf8`, label: "✦ New"

**Row count:** Shows top 50 rows by default (sorted by revenue_cy descending). Searchable via a text filter box above the table.

### Drilldown Panel

Clicking any row expands an inline panel below that row (accordion style):

**Contents:**
1. **4 metric chips** — Revenue CY, Revenue PY, Growth %, Margin %
2. **Vendor split** (if not on Vendor tab): top 5 vendors within that dimension value, bar chart
3. **Country split** (if not on Country tab): top 5 countries, bar chart
4. **AI Insight card:**
   - **What's happening:** 3 bullet points
   - **Root cause:** 3 bullet points
   - **Recommendations:** 3 bullet points
   - Generated in real-time by LLM (~3–5 seconds), shows spinner

### AI Narrative Card (bottom of each dimension sub-tab)

Full-width card. LLM-generated paragraph covering top 3 insights for that dimension in the selected window + category.

---

## Tab 4 — Cross Dimension

Analyses **two dimensions simultaneously** to find which combinations are working.

### Sub-tab Selector (6 combinations)

```
[ Country × Vendor ]  [ Country × Subcategory ]  [ Country × App Source ]
[ Country × UTM ]     [ Vendor × Subcategory ]    [ App × UTM ]
```

### Filter Row (above table, per combination)

Two dropdowns + reset:
```
[ All Countries ▼ ]  [ All Vendors ▼ ]  [ Reset ]  "Showing 47 of 312 combinations"
```

- Dropdown 1: lists all unique values of Dim1 in the data
- Dropdown 2: lists all unique values of Dim2 in the data
- **AND logic**: selecting India + Anantesh shows only that exact pair
- **Reset button**: restores all rows, clears both dropdowns
- Row count label updates live: `"Showing {filtered} of {total} combinations"`

### Cross Dimension Table

| Column | Value |
|---|---|
| Dim 1 value | e.g. "India" |
| Dim 2 value | e.g. "Anantesh" |
| Revenue CY | Sum revenue for this pair in CY window |
| Revenue PY | Sum revenue for this pair in PY window |
| Growth % | `pct_change(cy_rev, py_rev)` — colored |
| Units | Sum `sell_count` CY for this pair |
| Margin % | `(margin_cy / revenue_cy) × 100` |
| Status | Same 5-badge system as Single Dimension |

Rows with PY Revenue = ₹0 (brand-new combinations with no history) get the **✦ New** indigo badge — NOT "Worst Performing".

**Row count:** Up to 10,000 combinations shown (effectively all). Filtered by dropdowns.

### Cross Dimension Drilldown

Click any row → inline panel with:
1. **6 metric chips**: Revenue CY, Revenue PY, Growth %, Units, Margin %, Status badge
2. **AI insight card** (real-time LLM):
   - **What's happening**: 3 bullets
   - **Root cause**: 3 bullets
   - **Recommendations**: 3 bullets
3. Loading spinner during generation

### AI Narrative Card (per combination tab)

LLM-generated paragraph covering top 3 insights for that dimension pair.

---

## Tab 5 — Action Plan

### Category Selector (specific to this tab)

Dropdown: All / Lehenga / Salwar / etc. — AI generates a plan specific to the selected category.

### Priority Actions Section

5–8 action cards, each containing:

| Element | Description |
|---|---|
| Priority badge | **P1** (red) / **P2** (amber) / **P3** (green) |
| Action title | Short imperative phrase (e.g. "Scale India × Anantesh investment") |
| Why | Data reasoning — which numbers triggered this action |
| Expected impact | Qualitative or quantitative expected outcome |
| Dimension tag | Which dimension this applies to (Country / Vendor / etc.) |

### Dimension Recommendations (collapsible)

One collapsible section per dimension. Expand to see top 3 AI recommendations for that dimension.

### Watch Out Section

2–3 flagged risks or anomalies:
- e.g. "Germany revenue dropped 44% in the last 7 days"
- e.g. "Facebook ROAS below 1.0 for 3 consecutive weeks"

---

## Calculation Formulas — Complete Reference

### Core Computed Columns (computed on upload, stored on orders DataFrame)

```python
margin      = revenue - payout
asp         = revenue / sell_count   # 0 if sell_count == 0
margin_pct  = (margin / revenue) * 100  # 0 if revenue == 0
```

### Window Slicing

```python
# For a window of N days:
cy_end   = max(order_date) in dataset
cy_start = cy_end - timedelta(days=N-1)

py_end   = cy_end - timedelta(days=365)
py_start = cy_start - timedelta(days=365)

cy_df = df[(df.order_date >= cy_start) & (df.order_date <= cy_end)]
py_df = df[(df.order_date >= py_start) & (df.order_date <= py_end)]
```

### KPI Aggregation (per window)

```python
cy_revenue    = cy_df["revenue"].sum()
cy_orders     = cy_df["sell_count"].sum()
cy_margin     = cy_df["margin"].sum()
cy_asp        = cy_revenue / cy_orders        # 0 if orders = 0
cy_margin_pct = (cy_margin / cy_revenue)*100  # 0 if revenue = 0

cy_spend = spends_df[(date >= cy_start) & (date <= cy_end)]["total_spends"].sum()
cy_roas  = cy_revenue / cy_spend              # 0 if spend = 0
```

### Growth % (pct_change)

```python
def pct_change(cy, py):
    if py == 0:
        return None          # → displayed as N/A, classified as "new"
    return round(((cy - py) / py) * 100, 1)
```

### Dimension Analysis (per dimension column, per window)

```python
# Group CY
cy_grouped = cy_df.groupby(dimension).agg(
    revenue_cy   = ("revenue", "sum"),
    sell_count_cy= ("sell_count", "sum"),
    margin_cy    = ("margin", "sum")
)

# Group PY
py_grouped = py_df.groupby(dimension).agg(
    revenue_py   = ("revenue", "sum"),
    sell_count_py= ("sell_count", "sum"),
    margin_py    = ("margin", "sum")
)

# Merge — outer join to catch new entries (py = 0)
merged = cy_grouped.merge(py_grouped, on=dimension, how="outer").fillna(0)

merged["growth_pct"]  = pct_change(merged["revenue_cy"], merged["revenue_py"])
merged["margin_pct"]  = (merged["margin_cy"] / merged["revenue_cy"]) * 100
merged["asp"]         = merged["revenue_cy"] / merged["sell_count_cy"]
merged["performance"] = merged["growth_pct"].apply(classify_performance)

# Sort by revenue_cy descending, return top 50
```

### Cross Dimension Analysis

Same as Dimension Analysis but grouped by `[dim1, dim2]` pair:

```python
cy_grouped = cy_df.groupby([dim1, dim2]).agg(...)
py_grouped = py_df.groupby([dim1, dim2]).agg(...)
merged = cy_grouped.merge(py_grouped, on=[dim1, dim2], how="left").fillna(0)
# ... same growth/margin/performance computation
# top_n = 10000 (effectively all pairs)
```

### Margin % on merged rows

```python
margin_pct = (margin_cy / revenue_cy) * 100  if revenue_cy > 0  else 0
```

### ROAS (in Overview KPI)

```python
roas_cy = revenue_cy / cy_spend  if cy_spend > 0  else 0
roas_py = revenue_py / py_spend  if py_spend > 0  else 0
```

---

## AI Integration

### Provider
SambaNova API — model: `Meta-Llama-3.3-70B-Instruct`

### API Key Rotation
5 keys (`SAMBA_API_KEY_1` through `SAMBA_API_KEY_5`). On HTTP 429 (rate limit), rotate to the next key automatically.

### AI Call Types

| Call | When triggered | Output |
|---|---|---|
| Overview AI | After upload or on tab switch to Overview | 3–4 bullet summary |
| Dimension AI | When a dimension sub-tab loads | Narrative paragraph |
| Drilldown AI (single) | On row click in Single Dimension | insights[], root_cause[], recommendations[] |
| Drilldown AI (cross) | On row click in Cross Dimension | insights[], root_cause[], recommendations[] |
| Action Plan AI | On Action Plan tab load | priority_actions[], watch_out[] |

### Fallback Behaviour
If AI call fails (network error, all keys exhausted): show static fallback text, never error out the whole page.

---

## Data Flow Summary

```
[User selects CSVs]
        ↓
[upload_service: detect category+type from filename]
        ↓
[processor_service: normalize columns, parse dates, compute margin/asp, canonicalize UTM]
        ↓
[Combined orders DataFrame + combined spends DataFrame held in session memory]
        ↓
[window_service: slice CY and PY windows on demand]
        ↓
[analytics_service: aggregate KPIs]
[dimension_service: group by dimension, compute growth/margin/performance]
[cross_dimension_service: group by dim1×dim2 pair]
        ↓
[API endpoint returns JSON]
        ↓
[Frontend JS renders tables, charts, badges]
        ↓
[On row click: ai_service makes real-time LLM call]
```

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | FastAPI + Uvicorn |
| Frontend | Vanilla HTML + CSS + JavaScript (no framework) |
| Charts | Plotly.js |
| Data processing | Python — pandas, numpy |
| AI | SambaNova API (Meta-Llama-3.3-70B-Instruct) |
| Deployment | Render / Railway (no persistent disk needed) |

---

## File & Folder Structure (for new build)

```
drishti/
├── app/
│   ├── main.py                      ← FastAPI routes
│   ├── config.py                    ← Settings (SambaNova keys only)
│   ├── templates/
│   │   └── dashboard.html           ← Single-page app, 5 tabs
│   ├── static/
│   │   ├── css/dashboard.css
│   │   └── js/dashboard.js
│   └── services/
│       ├── upload_service.py        ← CSV reading + filename detection
│       ├── session_service.py       ← In-memory DataFrame storage
│       ├── processor_service.py     ← Column normalization, margin, UTM
│       ├── window_service.py        ← CY/PY window slicing
│       ├── analytics_service.py     ← KPI aggregation, pct_change, classify
│       ├── dimension_service.py     ← Per-dimension analysis
│       ├── cross_dimension_service.py ← Cross-dim pair analysis
│       ├── drilldown_service.py     ← Drilldown breakdown
│       ├── chart_service.py         ← Chart data generation
│       ├── insight_service.py       ← Rule-based insights
│       ├── action_service.py        ← Rule-based actions fallback
│       └── ai_service.py            ← LLM calls with key rotation
├── requirements.txt
└── .env                             ← SambaNova keys only
```

---

## Environment Variables

```
SAMBA_API_KEY_1=...
SAMBA_API_KEY_2=...
SAMBA_API_KEY_3=...
SAMBA_API_KEY_4=...
SAMBA_API_KEY_5=...
SAMBA_MODEL=Meta-Llama-3.3-70B-Instruct
SAMBA_URL=https://api.sambanova.ai/v1/chat/completions
```

No Google credentials. No database. No persistent disk.

---

## CSS Design Tokens

```css
/* Primary */
--indigo-600: #4f46e5;
--indigo-500: #6366f1;
--indigo-100: rgba(99,102,241,0.15);

/* Status colours */
--gold:   #ca8a04;  /* top performer */
--green:  #16a34a;  /* stable */
--amber:  #d97706;  /* underperforming */
--red:    #dc2626;  /* worst performing */
--indigo: #818cf8;  /* new */

/* Growth text */
--growth-positive: #16a34a;  /* green */
--growth-negative: #dc2626;  /* red */

/* Card backgrounds */
--card-bg: #ffffff (light) / #1e293b (dark)
--page-bg: #f8fafc (light) / #0f172a (dark)
```

---

## Build Order

1. **Upload service + CSV processing** — foundation everything else rests on
2. **Session service** — in-memory DataFrame storage
3. **Window service** — CY/PY slicing
4. **Analytics service** — KPIs, pct_change, classify_performance
5. **Overview tab** — KPI cards + health strip (validates the whole pipeline)
6. **Dimension service + Single Dimension tab** — table + badges + drilldown
7. **Cross dimension service + Cross Dimension tab** — pair analysis + filters
8. **Action Plan tab** — AI-generated actions
9. **AI service** — overview/dimension/drilldown/action LLM calls
10. **Polish** — dark mode, responsive layout, loading states, error handling
11. **Deploy to Render**
