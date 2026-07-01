"""In-memory session storage for uploaded DataFrames."""
import pandas as pd
from typing import Optional, Dict


class SessionService:
    _orders: Optional[pd.DataFrame] = None
    _spends: Optional[pd.DataFrame] = None
    _categories: list = []
    _dataset_count: int = 0
    _orders_by_cat: Dict[str, pd.DataFrame] = {}
    _spends_by_cat: Dict[str, pd.DataFrame] = {}

    @classmethod
    def store(
        cls,
        orders: pd.DataFrame,
        spends: pd.DataFrame,
        categories: list,
        dataset_count: int,
        orders_by_cat: dict = None,
        spends_by_cat: dict = None,
    ):
        cls._orders = orders
        cls._spends = spends
        cls._categories = categories
        cls._dataset_count = dataset_count
        cls._orders_by_cat = orders_by_cat or {}
        cls._spends_by_cat = spends_by_cat or {}

    @classmethod
    def get_orders(cls) -> pd.DataFrame:
        if cls._orders is None:
            raise RuntimeError("No data loaded. Please upload CSV files first.")
        return cls._orders

    @classmethod
    def get_spends(cls) -> pd.DataFrame:
        if cls._spends is None:
            return pd.DataFrame(columns=["order_date", "total_spends", "google_spend", "fb_spend"])
        return cls._spends

    @classmethod
    def get_for_category(cls, category: str):
        if category == "all":
            return cls.get_orders(), cls.get_spends()
        cat_lower = category.lower()
        orders = cls._orders_by_cat.get(cat_lower, cls.get_orders())
        spends = cls._spends_by_cat.get(cat_lower, cls.get_spends())
        return orders, spends

    @classmethod
    def info(cls) -> dict:
        return {
            "loaded": cls._orders is not None,
            "dataset_count": cls._dataset_count,
            "categories": cls._categories,
            "orders_rows": len(cls._orders) if cls._orders is not None else 0,
        }

    @classmethod
    def clear(cls):
        cls._orders = None
        cls._spends = None
        cls._categories = []
        cls._dataset_count = 0
        cls._orders_by_cat = {}
        cls._spends_by_cat = {}
