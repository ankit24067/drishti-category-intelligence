import numpy as np
from app.services.window_service import WindowService
from app.services.analytics_service import AnalyticsService


class DimensionService:

    @staticmethod
    def analyse_dimension(df, dimension, window="last_7_days", top_n=50):
        windows = WindowService.get_all_windows(df)

        if window not in windows:
            raise ValueError(f"Invalid window: {window}")

        cy_df, py_df = windows[window]

        cy_summary = AnalyticsService.summarise(cy_df, group_cols=[dimension])
        py_summary = AnalyticsService.summarise(py_df, group_cols=[dimension])

        merged = cy_summary.merge(
            py_summary,
            on=dimension,
            how="outer",
            suffixes=("_cy", "_py")
        ).fillna(0)

        merged["growth_pct"] = merged.apply(
            lambda row: AnalyticsService.pct_change(row["revenue_cy"], row["revenue_py"]),
            axis=1
        )

        merged["performance"] = merged["growth_pct"].apply(
            lambda x: AnalyticsService.classify_performance(None if (x is None or x != x) else x)
        )

        merged = merged.replace([np.inf, -np.inf, np.nan], 0)
        merged = merged.sort_values(by="revenue_cy", ascending=False)

        return merged.head(top_n).to_dict(orient="records")

    @staticmethod
    def summary_stats(rows):
        total = len(rows)
        growing = sum(1 for r in rows if (r.get("growth_pct") or 0) > 0)
        dropping = sum(1 for r in rows if (r.get("growth_pct") or 0) < 0)
        return {"total": total, "growing": growing, "dropping": dropping}
