from app.services.window_service import WindowService
from app.services.analytics_service import AnalyticsService


class DrilldownService:

    @staticmethod
    def get_drilldown(orders, dimension, value, window):
        cy_df, py_df = WindowService.get_all_windows(orders)[window]

        cy_filtered = cy_df[cy_df[dimension] == value]
        py_filtered = py_df[py_df[dimension] == value]

        cy_revenue = cy_filtered["revenue"].sum()
        py_revenue = py_filtered["revenue"].sum()
        cy_margin  = cy_filtered["margin"].sum()
        cy_orders  = cy_filtered["sell_count"].sum()

        growth     = AnalyticsService.pct_change(cy_revenue, py_revenue)
        margin_pct = round((cy_margin / cy_revenue) * 100, 1) if cy_revenue > 0 else 0
        asp        = round(cy_revenue / cy_orders, 2) if cy_orders > 0 else 0

        # Top 5 vendors within this dimension value
        top_vendors = []
        if "vendor_name" in cy_filtered.columns and dimension != "vendor_name":
            top_vendors = (
                cy_filtered.groupby("vendor_name")["revenue"]
                .sum()
                .sort_values(ascending=False)
                .head(5)
                .reset_index()
                .rename(columns={"revenue": "revenue_cy"})
                .to_dict(orient="records")
            )

        # Top 5 countries within this dimension value
        top_countries = []
        if "country" in cy_filtered.columns and dimension != "country":
            top_countries = (
                cy_filtered.groupby("country")["revenue"]
                .sum()
                .sort_values(ascending=False)
                .head(5)
                .reset_index()
                .rename(columns={"revenue": "revenue_cy"})
                .to_dict(orient="records")
            )

        return {
            "dimension":    dimension,
            "value":        value,
            "revenue_cy":   cy_revenue,
            "revenue_py":   py_revenue,
            "growth_pct":   growth,
            "orders":       int(cy_orders),
            "margin_pct":   margin_pct,
            "asp":          asp,
            "performance":  AnalyticsService.classify_performance(growth),
            "top_vendors":  top_vendors,
            "top_countries": top_countries,
        }
