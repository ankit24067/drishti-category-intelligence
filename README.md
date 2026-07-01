# Drishti — Category Intelligence

> दृष्टि (Drishti) — Sanskrit for *vision* or *insight*

A CSV-based e-commerce analytics dashboard. Upload your order and spend data as CSV files (or a single Excel workbook), and instantly get KPI cards, dimension tables, cross-dimension pair analysis, AI-generated insights, and a prioritized weekly action plan — all in a single-page web app with no database and no external data connections required.

---

## What Makes It Different

- **No Google Sheets, no OAuth, no credentials** — just CSV or Excel files
- **Auto-detection** — drop files in, the app reads the filename/sheet name to figure out category and type automatically
- **Zero persistence** — all data lives in server memory for the session; re-upload when you come back
- **Free to deploy** — no persistent disk needed; works on Render free tier

---

## Running Locally

```bash
# 1. Create and activate virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
source venv/bin/activate     # Mac/Linux

# 2. Install dependencies
pip install -r requirements.txt

# 3. Create .env file
cp .env.example .env
# Then fill in your SambaNova API keys

# 4. Start the server
uvicorn app.main:app --reload --port 8003

# 5. Open in browser
http://localhost:8003
```

---

## Environment Variables

Copy `.env.example` to `.env` and fill in:

```
SAMBA_API_KEY_1=your_key_here
SAMBA_API_KEY_2=your_key_here
SAMBA_API_KEY_3=your_key_here
SAMBA_API_KEY_4=your_key_here
SAMBA_API_KEY_5=your_key_here
SAMBA_MODEL=Meta-Llama-3.3-70B-Instruct
SAMBA_URL=https://api.sambanova.ai/v1/chat/completions
```

The app rotates through all 5 keys automatically on rate-limit (HTTP 429). AI features degrade gracefully if all keys are exhausted — they never crash the dashboard.

---

## Project Structure

```
drishti-category-intelligence/
├── app/
│   ├── main.py                        ← FastAPI app + all routes
│   ├── config.py                      ← Settings loaded from .env
│   ├── templates/
│   │   └── dashboard.html             ← Single-page app (5 tabs)
│   ├── static/
│   │   ├── css/dashboard.css          ← Light/dark theme styles
│   │   └── js/dashboard.js            ← All frontend JavaScript
│   ├── services/
│   │   ├── upload_service.py          ← Filename detection + CSV/Excel processing
│   │   ├── session_service.py         ← In-memory DataFrame storage per session
│   │   ├── processor_service.py       ← Column normalization, margin, UTM cleaning
│   │   ├── window_service.py          ← CY/PY date window slicing
│   │   ├── analytics_service.py       ← KPI aggregation, pct_change, classify_performance
│   │   ├── dimension_service.py       ← Per-dimension analysis, top 50 rows
│   │   ├── cross_dimension_service.py ← Cross-dimension pair analysis
│   │   ├── drilldown_service.py       ← Row drilldown breakdown
│   │   ├── chart_service.py           ← Plotly chart generation (trend, bar, donut)
│   │   ├── action_service.py          ← Rule-based weekly action plan (AI fallback)
│   │   └── ai_service.py              ← SambaNova LLM calls with key rotation
│   └── utils/
│       ├── json_encoder.py            ← numpy → JSON type conversion
│       └── constants.py               ← CATEGORY_KEYWORDS, UTM_CANONICAL, WINDOWS
├── .env                               ← Your API keys (gitignored)
├── .env.example                       ← Template
├── .gitignore
├── requirements.txt
└── README.md
```

---

## How Data Gets In

### Option A — Multiple CSV Files

Export each sheet from your spreadsheet tool as CSV, select all files at once in the upload zone. The app reads each **filename** to detect category and type:

| Filename | Detected As |
|---|---|
| `Overall_Lehenga_Data.csv` | Lehenga — Orders |
| `Lehenga_Spends_Data.csv` | Lehenga — Spends |
| `my_salwar_orders_jan25.csv` | Salwar — Orders |
| `KURTI_SPENDS.csv` | Kurti — Spends |

**Category keywords (case-insensitive):** `lehenga`, `salwar`, `islamic`, `kids`, `men`, `saree`, `kurti`, `jewellery`
**Type keywords:** filename contains `spend` → Spends · contains `overall` or `order` → Orders

Files that can't be detected show a yellow **Unknown** row — the user assigns category + type via dropdowns in the confirmation table before processing.

### Option B — Single Excel Workbook

Upload one `.xlsx` file where each sheet tab is named like a category file (e.g. `Overall_Lehenga_Data`, `Lehenga_Spends_Data`). The app reads each **sheet name** using the same keyword rules.

---

## Required CSV Columns

### Orders file

| Column | Notes |
|---|---|
| `order_date` | Any standard date format — parsed with `pd.to_datetime(errors='coerce')` |
| `revenue` | Numeric — coerced, NaN → 0 |
| `payout` | Numeric — margin = revenue − payout |
| `sell_count` | Units sold |
| `country` | Blank/null → "Unknown" |
| `vendor_name` | Blank/null → "Unknown" |
| `subcategory` | Blank/null → "Unknown" |
| `app_source` | iOS / Android / Web etc. Blank/null → "Unknown" |
| `utm_source` | Canonicalized (see UTM rules). Blank/null → "Unknown" |

Column names are normalized on load — stripped, lowercased, spaces → underscores. `"Order Date"`, `"order date"`, and `"ORDER_DATE"` all work.

### Spends file (optional)

| Column | Notes |
|---|---|
| `order_date` | Date |
| `total_spends` | Total ad spend for that day |
| `google_spend` | Optional — defaults to 0 if column is missing |
| `fb_spend` | Optional — defaults to 0 if column is missing |

If no spends file is uploaded, ROAS and spend KPIs show N/A — no errors thrown.

---

## Data Flow

```
User selects files (CSV or Excel)
           ↓
POST /api/detect or /api/detect-workbook
  → keyword match on filename/sheet name → detection preview shown
           ↓
User confirms table → clicks Analyse
           ↓
POST /api/upload or /api/upload-workbook
  → processor_service: normalize columns, parse dates,
    compute margin + asp, canonicalize UTM, replace invalid values
  → SessionService.store() — all DataFrames held in class-level memory
           ↓
GET /api/summary, /api/dimension/{dim}, /api/cross/{pair}, etc.
  → SessionService.get_for_category(category) returns (orders_df, spends_df)
  → window_service slices CY and PY ranges
  → analytics / dimension / cross_dimension services compute rows
  → convert_numpy() serializes to JSON
           ↓
Frontend JS renders tables, charts, and badges
           ↓
User clicks a row → GET /api/drilldown-ai or /api/cross-drilldown
  → real-time LLM call (~3–5 seconds) → AI panel rendered
```

---

## API Endpoints

### Frontend

| Method | Path | Description |
|---|---|---|
| `GET` | `/` | Serves dashboard HTML |

### Health

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/health` | Returns `{"status": "healthy"}` |

### Upload

| Method | Path | Body | Description |
|---|---|---|---|
| `POST` | `/api/detect` | `files[]` (multipart) | Preview detection for CSV files — returns `[{filename, category, type, status}]` without storing anything |
| `POST` | `/api/detect-workbook` | `file` (multipart, .xlsx) | Preview sheet detection for an Excel workbook — same return shape |
| `POST` | `/api/upload` | `files[]` + `metadata` (JSON) | Process CSVs and store in session. `metadata` = `[{filename, category, type}]` confirmed by user |
| `POST` | `/api/upload-workbook` | `file` + optional `metadata` (JSON) | Process Excel workbook and store in session |

### Session

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/session/info` | Returns `{loaded, dataset_count, categories[], orders_rows}` |

### KPIs

| Method | Path | Params | Description |
|---|---|---|---|
| `GET` | `/api/summary` | `category=all` | Overall KPIs for all 4 windows — revenue, orders, margin, ASP, spends, ROAS with CY, PY, and growth % for each |

### Dimension Analysis

| Method | Path | Params | Description |
|---|---|---|---|
| `GET` | `/api/dimension/{dim}` | `window=last_7_days`, `category=all` | Dimension table rows. `{dim}` accepts: `country` · `vendor` · `subcategory` · `app-source` · `utm-source` |

### Charts

| Method | Path | Params | Description |
|---|---|---|---|
| `GET` | `/api/charts/revenue` | `window`, `category`, `theme=light` | Daily revenue CY vs PY line chart (Plotly JSON) |
| `GET` | `/api/charts/margin` | `window`, `category`, `theme=light` | Daily margin CY vs PY line chart |
| `GET` | `/api/charts/country` | `window`, `category`, `theme=light` | Top 10 countries horizontal bar chart |
| `GET` | `/api/charts/vendor` | `window`, `category`, `theme=light` | Top 10 vendors horizontal bar chart |
| `GET` | `/api/charts/app-source` | `window`, `category`, `theme=light` | App source donut chart |
| `GET` | `/api/charts/utm-source` | `window`, `category`, `theme=light` | UTM source bar chart |

### Category Health

| Method | Path | Params | Description |
|---|---|---|---|
| `GET` | `/api/category-snapshot` | `window=last_7_days` | Per-category `{revenue_cy, revenue_py, growth_pct, status}` for every uploaded category + summary counts |

### Cross Dimension

| Method | Path | Params | Description |
|---|---|---|---|
| `GET` | `/api/cross/{pair}` | `window=last_7_days`, `category=all` | All pairs for a combination. `{pair}` accepts: `country-vendor` · `country-subcategory` · `country-app` · `country-utm` · `vendor-subcategory` · `app-utm` |

### Drilldown

| Method | Path | Params | Description |
|---|---|---|---|
| `GET` | `/api/drilldown` | `dimension`, `value`, `window=last_7_days` | Breakdown data for a specific dimension value (no AI) |
| `GET` | `/api/drilldown-ai` | `dimension`, `value`, `window=last_7_days` | Same breakdown + real-time LLM insight: `{insights[], root_cause[], recommendations[]}` |
| `GET` | `/api/cross-drilldown` | `pair`, `value1`, `value2`, `window=last_7_days` | Metrics + real-time LLM insight for a specific dim1 × dim2 pair |

### AI

| Method | Path | Params | Description |
|---|---|---|---|
| `GET` | `/api/ai/overview` | `category=all` | LLM overview summary for the selected category |
| `GET` | `/api/ai/dimension/{level}` | `category=all` | LLM narrative for a dimension level. `{level}` accepts: `country` · `vendor` · `subcategory` · `app_source` · `utm_source` · `cross_country_vendor` · `cross_country_subcategory` · `cross_country_app` · `cross_country_utm` · `cross_vendor_subcategory` · `cross_app_utm` |

### Action Plan

| Method | Path | Params | Description |
|---|---|---|---|
| `GET` | `/api/actions` | `category=all` | AI-generated `{priority_actions[], dimension_recs[], watch_out[], meta}`. Falls back to rule-based if AI is unavailable |

---

## Date Windows

| Key | Logic |
|---|---|
| `yesterday` | Last 1 day vs same day 365 days ago |
| `last_7_days` | Last 7 days vs same 7 days 365 days ago |
| `last_15_days` | Last 15 days vs same period 365 days ago |
| `last_30_days` | Last 30 days vs same period 365 days ago |

CY window ends at `max(order_date)` in the dataset. PY = same range shifted back 365 days.

---

## Key Calculations

```python
# Computed on upload
margin = revenue - payout
asp    = revenue / sell_count   # 0 if sell_count == 0

# Growth %
def pct_change(cy, py):
    if py == 0: return None     # → displayed as N/A, badge = ✦ New
    return round(((cy - py) / py) * 100, 1)

# Performance badge
def classify_performance(growth):
    if growth is None or math.isnan(growth): return "new"            # indigo  ✦ New
    if growth > 10:   return "top_performer"                         # gold    Top Performer
    if growth > 5:    return "stable"                                # green   Stable
    if growth >= 0:   return "underperforming"                       # amber   Underperforming
    return "worst_performing"                                         # red     Worst Performing

# ROAS
roas = revenue / total_spends   # 0 if spends == 0

# Margin %
margin_pct = (margin / revenue) * 100   # 0 if revenue == 0
```

The `new` badge checks `math.isnan()` in addition to `is None` because pandas stores Python `None` returned from a lambda as `np.nan` in a Series — a plain `is None` check misses it.

---

## UTM Canonicalization

Messy UTM values are cleaned on upload:

```
"Facebook", "fb", "facebook ads", "fb ads"  →  "facebook"
"google", "google ads", "adwords"            →  "google"
"inapp", "in_app"                            →  "inapp"
"direct"                                     →  "direct"
"cart"                                       →  "cart"
"wallet_mailer"                              →  "wallet_mailer"
"order_mailer"                               →  "order_mailer"
```

Any value not in the map is kept as-is (lowercased + stripped).

---

## Deployment — Render Free Tier

1. Push repo to GitHub (`.env` is gitignored — never committed)
2. Create a **Web Service** on Render, connect the repo
3. **Build command:** `pip install -r requirements.txt`
4. **Start command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
5. Add all 7 `SAMBA_*` env vars in the Render dashboard
6. Deploy

No database. No persistent disk. No Google credentials. The free tier's cold-start delay (~30–60s after idle) is fine since users upload their own data each session anyway.

---

## Notes

- Session data is lost on server restart — users re-upload. This is by design for a zero-persistence architecture.
- Only uploaded categories appear in the category filter dropdown — if you only upload Lehenga + Saree, only those two appear.
- Spends CSV is optional. Without it, ROAS and spend KPIs show N/A across all windows.
- Charts support a `theme` query param (`light` / `dark`) so the frontend can match the user's active theme toggle.
- The standalone `.html` file in the repo root is a bundled snapshot of the frontend for easy sharing/demo — it's not the live app.
