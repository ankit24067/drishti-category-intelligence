import math
from app.services.window_service import WindowService


class CrossDimensionService:

    @staticmethod
    def classify_performance(growth):
        if growth is None or (isinstance(growth, float) and math.isnan(growth)):
            return "new"
        if growth > 10:
            return "top_performer"
        if growth > 5:
            return "stable"
        if growth >= 0:
            return "underperforming"
        return "worst_performing"

    @staticmethod
    def pct_change(cy, py):
        if py == 0:
            return None
        return round(((cy - py) / py) * 100, 1)

    @staticmethod
    def analyse(df, dim1, dim2, window="last_7_days", top_n=10000):
        windows = WindowService.get_all_windows(df)
        cy_df, py_df = windows[window]

        cy_grouped = cy_df.groupby([dim1, dim2]).agg(
            revenue_cy=("revenue", "sum"),
            sell_count_cy=("sell_count", "sum"),
            margin_cy=("margin", "sum")
        ).reset_index()

        py_grouped = py_df.groupby([dim1, dim2]).agg(
            revenue_py=("revenue", "sum"),
            sell_count_py=("sell_count", "sum"),
            margin_py=("margin", "sum")
        ).reset_index()

        merged = cy_grouped.merge(py_grouped, on=[dim1, dim2], how="left")
        merged.fillna(0, inplace=True)

        merged["growth_pct"] = merged.apply(
            lambda r: CrossDimensionService.pct_change(r["revenue_cy"], r["revenue_py"]),
            axis=1
        )

        merged["margin_pct"] = merged.apply(
            lambda r: round((r["margin_cy"] / r["revenue_cy"]) * 100, 1) if r["revenue_cy"] > 0 else 0,
            axis=1
        )

        merged["performance"] = merged["growth_pct"].apply(CrossDimensionService.classify_performance)
        merged = merged.sort_values(by="revenue_cy", ascending=False).head(top_n)

        return merged.to_dict(orient="records")
