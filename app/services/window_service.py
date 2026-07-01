from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import pandas as pd


class WindowService:

    @staticmethod
    def get_anchor_date(df):
        if df is not None and not df.empty:
            max_date = df["order_date"].max()
            if pd.notna(max_date):
                return pd.Timestamp(max_date.date())
        today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
        return pd.Timestamp(today - timedelta(days=1))

    @staticmethod
    def get_window(df, end_date, days):
        start = end_date - timedelta(days=days - 1)
        return df[(df["order_date"] >= start) & (df["order_date"] <= end_date)]

    @staticmethod
    def yesterday(df):
        cy = WindowService.get_anchor_date(df)
        py = cy - timedelta(days=365)
        return WindowService.get_window(df, cy, 1), WindowService.get_window(df, py, 1)

    @staticmethod
    def last_7_days(df):
        cy = WindowService.get_anchor_date(df)
        py = cy - timedelta(days=365)
        return WindowService.get_window(df, cy, 7), WindowService.get_window(df, py, 7)

    @staticmethod
    def last_15_days(df):
        cy = WindowService.get_anchor_date(df)
        py = cy - timedelta(days=365)
        return WindowService.get_window(df, cy, 15), WindowService.get_window(df, py, 15)

    @staticmethod
    def last_30_days(df):
        cy = WindowService.get_anchor_date(df)
        py = cy - timedelta(days=365)
        return WindowService.get_window(df, cy, 30), WindowService.get_window(df, py, 30)

    @staticmethod
    def wow_7_days(df):
        cy = WindowService.get_anchor_date(df)
        current = WindowService.get_window(df, cy, 7)
        previous_end = cy - timedelta(days=7)
        previous = WindowService.get_window(df, previous_end, 7)
        return current, previous

    @staticmethod
    def get_all_windows(df):
        return {
            "yesterday":    WindowService.yesterday(df),
            "last_7_days":  WindowService.last_7_days(df),
            "last_15_days": WindowService.last_15_days(df),
            "last_30_days": WindowService.last_30_days(df),
            "wow_7_days":   WindowService.wow_7_days(df),
        }
