import json
import requests
from app.config import settings
from app.utils.json_encoder import NpEncoder

MODEL_ID  = "Meta-Llama-3.3-70B-Instruct"
SAMBA_URL = "https://api.sambanova.ai/v1/chat/completions"


def call_llm(system_prompt, user_prompt, max_tokens=2000):
    api_keys = settings.SAMBA_API_KEYS
    if not api_keys:
        raise RuntimeError("No SambaNova API keys configured.")

    payload = {
        "model": MODEL_ID,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": user_prompt},
        ],
        "temperature": 0.3,
        "max_tokens":  max_tokens,
    }

    last_error = None
    for idx, key in enumerate(api_keys):
        headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
        try:
            resp = requests.post(SAMBA_URL, headers=headers, json=payload, timeout=120)
            resp.raise_for_status()
            return resp.json()["choices"][0]["message"]["content"]
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 429:
                last_error = e
                continue
            raise

    raise RuntimeError(f"All API keys rate-limited. Last: {last_error}")


def _parse_llm_json(raw: str) -> dict:
    start = raw.find("{")
    end   = raw.rfind("}")
    if start != -1 and end != -1 and end > start:
        try:
            return json.loads(raw[start:end + 1])
        except json.JSONDecodeError:
            pass

    # Fallback line-by-line parser
    KEYS = {'"insights"': "insights", '"root_cause"': "root_cause",
            '"issues"': "issues", '"recommendations"': "recommendations"}
    result = {k: [] for k in KEYS.values()}
    current_key = None

    for line in raw.split("\n"):
        stripped = line.strip()
        if not stripped:
            continue
        for marker, key in KEYS.items():
            if marker in stripped and "[" in stripped:
                current_key = key
                break
        else:
            if stripped in ("]", "],") or stripped.startswith("}"):
                current_key = None
            elif current_key:
                item = stripped.rstrip(",").strip('"')
                if item:
                    result[current_key].append(item)

    return result


# ── Prompts ───────────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """
You are a senior e-commerce business analyst for an Indian ethnic wear marketplace.
Audience: Non-technical business owners who already see the raw numbers.
Return a JSON object with exactly 4 keys:
- "insights": non-obvious patterns (3-5 points)
- "root_cause": actual business reasons (3-5 points)
- "issues": specific risks needing attention (2-4 points)
- "recommendations": concrete actions tied to specific data points (3-5 points)

Rules:
- Bold every number: **87%**, **₹3.2L**
- Start with ✅ for positive, ⚠️ for negative
- One clear sentence per point, cite at least one number
- Return ONLY valid JSON. No markdown fences.
"""

DIM_SYSTEM_PROMPT = """
You are a senior e-commerce analyst for an Indian ethnic wear marketplace.
Return a JSON object with exactly 4 keys:
- "insights": segment-level patterns (3-5 points)
- "root_cause": actual business reasons (3-5 points)
- "issues": segment-level risks (2-4 points)
- "recommendations": concrete segment actions (3-5 points)

Rules:
- Bold every number: **87%**, **₹3.2L**
- Start with ✅ for positive, ⚠️ for negative
- Return ONLY valid JSON. No markdown fences.
"""

DRILLDOWN_SYSTEM_PROMPT = """
You are a senior e-commerce analyst.
Return a JSON with exactly 3 keys:
- "insights": what's notable (2-3 points)
- "root_cause": business reason (2-3 points)
- "recommendations": concrete next actions (2-3 points)
Bold every number. ✅/⚠️ prefixes. Return ONLY valid JSON.
"""

ACTIONS_SYSTEM_PROMPT = """
You are a senior e-commerce analyst for an Indian ethnic wear marketplace.
Generate a prioritized, data-driven action plan from the weekly analytics.

Every priority action MUST: name a specific segment, cite a real number, be actionable now.
Priority: P1 (must-do), P2 (important), P3 (plan ahead).

Return ONLY this JSON (no markdown):
{
  "priority_actions": [
    {"p":"P1","title":"...","why":"...","impact":"...","dim":"Country|Vendor|Subcategory|UTM Source|App Source|Cross Dimension","team":"marketing|category"}
  ],
  "dimension_recs": [
    {"name":"Country","items":["...","...","..."]},
    {"name":"Vendor","items":["..."]},
    {"name":"Subcategory","items":["..."]},
    {"name":"UTM","items":["..."]}
  ],
  "watch_out": [
    {"title":"...","sub":"..."}
  ]
}
team = "marketing" for spend / channel / geo / app-source actions; "category" for vendor / subcategory / inventory / pricing actions.
5-7 priority actions. 2-3 items per dimension rec. 2-3 watch_out risks. Cite specific numbers.
"""


def generate_overview_ai(summary: dict, category: str = "all") -> dict:
    prompt = f"""
Category: {category}. Performance data across 5 windows (CY=current year, PY=prior year):

{json.dumps(summary, indent=2, cls=NpEncoder)}

Find acceleration/deceleration across windows, ASP trends, margin vs ROAS divergence, WoW vs YoY comparison.
Return the JSON now.
"""
    raw = call_llm(SYSTEM_PROMPT, prompt)
    return _parse_llm_json(raw)


def generate_dimension_ai(level: str, data: dict, category: str = "all") -> dict:
    slim = {k: v for k, v in data.items() if k in ("last_7_days", "last_30_days")}
    prompt = f"""
Category: {category}. Dimension: {level}.
Data (7-day and 30-day windows):

{json.dumps(slim, indent=2, cls=NpEncoder)}

Find which segments are diverging, concentration risk, margin vs revenue leaders.
Return the JSON now.
"""
    raw = call_llm(DIM_SYSTEM_PROMPT, prompt, max_tokens=2500)
    return _parse_llm_json(raw)


def generate_drilldown_ai(dim1: str, value1: str, dim2: str, value2: str, data: dict) -> dict:
    prompt = f"""
Analyse: {dim1.replace("_"," ").title()}: {value1}  ×  {dim2.replace("_"," ").title()}: {value2}

- CY Revenue: ₹{data.get('revenue_cy', 0):,.2f}
- PY Revenue: ₹{data.get('revenue_py', 0):,.2f}
- Growth %: {data.get('growth_pct')}%
- Units: {data.get('units')}
- Margin %: {data.get('margin_pct')}%
- Status: {data.get('performance')}

Give sharp analysis. Return JSON now.
"""
    raw = call_llm(DRILLDOWN_SYSTEM_PROMPT, prompt, max_tokens=800)
    parsed = _parse_llm_json(raw)
    return {
        "insights":        parsed.get("insights", []),
        "root_cause":      parsed.get("root_cause", []),
        "recommendations": parsed.get("recommendations", []),
    }


def generate_single_drilldown_ai(dim: str, value: str, data: dict) -> dict:
    """Real LLM insight for a single dimension value (e.g. one country / vendor)."""
    top_vendors   = ", ".join(
        f"{r.get('vendor_name')} (₹{r.get('revenue_cy', 0):,.0f})" for r in (data.get("top_vendors") or [])[:5]
    ) or "n/a"
    top_countries = ", ".join(
        f"{r.get('country')} (₹{r.get('revenue_cy', 0):,.0f})" for r in (data.get("top_countries") or [])[:5]
    ) or "n/a"

    prompt = f"""
Analyse {dim.replace("_", " ").title()}: {value}

- CY Revenue: ₹{data.get('revenue_cy', 0):,.2f}
- PY Revenue: ₹{data.get('revenue_py', 0):,.2f}
- Growth %: {data.get('growth_pct')}%
- Margin %: {data.get('margin_pct')}%
- Orders: {data.get('orders')}
- ASP: ₹{data.get('asp', 0):,.2f}
- Top vendors within it: {top_vendors}
- Top countries within it: {top_countries}

Give sharp, specific analysis for this segment. Return JSON now.
"""
    raw = call_llm(DRILLDOWN_SYSTEM_PROMPT, prompt, max_tokens=800)
    parsed = _parse_llm_json(raw)
    return {
        "insights":        parsed.get("insights", []),
        "root_cause":      parsed.get("root_cause", []),
        "recommendations": parsed.get("recommendations", []),
    }


def generate_actions_ai(category: str, data_bundle: dict) -> dict:
    def _top(rows, n=8):
        return rows[:n] if isinstance(rows, list) else rows

    slim = {
        "category":       category,
        "kpi_summary":    data_bundle.get("summary", {}),
        "country_7d":     _top(data_bundle.get("country",     {}).get("last_7_days",  [])),
        "country_30d":    _top(data_bundle.get("country",     {}).get("last_30_days", [])),
        "vendor_7d":      _top(data_bundle.get("vendor",      {}).get("last_7_days",  [])),
        "vendor_30d":     _top(data_bundle.get("vendor",      {}).get("last_30_days", [])),
        "subcategory_7d": _top(data_bundle.get("subcategory", {}).get("last_7_days",  [])),
        "subcategory_30d":_top(data_bundle.get("subcategory", {}).get("last_30_days", [])),
        "utm_7d":         _top(data_bundle.get("utm_source",  {}).get("last_7_days",  [])),
    }

    prompt = f"""
Category: {category}. Weekly analytics:

{json.dumps(slim, indent=2, cls=NpEncoder)}

Generate the action plan. Cite specific numbers. Return JSON now.
"""
    raw = call_llm(ACTIONS_SYSTEM_PROMPT, prompt, max_tokens=2500)

    start = raw.find("{")
    end   = raw.rfind("}")
    if start != -1 and end != -1:
        try:
            parsed = json.loads(raw[start:end + 1])
            if "priority_actions" in parsed or "dimension_recs" in parsed or "watch_out" in parsed:
                return parsed
        except json.JSONDecodeError:
            pass

    return {"priority_actions": [], "dimension_recs": [], "watch_out": [], "error": "AI parse failed"}
