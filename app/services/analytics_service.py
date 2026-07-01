import pandas as pd
from app.services.window_service import WindowService


class AnalyticsService:

    @staticmethod
    def summarise(df, group_cols=None):
        if df.empty:
            if group_cols:
                return pd.DataFrame(columns=[*group_cols, "revenue", "sell_count", "margin", "asp", "margin_pct"])
            return pd.DataFrame([{"revenue": 0, "sell_count": 0, "margin": 0, "asp": 0, "margin_pct": 0}])

        grouped = df.groupby(group_cols) if group_cols else df.groupby(lambda _: "total")

        agg = grouped.agg(
            revenue=("revenue", "sum"),
            sell_count=("sell_count", "sum"),
            margin=("margin", "sum")
        ).reset_index()

        agg["asp"] = agg.apply(
            lambda r: round(r["revenue"] / r["sell_count"], 2) if r["sell_count"] > 0 else 0,
            axis=1
        )
        agg["margin_pct"] = agg.apply(
            lambda r: round((r["margin"] / r["revenue"]) * 100, 1) if r["revenue"] > 0 else 0,
            axis=1
        )
        return agg

    @staticmethod
    def pct_change(cy, py):
        if py == 0:
            return None
        return round(((cy - py) / py) * 100, 1)

    @staticmethod
    def classify_performance(pct):
        if pct is None:
            return "new"
        if pct > 10:
            return "top_performer"
        if pct > 5:
            return "stable"
        if pct >= 0:
            return "underperforming"
        return "worst_performing"

    @staticmethod
    def overall_kpis(df, spends_df):
        windows = WindowService.get_all_windows(df)
        result = {}

        for window_name, (cy_df, py_df) in windows.items():
            cy = AnalyticsService.summarise(cy_df).iloc[0]
            py = AnalyticsService.summarise(py_df).iloc[0]

            cy_start = cy_df["order_date"].min() if not cy_df.empty else None
            cy_end   = cy_df["order_date"].max() if not cy_df.empty else None
            py_start = py_df["order_date"].min() if not py_df.empty else None
            py_end   = py_df["order_date"].max() if not py_df.empty else None

            cy_spend = py_spend = 0
            if spends_df is not None and not spends_df.empty:
                if cy_start is not None:
                    cy_spend = spends_df[
                        (spends_df["order_date"] >= cy_start) &
                        (spends_df["order_date"] <= cy_end)
                    ]["total_spends"].sum()
                if py_start is not None:
                    py_spend = spends_df[
                        (spends_df["order_date"] >= py_start) &
                        (spends_df["order_date"] <= py_end)
                    ]["total_spends"].sum()

            roas_cy = round(cy["revenue"] / cy_spend, 2) if cy_spend > 0 else 0
            roas_py = round(py["revenue"] / py_spend, 2) if py_spend > 0 else 0

            result[window_name] = {
                "revenue_cy":    cy["revenue"],
                "revenue_py":    py["revenue"],
                "revenue_growth": AnalyticsService.pct_change(cy["revenue"], py["revenue"]),

                "orders_cy":    cy["sell_count"],
                "orders_py":    py["sell_count"],
                "orders_growth": AnalyticsService.pct_change(cy["sell_count"], py["sell_count"]),

                "margin_cy":    cy["margin"],
                "margin_py":    py["margin"],
                "margin_growth": AnalyticsService.pct_change(cy["margin"], py["margin"]),

                "asp_cy":       cy["asp"],
                "asp_py":       py["asp"],
                "asp_growth":   AnalyticsService.pct_change(cy["asp"], py["asp"]),

                "margin_pct_cy": cy["margin_pct"],
                "margin_pct_py": py["margin_pct"],

                "spend_cy":     cy_spend,
                "spend_py":     py_spend,
                "spend_growth": AnalyticsService.pct_change(cy_spend, py_spend),

                "roas_cy":      roas_cy,
                "roas_py":      roas_py,
                "roas_growth":  AnalyticsService.pct_change(roas_cy, roas_py),
            }

        return result
