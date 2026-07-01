"""Rule-based action plan — fallback when AI is unavailable.

Output shape (matches the Claude Design Action Plan):
{
  "priority_actions": [{"p","title","why","impact","dim"}],
  "dimension_recs":   [{"name","items":[...]}],
  "watch_out":        [{"title","sub"}],
  "meta": {...}
}
"""


def _fmt_pct(val):
    if val is None:
        return "N/A"
    return f"+{val:.1f}%" if val >= 0 else f"{val:.1f}%"


def _fmt_inr(val):
    if val is None:
        return "₹0"
    val = float(val)
    if val >= 100_000:
        return f"₹{val / 100_000:.1f}L"
    if val >= 1_000:
        return f"₹{val / 1_000:.1f}K"
    return f"₹{val:.0f}"


def _safe(val, default=0):
    return val if (val is not None and val == val) else default


def _margin(r):
    return _safe(r.get("margin_pct") if r.get("margin_pct") is not None else r.get("margin_pct_cy"))


def _top(rows, key="revenue_cy", n=1, reverse=True):
    filtered = [r for r in rows if _safe(r.get(key)) != 0]
    filtered.sort(key=lambda x: _safe(x.get(key)), reverse=reverse)
    return filtered[:n]


def _pa(p, title, why, impact, dim, team):
    return dict(p=p, title=title, why=why, impact=impact, dim=dim, team=team)


def _watch(title, sub):
    return dict(title=title, sub=sub)


def _dim_recs(rows, field, label):
    """Build up to 3 recommendation bullets for one dimension from its rows."""
    valid = [r for r in rows if r.get(field) not in (None, "Unknown", "")]
    if not valid:
        return None

    by_rev = sorted(valid, key=lambda x: _safe(x.get("revenue_cy")), reverse=True)
    items = []

    top = by_rev[0]
    items.append(
        f"Protect {top.get(field)} — top {label.lower()} at {_fmt_inr(_safe(top.get('revenue_cy')))} "
        f"({_margin(top):.0f}% margin)."
    )

    growers = [r for r in valid if _safe(r.get("growth_pct")) > 0 and _safe(r.get("revenue_py")) > 0]
    if growers:
        g = sorted(growers, key=lambda x: _safe(x.get("growth_pct")), reverse=True)[0]
        items.append(f"Scale {g.get(field)} — fastest grower at {_fmt_pct(_safe(g.get('growth_pct')))} YoY.")

    news = [r for r in valid if not _safe(r.get("revenue_py")) and _safe(r.get("revenue_cy")) > 0]
    if news:
        n = sorted(news, key=lambda x: _safe(x.get("revenue_cy")), reverse=True)[0]
        items.append(f"Test scaling {n.get(field)} — promising new {label.lower()} with no prior-year base.")

    if len(items) < 3:
        decl = [r for r in valid if _safe(r.get("growth_pct")) < 0]
        if decl:
            d = sorted(decl, key=lambda x: _safe(x.get("growth_pct")))[0]
            items.append(f"Review {d.get(field)} — down {_fmt_pct(_safe(d.get('growth_pct')))} YoY.")

    return {"name": label, "items": items[:3]}


def generate_actions(orders, spends, dimension_data: dict) -> dict:
    """
    dimension_data: {
        "summary": overall_kpis dict,
        "country"/"vendor"/"subcategory"/"utm_source"/"app_source": {window: [rows]},
    }
    """
    from datetime import datetime
    from zoneinfo import ZoneInfo

    summary     = dimension_data.get("summary", {})
    country     = dimension_data.get("country", {})
    vendor      = dimension_data.get("vendor", {})
    subcategory = dimension_data.get("subcategory", {})
    utm         = dimension_data.get("utm_source", {})

    priority = []
    watch    = []

    # ── Momentum (overall) ──
    d7  = summary.get("last_7_days",  {})
    d30 = summary.get("last_30_days", {})
    if d7 and d30:
        g7  = _safe(d7.get("revenue_growth"))
        g30 = _safe(d30.get("revenue_growth"))
        m7  = _safe(d7.get("margin_pct_cy"))
        m30 = _safe(d30.get("margin_pct_cy"))
        roas7 = _safe(d7.get("roas_cy"))

        if g7 > g30 + 10:
            priority.append(_pa(
                "P1", "Increase weekly ad spend 10–15% — momentum is building",
                f"7-day growth ({_fmt_pct(g7)}) is outpacing the 30-day trend ({_fmt_pct(g30)}).",
                f"Capture demand while {_fmt_pct(g7)} growth holds.", "Budget", "marketing"))
        elif g7 < g30 - 10 and g30 > 0:
            priority.append(_pa(
                "P1", "Hold spend flat — short-term trend weakening",
                f"7-day growth ({_fmt_pct(g7)}) is well below the 30-day average ({_fmt_pct(g30)}).",
                "Avoid scaling spend into a slowing week.", "Budget", "marketing"))

        if m7 < m30 - 5:
            watch.append(_watch(
                f"Margin compressed {m30 - m7:.0f} pts this week",
                f"This week {m7:.0f}% vs 30-day {m30:.0f}% despite {_fmt_pct(g7)} revenue growth."))
        if 0 < roas7 < 1:
            watch.append(_watch(
                f"Blended ROAS below 1.0 ({roas7:.2f}x) this week",
                "Spend is not returning revenue — pause the weakest ad sets."))

    # ── UTM channels ──
    rows7_utm = utm.get("last_7_days", [])
    if rows7_utm:
        top_utm = _top(rows7_utm, "revenue_cy")
        if top_utm:
            t    = top_utm[0]
            name = t.get("utm_source", "Unknown")
            g    = _safe(t.get("growth_pct"))
            rev  = _safe(t.get("revenue_cy"))
            mg   = _margin(t)
            if g > 10:
                priority.append(_pa(
                    "P1", f"Scale {name} — top channel with momentum",
                    f"{name} delivered {_fmt_inr(rev)} this week at {mg:.0f}% margin, {_fmt_pct(g)} YoY.",
                    f"Increase {name} daily budget 15–20%.", "UTM Source", "marketing"))
            elif g < -5:
                watch.append(_watch(
                    f"{name} declining {_fmt_pct(g)} YoY",
                    f"Still the top channel at {_fmt_inr(rev)} but losing ground — refresh creatives."))

    # ── Geo ──
    rows30_c = country.get("last_30_days", [])
    if rows30_c:
        valid = [r for r in rows30_c if r.get("country") not in (None, "Unknown")]
        growing = [r for r in valid if _safe(r.get("growth_pct")) > 20 and _safe(r.get("revenue_py")) > 0]
        if growing:
            t = _top(growing, "revenue_cy")[0]
            priority.append(_pa(
                "P1", f"Add {t['country']} as a priority geo",
                f"{t['country']} is {_fmt_pct(_safe(t.get('growth_pct')))} YoY over 30 days at {_margin(t):.0f}% margin.",
                f"Add {t['country']} targeting to all active campaigns.", "Country", "marketing"))
        # declining geo → watch
        declining = [r for r in valid if _safe(r.get("growth_pct")) < -20 and _safe(r.get("revenue_cy")) > 0]
        if declining:
            d = sorted(declining, key=lambda x: _safe(x.get("growth_pct")))[0]
            watch.append(_watch(
                f"{d['country']} revenue down {_fmt_pct(_safe(d.get('growth_pct')))}",
                f"{_fmt_inr(_safe(d.get('revenue_cy')))} over 30 days — check fulfilment and creative fatigue."))

    # ── Subcategory ──
    rows30_sub = subcategory.get("last_30_days", [])
    if rows30_sub:
        valid = [r for r in rows30_sub if r.get("subcategory") not in (None, "Unknown")]
        if valid:
            top = sorted(valid, key=lambda x: _safe(x.get("revenue_cy")), reverse=True)[0]
            priority.append(_pa(
                "P2", f"Stock up {top['subcategory']} for the next 2 weeks",
                f"{top['subcategory']}: {_fmt_inr(_safe(top.get('revenue_cy')))} in 30 days at {_margin(top):.0f}% margin.",
                "Confirm vendor capacity for a 20% volume increase.", "Subcategory", "category"))

    # ── Vendors ──
    rows30_v = vendor.get("last_30_days", [])
    if rows30_v:
        valid = [r for r in rows30_v if r.get("vendor_name") not in (None, "Unknown")]
        if valid:
            top = sorted(valid, key=lambda x: _safe(x.get("revenue_cy")), reverse=True)[0]
            priority.append(_pa(
                "P2", f"Secure priority supply from {top['vendor_name']}",
                f"{top['vendor_name']}: {_fmt_inr(_safe(top.get('revenue_cy')))} in 30 days at {_margin(top):.0f}% margin.",
                "Negotiate early access to the next collection.", "Vendor", "category"))

    _order = {"P1": 0, "P2": 1, "P3": 2}
    priority.sort(key=lambda x: _order.get(x["p"], 3))

    # ── Dimension recommendations ──
    recs = [
        _dim_recs(rows30_c,   "country",     "Country"),
        _dim_recs(rows30_v,   "vendor_name", "Vendor"),
        _dim_recs(rows30_sub, "subcategory", "Subcategory"),
        _dim_recs(rows7_utm,  "utm_source",  "UTM"),
    ]
    recs = [r for r in recs if r]

    now_ist = datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%d %b %Y, %I:%M %p IST")

    return {
        "priority_actions": priority,
        "dimension_recs":   recs,
        "watch_out":        watch,
        "meta": {
            "generated_at":   now_ist,
            "source":         "rule_based",
            "priority_count": len(priority),
            "watch_count":    len(watch),
        },
    }
