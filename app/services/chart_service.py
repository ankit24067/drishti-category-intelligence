import pandas as pd
import plotly.graph_objects as go
from datetime import timedelta

from app.services.window_service import WindowService
from app.services.dimension_service import DimensionService


# ── Theme palettes (match the Claude Design tokens) ─────────────────────────────
THEMES = {
    "light": {
        "font":        "#16191f",
        "muted":       "#5d6470",
        "grid":        "#e7e9ed",
        "accent":      "#4f46e5",
        "accent_fill": "rgba(79,70,229,0.12)",
        "pos":         "#159a54",
        "pos_fill":    "rgba(21,154,84,0.12)",
        "py":          "#9aa1ac",
        "palette":     ["#4f46e5", "#159a54", "#c47e12", "#d8443c", "#5b62e8", "#0e7490", "#a9821f", "#7c3aed"],
    },
    "dark": {
        "font":        "#e8ebf1",
        "muted":       "#98a1b0",
        "grid":        "#252b37",
        "accent":      "#7c83ff",
        "accent_fill": "rgba(124,131,255,0.16)",
        "pos":         "#3ed58a",
        "pos_fill":    "rgba(62,213,138,0.16)",
        "py":          "#646c7a",
        "palette":     ["#7c83ff", "#3ed58a", "#f0b743", "#f6786f", "#8b91ff", "#22d3ee", "#d7b25c", "#a78bfa"],
    },
}


def _theme(name):
    return THEMES.get(name, THEMES["light"])


def _layout_base(t, height=260):
    """Transparent base layout so charts inherit the card background."""
    return dict(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=t["font"], size=11, family="IBM Plex Sans, system-ui, sans-serif"),
        margin=dict(l=50, r=20, t=14, b=36),
        height=height,
        legend=dict(orientation="h", y=1.04, x=0, font=dict(color=t["muted"])),
        hovermode="x unified",
    )


class ChartService:

    @staticmethod
    def create_daily_trend(orders, metric, window, title, theme="light", color_key="accent"):
        t = _theme(theme)
        cy_df, py_df = WindowService.get_all_windows(orders)[window]

        cy_daily = (
            cy_df.groupby("order_date")[metric].sum().reset_index().sort_values("order_date")
        )
        py_daily = (
            py_df.groupby("order_date")[metric].sum().reset_index().sort_values("order_date")
        )

        cy_x = cy_daily["order_date"].dt.strftime("%b %d").tolist()
        py_x = py_daily["order_date"].dt.strftime("%b %d").tolist()

        line_color = t["pos"]      if color_key == "pos" else t["accent"]
        fill_color = t["pos_fill"] if color_key == "pos" else t["accent_fill"]

        fig = go.Figure()

        # Single-point windows (e.g. "Yesterday") have no line to draw — show markers.
        single = len(cy_daily) <= 1

        # PY first (drawn underneath) — dashed, faint
        fig.add_trace(go.Scatter(
            x=py_x,
            y=py_daily[metric].tolist(),
            mode="lines+markers",
            name="PY",
            line=dict(color=t["py"], width=1.6, dash="dot"),
            marker=dict(color=t["py"], size=7 if single else 4),
            hovertemplate="₹%{y:,.0f}<extra>PY</extra>",
        ))

        # CY — filled area + line + markers
        fig.add_trace(go.Scatter(
            x=cy_x,
            y=cy_daily[metric].tolist(),
            mode="lines+markers",
            name="CY",
            line=dict(color=line_color, width=2.4),
            marker=dict(color=line_color, size=7 if single else 4),
            fill="tozeroy",
            fillcolor=fill_color,
            hovertemplate="₹%{y:,.0f}<extra>CY</extra>",
        ))

        layout = _layout_base(t)
        layout["yaxis"] = dict(showgrid=True, gridcolor=t["grid"], tickformat=",.0f", zeroline=False)
        layout["xaxis"] = dict(showgrid=False)
        layout["title"] = dict(text=title)
        fig.update_layout(**layout)

        return fig.to_json()

    @staticmethod
    def create_horizontal_bar(data, label_field, title, top_n=10, theme="light"):
        t = _theme(theme)
        items = data[:top_n]
        labels = [r.get(label_field, "") for r in items][::-1]
        values = [r.get("revenue_cy", 0) for r in items][::-1]

        fig = go.Figure(go.Bar(
            x=values,
            y=labels,
            orientation="h",
            marker_color=t["accent"],
            marker_line_width=0,
            hovertemplate="%{y}<br>₹%{x:,.0f}<extra></extra>",
        ))

        layout = _layout_base(t, height=320)
        layout["margin"]["l"] = 130
        layout["xaxis"] = dict(showgrid=True, gridcolor=t["grid"], tickformat=",.0f", zeroline=False)
        layout["yaxis"] = dict(showgrid=False)
        layout["title"] = dict(text=title)
        del layout["hovermode"]
        fig.update_layout(**layout)

        return fig.to_json()

    @staticmethod
    def create_bar_chart(data, label_field, title, theme="light"):
        t = _theme(theme)
        labels = [r.get(label_field, "") for r in data]
        values = [r.get("revenue_cy", 0) for r in data]
        palette = t["palette"]

        fig = go.Figure(go.Bar(
            x=labels,
            y=values,
            marker_color=[palette[i % len(palette)] for i in range(len(labels))],
            marker_line_width=0,
            hovertemplate="%{x}<br>₹%{y:,.0f}<extra></extra>",
        ))

        layout = _layout_base(t)
        layout["yaxis"] = dict(showgrid=True, gridcolor=t["grid"], tickformat=",.0f", zeroline=False)
        layout["xaxis"] = dict(showgrid=False)
        layout["title"] = dict(text=title)
        del layout["hovermode"]
        fig.update_layout(**layout)

        return fig.to_json()

    @staticmethod
    def create_donut(data, label_field, title, top_n=8, theme="light"):
        t = _theme(theme)
        items = data[:top_n]
        labels = [r.get(label_field, "") for r in items]
        values = [r.get("revenue_cy", 0) for r in items]
        palette = t["palette"]

        fig = go.Figure(go.Pie(
            labels=labels,
            values=values,
            hole=0.62,
            sort=True,
            direction="clockwise",
            marker=dict(colors=[palette[i % len(palette)] for i in range(len(labels))],
                        line=dict(color="rgba(0,0,0,0)", width=0)),
            textinfo="percent",
            textfont=dict(color="#ffffff", size=11),
            hovertemplate="%{label}<br>₹%{value:,.0f} (%{percent})<extra></extra>",
        ))

        layout = _layout_base(t, height=260)
        layout["margin"] = dict(l=10, r=10, t=14, b=10)
        layout["legend"] = dict(orientation="v", x=1.0, y=0.5, font=dict(color=t["muted"]))
        layout["title"] = dict(text=title)
        del layout["hovermode"]
        fig.update_layout(**layout)

        return fig.to_json()

    @staticmethod
    def generate_all_charts(orders, spends, window="last_7_days", theme="light"):
        country = DimensionService.analyse_dimension(orders, "country",     window=window, top_n=10)
        vendor  = DimensionService.analyse_dimension(orders, "vendor_name", window=window, top_n=10)
        app_src = DimensionService.analyse_dimension(orders, "app_source",  window=window, top_n=8)
        utm_src = DimensionService.analyse_dimension(orders, "utm_source",  window=window, top_n=8)

        return {
            "revenue_chart":    ChartService.create_daily_trend(orders, "revenue", window, "Revenue trend — CY vs PY", theme, "accent"),
            "margin_chart":     ChartService.create_daily_trend(orders, "margin",  window, "Margin trend — CY vs PY", theme, "pos"),
            "country_chart":    ChartService.create_horizontal_bar(country, "country",     "Top countries by revenue", theme=theme),
            "vendor_chart":     ChartService.create_horizontal_bar(vendor,  "vendor_name", "Top vendors by revenue", theme=theme),
            "app_source_chart": ChartService.create_donut(app_src, "app_source", "App source breakdown", theme=theme),
            "utm_source_chart": ChartService.create_bar_chart(utm_src, "utm_source", "UTM source breakdown", theme=theme),
        }
