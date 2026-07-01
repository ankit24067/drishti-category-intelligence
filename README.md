# reco — Mirraw AI Analytics Dashboard

Internal analytics dashboard for Mirraw's ethnic wear business. Pulls live data from Google Sheets, caches it to disk, and serves a single-page dashboard with KPI cards, dimension tables, cross-dimension analysis, AI-generated insights, and a prioritized weekly action plan.

---

## What It Does

- Connects to a Google Sheet containing orders + spends data across 8 categories (Lehenga, Salwar, Islamic, Kids, Men, Saree, Kurti, Jewellery)
- Processes and caches all data to disk JSON files once per day (scheduled at 8 AM IST)
- Serves a dark-themed dashboard at `http://localhost:8002`
- Lets users filter by category and date window, drill into any dimension value, and get AI-generated analysis for any row
- Generates a rule-based weekly Action Plan for Marketing and Category teams with specific numbers and priority levels

---

## Running the Project

```bash
# 1. Activate virtual environment
venv\Scripts\activate          # Windows

# 2. Start the server
uvicorn app.main:app --reload --port 8002

# 3. Populate the cache (required on first run or after data changes)
# Visit in browser:
http://localhost:8002/api/cache/refresh

# 4. Generate AI insights (optional, run after cache refresh)
http://localhost:8002/api/ai/refresh

# 5. Open the dashboard
http://localhost:8002
```

---

## Environment Variables (`.env`)

```
GOOGLE_SHEET_ID=...
GOOGLE_OAUTH_CREDS_PATH=credentials/credentials.json

SAMBA_API_KEY_1=...
SAMBA_API_KEY_2=...
SAMBA_API_KEY_3=...
SAMBA_API_KEY_4=...
SAMBA_API_KEY_5=...
SAMBA_MODEL=Meta-Llama-3.3-70B-Instruct
SAMBA_URL=https://api.sambanova.ai/v1/chat/completions

CACHE_DIR=data
REFRESH_HOUR=8
REFRESH_MINUTE=0
```

---

## Google Sheets Structure

The sheet has **16 tabs** — 2 per category (orders + spends):

| Category | Orders Tab | Spends Tab |
|---|---|---|
| Lehenga | Overall_Lehenga_Data | Lehenga_Spends_Data |
| Salwar | Overall_Salwar_Data | Salwar_Spends_Data |
| Islamic | Overall_Islamic_Data | Islamic_Spends_Data |
| Kids | Overall_Kids_Data | Kids_Spends_Data |
| Men | Overall_Men_Data | Men_Spends_Data |
| Saree | Overall_Saree_Data | Saree_Spends_Data |
| Kurti | Overall_Kurti_Data | Kurti_Spends_Data |
| Jewellery | Overall_Jewellery_Data | Jewellery_Spends_Data |

### Orders Tab Columns
`order_date`, `revenue`, `payout`, `sell_count`, `country`, `vendor_name`, `subcategory`, `app_source`, `utm_source`

### Spends Tab Columns
`order_date`, `total_spends`, `google_spend`, `fb_spend`

---

## Authentication (Google OAuth)

Uses OAuth 2.0 with a `credentials.json` file (downloaded from Google Cloud Console). On first run, it prints an auth URL to the terminal, you paste it in a browser, log in, then paste the redirect URL back into the terminal. The token is saved to `credentials/token.pickle` and auto-refreshed from then on.

`OAUTHLIB_INSECURE_TRANSPORT=1` is set in `config.py` to allow HTTP in development.

---

## Project Structure

```
reco/
├── app/
│   ├── main.py                        ← FastAPI app, all routes
│   ├── config.py                      ← Settings from .env
│   ├── templates/
│   │   └── dashboard.html             ← Single-page dashboard (HTML + inline JS)
│   ├── static/
│   │   ├── css/dashboard.css          ← Dark theme styles
│   │   ├── js/dashboard.js            ← All frontend JavaScript
│   │   └── favicon.ico
│   ├── services/
│   │   ├── google_sheets_service.py   ← OAuth + data fetching from all 16 tabs
│   │   ├── cache_service.py           ← Disk cache management, in-memory DFs
│   │   ├── scheduler_service.py       ← APScheduler daily 8 AM refresh
│   │   ├── processor_service.py       ← Column normalization, margin, UTM cleaning
│   │   ├── analytics_service.py       ← KPI aggregation, pct_change, classify
│   │   ├── window_service.py          ← CY/PY window slicing
│   │   ├── dimension_service.py       ← Per-dimension analysis (top 50)
│   │   ├── cross_dimension_service.py ← Cross-dim pair analysis + classification
│   │   ├── drilldown_service.py       ← Row drilldown breakdown
│   │   ├── insight_service.py         ← Rule-based insight generation
│   │   ├── chart_service.py           ← Plotly chart data generation
│   │   ├── action_service.py          ← Rule-based weekly action plan
│   │   └── ai_service.py              ← SambaNova LLM calls with key rotation
│   └── utils/
│       ├── json_encoder.py            ← numpy type conversion for JSON serialization
│       └── constants.py               ← CATEGORY_TABS, WINDOWS, UTM_CANONICAL, etc.
├── data/                              ← Disk cache (JSON files, gitignored)
├── cache/
│   └── ai/                           ← AI-generated insight JSON files
├── credentials/
│   ├── credentials.json              ← Google OAuth app credentials (gitignored)
│   └── token.pickle                  ← OAuth token (auto-generated, gitignored)
├── venv/
├── .env
├── requirements.txt
├── CLAUDE.md
└── PLAN.md
```

---

## Data Flow

```
Google Sheets (16 tabs)
        ↓  [/api/cache/refresh or 8 AM scheduler]
GoogleSheetsService.fetch_all_categories()
        ↓
DataProcessorService.process_all()
   — normalize column names (strip, lowercase, spaces→underscores)
   — parse order_date
   — coerce revenue/payout/sell_count to numeric
   — compute margin = revenue − payout
   — compute asp = revenue / sell_count
   — canonicalize utm_source values
   — replace blank/null dimension values with "Unknown"
        ↓
CacheService.refresh_cache()
   — stores combined orders + spends in class-level memory (_orders, _spends)
   — stores per-category DFs in _orders_by_cat, _spends_by_cat
   — writes 14 JSON cache files to data/ folder
        ↓
API endpoints read from JSON cache (fast, no recomputation)
   — category="all" → read JSON file
   — category="lehenga" → compute on-demand from in-memory DFs
```

---

## Cache Files (data/ folder)

| File | Contents |
|---|---|
| `summary.json` | Overall KPIs for all 5 windows |
| `country.json` | Country dimension analysis for all 5 windows |
| `vendor.json` | Vendor dimension analysis for all 5 windows |
| `subcategory.json` | Subcategory dimension analysis for all 5 windows |
| `app_source.json` | App source dimension analysis for all 5 windows |
| `utm_source.json` | UTM source dimension analysis for all 5 windows |
| `insights.json` | Rule-based insight text for all 5 windows |
| `charts.json` | Plotly chart data for all 5 windows × 6 chart types |
| `category_snapshot.json` | Per-category CY/PY revenue + growth for all windows |
| `cross_country_vendor.json` | Country × Vendor pairs for all 5 windows |
| `cross_country_subcategory.json` | Country × Subcategory pairs |
| `cross_country_app.json` | Country × App Source pairs |
| `cross_country_utm.json` | Country × UTM Source pairs |
| `cross_vendor_subcategory.json` | Vendor × Subcategory pairs |
| `cross_app_utm.json` | App Source × UTM Source pairs |

AI insight files are stored separately in `cache/ai/` keyed by `{level}_{category}.json`.

---

## Date Windows

5 windows supported across all endpoints:

| Key | Logic |
|---|---|
| `yesterday` | Last 1 day in the data vs same day 365 days ago |
| `last_7_days` | Last 7 days vs same 7 days 365 days ago |
| `last_15_days` | Last 15 days vs same period 365 days ago |
| `last_30_days` | Last 30 days vs same period 365 days ago |
| `wow_7_days` | Last 7 days vs the 7 days before that (week-over-week) |

CY = current year window. PY = same window shifted back 365 days.

---

## Calculation Formulas

### Derived Columns (computed on upload)
```
margin     = revenue - payout
asp        = revenue / sell_count     (0 if sell_count == 0)
margin_pct = (margin / revenue) * 100 (0 if revenue == 0)
```

### KPI Aggregation (per window)
```
revenue_cy  = SUM(revenue)     over CY window
orders_cy   = SUM(sell_count)  over CY window
margin_cy   = SUM(margin)      over CY window
asp_cy      = revenue_cy / orders_cy
spend_cy    = SUM(total_spends) from spends table over CY date range
roas_cy     = revenue_cy / spend_cy  (0 if spend == 0)
```

### Growth % (pct_change)
```
pct_change(cy, py):
    if py == 0: return None  → displayed as N/A
    return round(((cy - py) / py) * 100, 1)
```

### Performance Classification
```
classify_performance(growth_pct):
    if growth is None or NaN:  return "new"            # PY = 0, no history
    if growth > 10:            return "top_performer"
    if growth > 5:             return "stable"
    if growth >= 0:            return "underperforming"
    return "worst_performing"
```

### Dimension Analysis (per grouping column)
```
1. Group CY orders by dimension → revenue_cy, sell_count_cy, margin_cy
2. Group PY orders by dimension → revenue_py, sell_count_py, margin_py
3. Outer join (catches new entries where py = 0) → fillna(0)
4. Compute growth_pct, margin_pct, asp, performance for each row
5. Sort by revenue_cy descending → return top 50
```

### Cross-Dimension Analysis
Same as single dimension but grouped by `[dim1, dim2]` pair. Uses left join (only CY rows, PY filled with 0 for new pairs). Returns up to 10,000 pairs.

### ROAS
```
roas = revenue / total_spends   (0 if spends == 0)
```

---

## API Endpoints

### Core
| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Dashboard HTML |
| GET | `/api/health` | Health check |
| GET | `/api/cache/refresh` | Pull from Google Sheets, recompute + save all cache files |
| GET | `/api/ai/refresh` | Generate AI insights for all categories × all levels |

### Dashboard KPIs
| Method | Endpoint | Params |
|---|---|---|
| GET | `/api/dashboard/summary` | `category` |
| GET | `/api/dashboard/country` | `window`, `category` |
| GET | `/api/dashboard/vendor` | `window`, `category` |
| GET | `/api/dashboard/subcategory` | `window`, `category` |
| GET | `/api/dashboard/app-source` | `window`, `category` |
| GET | `/api/dashboard/utm-source` | `window`, `category` |
| GET | `/api/dashboard/insights` | `window` |
| GET | `/api/category-snapshot` | `window` |

### Charts
| Endpoint | Returns |
|---|---|
| `/api/charts/revenue` | Daily revenue CY + PY Plotly line chart data |
| `/api/charts/margin` | Daily margin CY + PY line chart data |
| `/api/charts/country` | Top 10 country bar chart data |
| `/api/charts/vendor` | Top 10 vendor bar chart data |
| `/api/charts/app-source` | App source bar chart data |
| `/api/charts/utm-source` | UTM source bar chart data |

### Cross Dimension
| Endpoint | Pair |
|---|---|
| `/api/cross/country-vendor` | Country × Vendor |
| `/api/cross/country-subcategory` | Country × Subcategory |
| `/api/cross/country-app` | Country × App Source |
| `/api/cross/country-utm` | Country × UTM Source |
| `/api/cross/vendor-subcategory` | Vendor × Subcategory |
| `/api/cross/app-utm` | App Source × UTM Source |

### Drilldown & AI
| Endpoint | Description |
|---|---|
| `/api/drilldown?dimension=&value=&window=` | Breakdown for a specific dimension value |
| `/api/generic-cross-drilldown` | AI drilldown for a specific dim1×dim2 pair |
| `/api/generic-cross-values` | Get unique values for filter dropdowns |
| `/api/ai/overview?category=` | Load cached AI overview |
| `/api/ai/{level}?category=` | Load cached AI for a dimension level |
| `/api/actions?category=` | Rule-based action plan (with AI fallback) |

All endpoints that take `category` accept: `all`, `lehenga`, `salwar`, `islamic`, `kids`, `men`, `saree`, `kurti`, `jewellery`.

---

## Dashboard — UI Structure

### Header (persistent)
- App name: **Mirraw AI Dashboard**
- Category dropdown: All / Lehenga / Salwar / Islamic / Kids / Men / Saree / Kurti / Jewellery
- Window pills: Yesterday / Last 7 Days / Last 15 Days / Last 30 Days / WoW

### Overview Section
1. **6 KPI Cards** — Revenue, Orders, Margin, ASP, Spends, ROAS. Each shows CY value, PY value, growth % (green if ≥0, red if <0)
2. **Category Health Strip** — one card per category showing CY revenue + growth direction. Summary: "X growing · Y dropping · Z flat"
3. **6 Charts** — Revenue trend, Margin trend, Country bar, Vendor bar, App Source bar, UTM Source bar
4. **AI Overview Card** — LLM-generated 3–4 bullet summary

### Single Dimension Section
5 sub-tabs: Country / Vendor / Subcategory / App Source / UTM Source

Each sub-tab:
- Summary stat bar (N active, % growing, % dropping)
- **Sortable table**: dimension value, Revenue CY, Revenue PY, Growth %, Orders, Margin %, ASP, **Status badge**
- **Drilldown panel** (click any row): vendor split, country split, AI insight (3 bullets each for what/why/recommendation)
- **AI Narrative Card** at bottom

### Cross Dimension Section
6 combination tabs. Each has:
- **Filter row**: Dropdown 1 (Dim1 values) + Dropdown 2 (Dim2 values) + Reset button + row count label
- **Table**: dim1, dim2, Revenue CY, Revenue PY, Growth %, Units, Margin %, Status badge
- **Drilldown panel**: 6 metric chips + real-time AI insight
- **AI Narrative Card**

### Action Plan Section
Two columns: **Marketing Actions** + **Category Actions**

Each action card shows:
- Priority badge: **P1** (red) / **P2** (amber) / **P3** (green)
- Action title (imperative, specific)
- Rationale (which numbers triggered this)
- Target (what to do exactly)
- Horizon (This Week / This Month / Next 2 Weeks)
- Tag (Budget Timing / Geo Targeting / Vendor Relations / etc.)

---

## Action Plan — Rule Logic Summary

### Marketing Actions (from `action_service.py`)

**Momentum rules** (comparing 7-day vs 30-day growth):
- 7-day growth > 30-day + 10pts → P1: "Increase weekly ad spend 10–15%"
- 7-day growth < 30-day − 10pts → P1: "Hold spend flat this week"
- 7-day margin < 30-day margin − 5pts → P1: "Investigate margin drop"
- Revenue growing but margin <50% → P2: "Review discount/coupon usage"

**Channel rules** (UTM + App Source):
- Top UTM channel growing >10% → P1: "Scale {channel} budget 15–20%"
- Top UTM channel declining → P2: "Refresh creatives, A/B test audiences"
- Any UTM declining >15% for 30 days → P2: "Reduce or pause {channel}"
- New UTM channel (no PY) with revenue >₹500 → P3: "Set baseline for {channel}"
- Fastest App Source growing >20% with rev >₹1000 → P1: "Prioritise {platform} campaigns"

**Geo rules** (Country):
- Country growing >20% over 30 days → P1: "Increase geo budget for {country}"
- Top country holds >50% of revenue → P2: "Diversify geo mix"
- Country declining >10% for 30 days with rev >₹2000 → P2: "Review {country} campaigns"
- Country 7-day growth surges >20pts above 30-day baseline → P1: "Capture momentum in {country}"

### Category Actions (from `action_service.py`)

**Subcategory rules**:
- Top revenue subcategory → P1: "Ensure {subcat} inventory stocked"
- Subcategory growing >30% YoY → P1: "Expand {subcat} catalog (5–10 new SKUs)"
- Subcategory declining >15% with rev >₹500 → P2: "Review pricing for {subcat}"
- Margin leader ≠ Revenue leader → P2: "Feature {margin-leader} more prominently"
- Subcategory 7-day spike >25pts above 30-day → P3: "Watch {subcat} stock levels daily"

**Vendor rules**:
- Top revenue vendor → P1: "Secure priority supply from {vendor}"
- Vendor growing >50% YoY → P1: "Increase order volume 25% from {vendor}"
- Vendor declining >20% with rev >₹1000 → P2: "Schedule review with {vendor}"
- Top vendor holds >40% of revenue → P2: "Reduce supply dependency"
- New vendor (no PY) with rev >₹500 → P3: "Evaluate {vendor} for long-term listing"

**Country × Subcategory rules**:
- Growing combo (>25%) with rev >₹500 → P1: "Expand {subcat} catalog for {country} buyers"
- Highest-margin combo → P2: "Push {subcat} in {country} harder"
- Declining combo (was strong PY) → P2: "Investigate {subcat} decline in {country}"

**Vendor × Subcategory rules**:
- Best growing combo (>20%) → P2: "Source more {subcat} from {vendor}"
- Worst declining combo (was valuable PY) → P3: "Review {vendor}'s {subcat} line"

All actions cite a specific ₹ number, %, or unit count from the data. No generic advice.

---

## AI Service

**Provider:** SambaNova (`https://api.sambanova.ai/v1/chat/completions`)
**Model:** `Meta-Llama-3.3-70B-Instruct`

**Key rotation:** 5 keys in pool (`SAMBA_API_KEY_1` through `SAMBA_API_KEY_5`). On HTTP 429, automatically rotates to the next key.

**AI call types:**

| Function | When | Output |
|---|---|---|
| `generate_overview_ai()` | `/api/ai/refresh` | Overview bullets per category |
| `generate_dimension_ai()` | `/api/ai/refresh` | Narrative per dimension level per category |
| `generate_actions_ai()` | `/api/ai/refresh` | AI-powered action plan per category |
| `generate_drilldown_ai()` | On row click (real-time) | insights[], root_cause[], recommendations[] for that pair |

Pre-generated AI (overview, dimension, actions) is cached to `cache/ai/` as JSON and served on subsequent requests without re-calling the LLM. Drilldown AI is always real-time (~3–5 seconds).

---

## Scheduler

`APScheduler` runs inside the FastAPI process. Configured in `scheduler_service.py`.

- **Trigger:** Daily at `REFRESH_HOUR:REFRESH_MINUTE` (default 8:00 AM)
- **Job:** Calls `CacheService.refresh_cache()` — pulls from Google Sheets, recomputes all 14 cache files
- Starts automatically when the server starts via `lifespan` context manager in `main.py`

---

## UTM Canonicalization

Messy UTM source values are cleaned to a standard set:

```
"Facebook", "fb", "facebook ads", "fb ads"  →  "facebook"
"google", "google ads", "adwords"            →  "google"
"inapp", "in_app"                            →  "inapp"
"direct"                                     →  "direct"
"cart"                                       →  "cart"
"wallet_mailer"                              →  "wallet_mailer"
"order_mailer"                               →  "order_mailer"
```

Defined in `utils/constants.py` as `UTM_CANONICAL` dict. Applied in `processor_service.py` during data loading.

---

## Invalid Dimension Values

The following values are replaced with `"Unknown"` across all dimension columns (country, vendor_name, subcategory, utm_source, app_source):

```
"", "nan", "none", "null", "n/a", "na", "nat", "0"
```

Rows are never dropped — they're kept as "Unknown" so they still contribute to revenue totals.

---

## Performance Classification — Badge Colours

| Performance | Threshold | Background | Text | Label |
|---|---|---|---|---|
| top_performer | growth > 10% | `rgba(234,179,8,0.15)` | `#ca8a04` | Top Performer |
| stable | growth > 5% | `rgba(34,197,94,0.15)` | `#16a34a` | Stable |
| underperforming | growth ≥ 0% | `rgba(245,158,11,0.15)` | `#d97706` | Underperforming |
| worst_performing | growth < 0% | `rgba(239,68,68,0.15)` | `#dc2626` | Worst Performing |
| new | PY = 0 (None/NaN) | `rgba(99,102,241,0.15)` | `#818cf8` | ✦ New |

The `new` badge uses `math.isnan()` check alongside `is None` because pandas stores `None` from a lambda as `np.nan` in a Series — a plain `is None` check misses it.

---

## CSS Theme

Dark gradient background. Global styles injected via `st.markdown` equivalent in each page.

Key design tokens:
```css
--bg-primary:   #0f172a  (page background)
--bg-card:      #1e293b  (card background)
--bg-card-2:    #334155  (nested card)
--text-primary: #f1f5f9
--text-muted:   #94a3b8
--indigo:       #6366f1
--border:       rgba(255,255,255,0.08)
```

Insight boxes use a blue left border (`.insight-box`). Metric cards use Streamlit's `[data-testid="metric-container"]` selector equivalent.

---

## Known Behaviours & Gotchas

1. **Cache must be populated before the dashboard works.** Cold server → run `/api/cache/refresh` first.
2. **In-memory DFs (`_orders`, `_spends`) are lost on server restart.** Category-specific filtering (anything other than "all") will fail until cache is refreshed again.
3. **OAuth is interactive on first run.** Requires a human to paste the auth URL and redirect URL in the terminal. Not deployable on a headless server without prior token.pickle.
4. **`df_master` skips first 2 rows** to drop early dates with missing spends/views data.
5. **`np.nan` ≠ `None` in Python.** The `classify_performance` function checks `math.isnan()` in addition to `is None` — see cross_dimension_service.py fix.
6. **Cross-dim live API uses `top_n=10000`** (effectively unlimited). Cached cross-dim uses `top_n=20` for AI efficiency.
7. **AI drilldown is real-time** (not cached). Expect 3–5 second delay per click.
8. **Stale `.pyc` bytecode** can cause Streamlit/Python to run old code after edits. Delete `__pycache__/` if changes don't take effect after restart.
