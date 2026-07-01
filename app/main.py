from fastapi import FastAPI, Request, HTTPException, UploadFile, File, Form
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Optional
import json

from app.config import settings
from app.utils.json_encoder import convert_numpy, NpEncoder
from app.services.session_service import SessionService
from app.services.upload_service import detect_from_filename, process_uploads, detect_workbook, process_workbook
from app.services.analytics_service import AnalyticsService
from app.services.dimension_service import DimensionService
from app.services.cross_dimension_service import CrossDimensionService
from app.services.drilldown_service import DrilldownService
from app.services.chart_service import ChartService
from app.services.ai_service import (
    generate_overview_ai,
    generate_dimension_ai,
    generate_drilldown_ai,
    generate_single_drilldown_ai,
    generate_actions_ai,
)
from app.services.action_service import generate_actions


app = FastAPI(title=settings.APP_NAME)

app.mount("/static", StaticFiles(directory="app/static"), name="static")

templates = Jinja2Templates(directory="app/templates")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Frontend ──────────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request):
    return templates.TemplateResponse(request=request, name="dashboard.html", context={})


# ── Health ────────────────────────────────────────────────────────────────────

@app.get("/api/health")
def health():
    return {"status": "healthy"}


# ── Upload ────────────────────────────────────────────────────────────────────

@app.post("/api/detect")
async def detect_files(files: List[UploadFile] = File(...)):
    """Return filename-detection preview without processing."""
    return [detect_from_filename(f.filename) for f in files]


@app.post("/api/detect-workbook")
async def detect_workbook_route(file: UploadFile = File(...)):
    """Return per-sheet detection preview for one uploaded Excel workbook."""
    content = await file.read()
    try:
        return detect_workbook(content)
    except Exception as e:
        raise HTTPException(400, f"Could not read workbook: {e}")


@app.post("/api/upload-workbook")
async def upload_workbook_route(
    file: UploadFile = File(...),
    metadata: str = Form(None),
):
    """
    Process one Excel workbook (one tab per category file).
    metadata: optional JSON array [{filename(=sheet), category, type}] of confirmed sheets.
    """
    content = await file.read()
    meta_map = None
    if metadata:
        meta_list = json.loads(metadata)
        meta_map = {m["filename"]: m for m in meta_list}

    result = process_workbook(content, meta_map)

    if result["dataset_count"] == 0:
        raise HTTPException(400, "No valid sheets detected in the workbook.")

    SessionService.store(
        orders        = result["orders"],
        spends        = result["spends"],
        categories    = result["categories"],
        dataset_count = result["dataset_count"],
        orders_by_cat = result["orders_by_cat"],
        spends_by_cat = result["spends_by_cat"],
    )

    return {
        "success":       True,
        "dataset_count": result["dataset_count"],
        "categories":    result["categories"],
        "orders_rows":   len(result["orders"]),
    }


@app.post("/api/upload")
async def upload_files(
    files: List[UploadFile] = File(...),
    metadata: str = Form(...)
):
    """
    Process uploaded CSVs.
    metadata: JSON array [{filename, category, type}] — user-confirmed detection.
    """
    meta_list = json.loads(metadata)
    meta_map  = {m["filename"]: m for m in meta_list}

    files_data = []
    for f in files:
        content = await f.read()
        meta    = meta_map.get(f.filename, {})
        files_data.append({
            "filename": f.filename,
            "content":  content,
            "category": meta.get("category", ""),
            "type":     meta.get("type", ""),
        })

    result = process_uploads(files_data)

    SessionService.store(
        orders        = result["orders"],
        spends        = result["spends"],
        categories    = result["categories"],
        dataset_count = result["dataset_count"],
        orders_by_cat = result["orders_by_cat"],
        spends_by_cat = result["spends_by_cat"],
    )

    return {
        "success":       True,
        "dataset_count": result["dataset_count"],
        "categories":    result["categories"],
        "orders_rows":   len(result["orders"]),
    }


# ── Session ───────────────────────────────────────────────────────────────────

@app.get("/api/session/info")
def session_info():
    return SessionService.info()


# ── Summary / KPIs ────────────────────────────────────────────────────────────

@app.get("/api/summary")
def summary(category: str = "all"):
    orders, spends = SessionService.get_for_category(category)
    result = AnalyticsService.overall_kpis(orders, spends)
    return convert_numpy(result)


# ── Dimension ─────────────────────────────────────────────────────────────────

DIM_MAP = {
    "country":    "country",
    "vendor":     "vendor_name",
    "subcategory":"subcategory",
    "app-source": "app_source",
    "utm-source": "utm_source",
}


@app.get("/api/dimension/{dim}")
def dimension(dim: str, window: str = "last_7_days", category: str = "all"):
    col = DIM_MAP.get(dim)
    if not col:
        raise HTTPException(400, f"Unknown dimension: {dim}")
    orders, _ = SessionService.get_for_category(category)
    rows = DimensionService.analyse_dimension(orders, col, window=window)
    return convert_numpy(rows)


# ── Charts ────────────────────────────────────────────────────────────────────

@app.get("/api/charts/revenue")
def chart_revenue(window: str = "last_7_days", category: str = "all", theme: str = "light"):
    orders, spends = SessionService.get_for_category(category)
    return json.loads(ChartService.create_daily_trend(orders, "revenue", window, "Revenue trend — CY vs PY", theme, "accent"))


@app.get("/api/charts/margin")
def chart_margin(window: str = "last_7_days", category: str = "all", theme: str = "light"):
    orders, spends = SessionService.get_for_category(category)
    return json.loads(ChartService.create_daily_trend(orders, "margin", window, "Margin trend — CY vs PY", theme, "pos"))


@app.get("/api/charts/country")
def chart_country(window: str = "last_7_days", category: str = "all", theme: str = "light"):
    orders, _ = SessionService.get_for_category(category)
    data = DimensionService.analyse_dimension(orders, "country", window=window, top_n=10)
    return json.loads(ChartService.create_horizontal_bar(data, "country", "Top countries by revenue", theme=theme))


@app.get("/api/charts/vendor")
def chart_vendor(window: str = "last_7_days", category: str = "all", theme: str = "light"):
    orders, _ = SessionService.get_for_category(category)
    data = DimensionService.analyse_dimension(orders, "vendor_name", window=window, top_n=10)
    return json.loads(ChartService.create_horizontal_bar(data, "vendor_name", "Top vendors by revenue", theme=theme))


@app.get("/api/charts/app-source")
def chart_app_source(window: str = "last_7_days", category: str = "all", theme: str = "light"):
    orders, _ = SessionService.get_for_category(category)
    data = DimensionService.analyse_dimension(orders, "app_source", window=window, top_n=8)
    return json.loads(ChartService.create_donut(data, "app_source", "App source breakdown", theme=theme))


@app.get("/api/charts/utm-source")
def chart_utm_source(window: str = "last_7_days", category: str = "all", theme: str = "light"):
    orders, _ = SessionService.get_for_category(category)
    data = DimensionService.analyse_dimension(orders, "utm_source", window=window, top_n=8)
    return json.loads(ChartService.create_bar_chart(data, "utm_source", "UTM source breakdown", theme=theme))


# ── Category Snapshot ─────────────────────────────────────────────────────────

@app.get("/api/category-snapshot")
def category_snapshot(window: str = "last_7_days"):
    info = SessionService.info()
    categories = info.get("categories", [])

    results = []
    for cat in categories:
        try:
            orders, spends = SessionService.get_for_category(cat.lower())
            kpis = AnalyticsService.overall_kpis(orders, spends)
            w = kpis.get(window, {})
            growth = w.get("revenue_growth")
            status = "growing" if (growth or 0) > 0 else ("dropping" if (growth or 0) < 0 else "flat")
            results.append({
                "category":   cat,
                "revenue_cy": w.get("revenue_cy", 0),
                "revenue_py": w.get("revenue_py", 0),
                "growth_pct": growth,
                "status":     status,
            })
        except Exception:
            pass

    growing  = sum(1 for r in results if r["status"] == "growing")
    dropping = sum(1 for r in results if r["status"] == "dropping")
    flat     = sum(1 for r in results if r["status"] == "flat")

    return convert_numpy({
        "categories": results,
        "summary": {"growing": growing, "dropping": dropping, "flat": flat}
    })


# ── Cross Dimension ───────────────────────────────────────────────────────────

CROSS_MAP = {
    "country-vendor":      ("country", "vendor_name"),
    "country-subcategory": ("country", "subcategory"),
    "country-app":         ("country", "app_source"),
    "country-utm":         ("country", "utm_source"),
    "vendor-subcategory":  ("vendor_name", "subcategory"),
    "app-utm":             ("app_source", "utm_source"),
}


@app.get("/api/cross/{pair}")
def cross_dimension(pair: str, window: str = "last_7_days", category: str = "all"):
    dims = CROSS_MAP.get(pair)
    if not dims:
        raise HTTPException(400, f"Unknown cross pair: {pair}")
    orders, _ = SessionService.get_for_category(category)
    rows = CrossDimensionService.analyse(orders, dims[0], dims[1], window=window)
    return convert_numpy(rows)


# ── Drilldown ─────────────────────────────────────────────────────────────────

@app.get("/api/drilldown")
def drilldown(dimension: str, value: str, window: str = "last_7_days"):
    orders = SessionService.get_orders()
    col    = DIM_MAP.get(dimension, dimension)
    result = DrilldownService.get_drilldown(orders, col, value, window)
    return convert_numpy(result)


@app.get("/api/drilldown-ai")
def drilldown_ai(dimension: str, value: str, window: str = "last_7_days"):
    """Real LLM insight for a single dimension value (drilldown panel)."""
    try:
        orders = SessionService.get_orders()
        col    = DIM_MAP.get(dimension, dimension)
        data   = DrilldownService.get_drilldown(orders, col, value, window)
        ai     = generate_single_drilldown_ai(dimension, value, data)
        return convert_numpy(ai)
    except Exception as e:
        return {"insights": [], "root_cause": [], "recommendations": [], "error": str(e)}


@app.get("/api/cross-drilldown")
def cross_drilldown(
    pair:   str,
    value1: str,
    value2: str,
    window: str = "last_7_days"
):
    dims = CROSS_MAP.get(pair)
    if not dims:
        raise HTTPException(400, f"Unknown pair: {pair}")

    orders, _ = SessionService.get_for_category("all")
    cy_df, py_df = __import__("app.services.window_service", fromlist=["WindowService"]).WindowService.get_all_windows(orders)[window]

    cy_f = cy_df[(cy_df[dims[0]] == value1) & (cy_df[dims[1]] == value2)]
    py_f = py_df[(py_df[dims[0]] == value1) & (py_df[dims[1]] == value2)]

    rev_cy = cy_f["revenue"].sum()
    rev_py = py_f["revenue"].sum()
    mg_cy  = cy_f["margin"].sum()
    units  = cy_f["sell_count"].sum()

    growth     = AnalyticsService.pct_change(rev_cy, rev_py)
    margin_pct = round((mg_cy / rev_cy) * 100, 1) if rev_cy > 0 else 0
    perf       = CrossDimensionService.classify_performance(growth)

    base = {
        "revenue_cy":  rev_cy,
        "revenue_py":  rev_py,
        "growth_pct":  growth,
        "units":       int(units),
        "margin_pct":  margin_pct,
        "performance": perf,
    }

    try:
        ai = generate_drilldown_ai(dims[0], value1, dims[1], value2, base)
        base.update(ai)
        base["ai"] = True
    except Exception:
        base["insights"]        = [f"{value1} × {value2} shows {growth}% growth vs PY."]
        base["root_cause"]      = ["AI analysis unavailable — check API keys."]
        base["recommendations"] = ["Scale investment in this combination if growing."]
        base["ai"] = False

    return convert_numpy(base)


# ── AI Endpoints ──────────────────────────────────────────────────────────────

@app.get("/api/ai/overview")
def ai_overview(category: str = "all"):
    try:
        orders, spends = SessionService.get_for_category(category)
        summary = AnalyticsService.overall_kpis(orders, spends)
        return generate_overview_ai(summary, category)
    except Exception as e:
        return {"error": str(e), "insights": [], "root_cause": [], "issues": [], "recommendations": []}


@app.get("/api/ai/dimension/{level}")
def ai_dimension(level: str, category: str = "all"):
    VALID = {"country", "vendor", "subcategory", "app_source", "utm_source",
             "cross_country_vendor", "cross_country_subcategory",
             "cross_country_app", "cross_country_utm",
             "cross_vendor_subcategory", "cross_app_utm"}
    if level not in VALID:
        return {"error": f"Unknown level: {level}"}

    try:
        col_map = {
            "country": "country", "vendor": "vendor_name",
            "subcategory": "subcategory", "app_source": "app_source", "utm_source": "utm_source",
        }
        orders, _ = SessionService.get_for_category(category)

        if level in col_map:
            col = col_map[level]
            data = {
                w: DimensionService.analyse_dimension(orders, col, window=w)
                for w in ["last_7_days", "last_30_days"]
            }
        else:
            pair_map = {
                "cross_country_vendor": ("country", "vendor_name"),
                "cross_country_subcategory": ("country", "subcategory"),
                "cross_country_app": ("country", "app_source"),
                "cross_country_utm": ("country", "utm_source"),
                "cross_vendor_subcategory": ("vendor_name", "subcategory"),
                "cross_app_utm": ("app_source", "utm_source"),
            }
            dims = pair_map[level]
            data = {
                w: CrossDimensionService.analyse(orders, dims[0], dims[1], window=w, top_n=20)
                for w in ["last_7_days", "last_30_days"]
            }

        return generate_dimension_ai(level, data, category)
    except Exception as e:
        return {"error": str(e), "insights": [], "root_cause": [], "issues": [], "recommendations": []}


@app.get("/api/actions")
def actions(category: str = "all"):
    try:
        orders, spends = SessionService.get_for_category(category)

        summary = AnalyticsService.overall_kpis(orders, spends)
        dim_data = {
            "summary":     summary,
            "country":     {w: DimensionService.analyse_dimension(orders, "country",     window=w) for w in ["last_7_days", "last_30_days"]},
            "vendor":      {w: DimensionService.analyse_dimension(orders, "vendor_name", window=w) for w in ["last_7_days", "last_30_days"]},
            "subcategory": {w: DimensionService.analyse_dimension(orders, "subcategory", window=w) for w in ["last_7_days", "last_30_days"]},
            "utm_source":  {w: DimensionService.analyse_dimension(orders, "utm_source",  window=w) for w in ["last_7_days", "last_30_days"]},
            "app_source":  {w: DimensionService.analyse_dimension(orders, "app_source",  window=w) for w in ["last_7_days", "last_30_days"]},
        }

        # Try AI first
        try:
            ai_result = generate_actions_ai(category, dim_data)
            if ai_result.get("priority_actions") or ai_result.get("dimension_recs") or ai_result.get("watch_out"):
                from datetime import datetime
                from zoneinfo import ZoneInfo
                ai_result["meta"] = {
                    "generated_at":   datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%d %b %Y, %I:%M %p IST"),
                    "source":         "ai",
                    "category":       category,
                    "priority_count": len(ai_result.get("priority_actions", [])),
                    "watch_count":    len(ai_result.get("watch_out", [])),
                }
                return convert_numpy(ai_result)
        except Exception:
            pass

        # Fallback to rule-based
        return convert_numpy(generate_actions(orders, spends, dim_data))

    except Exception as e:
        return {"error": str(e), "priority_actions": [], "dimension_recs": [], "watch_out": []}
