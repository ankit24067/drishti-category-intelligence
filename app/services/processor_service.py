import pandas as pd
from app.utils.constants import UTM_CANONICAL, INVALID_DIM_VALUES


class DataProcessorService:

    @staticmethod
    def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
        df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]
        return df

    @staticmethod
    def process_orders(df: pd.DataFrame, category: str = None) -> pd.DataFrame:
        df = DataProcessorService.normalize_columns(df)

        df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")
        df["revenue"] = pd.to_numeric(df["revenue"], errors="coerce").fillna(0)
        df["payout"] = pd.to_numeric(df["payout"], errors="coerce").fillna(0)
        df["sell_count"] = pd.to_numeric(df["sell_count"], errors="coerce").fillna(0)

        df["margin"] = df["revenue"] - df["payout"]
        df["asp"] = df.apply(
            lambda row: row["revenue"] / row["sell_count"] if row["sell_count"] > 0 else 0,
            axis=1
        )

        if category:
            df["category"] = category

        if "utm_source" in df.columns:
            df["utm_source"] = df["utm_source"].map(
                lambda x: UTM_CANONICAL.get(str(x).strip(), str(x).strip().lower())
                if pd.notna(x) else x
            )

        dim_cols = ["country", "vendor_name", "subcategory", "utm_source", "app_source"]
        for col in dim_cols:
            if col in df.columns:
                mask = df[col].astype(str).str.strip().str.lower().isin(INVALID_DIM_VALUES)
                df.loc[mask, col] = "Unknown"
            else:
                df[col] = "Unknown"

        return df

    @staticmethod
    def process_spends(df: pd.DataFrame) -> pd.DataFrame:
        if df is None or df.empty:
            return pd.DataFrame(columns=["order_date", "total_spends", "google_spend", "fb_spend"])

        df = DataProcessorService.normalize_columns(df)
        df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")

        for col in ["total_spends", "google_spend", "fb_spend"]:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)
            else:
                df[col] = 0

        return df
