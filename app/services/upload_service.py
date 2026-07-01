"""CSV filename detection and upload processing."""
import io
import pandas as pd
from app.utils.constants import CATEGORY_KEYWORDS


def detect_from_filename(filename: str) -> dict:
    """Return {category, type, status} detected from a CSV filename."""
    name = filename.lower().replace("-", " ").replace("_", " ")

    # Detect category
    category = None
    for keyword, label in CATEGORY_KEYWORDS.items():
        if keyword in name:
            category = label
            break

    # Detect type
    file_type = None
    if "spend" in name:
        file_type = "Spends"
    elif "overall" in name or "order" in name:
        file_type = "Orders"

    status = "ready" if (category and file_type) else "unknown"

    return {
        "filename": filename,
        "category": category or "",
        "type":     file_type or "",
        "status":   status,
    }


def detect_workbook(content: bytes) -> list:
    """Read an .xlsx workbook and return per-sheet detection (no processing)."""
    sheets = pd.read_excel(io.BytesIO(content), sheet_name=None, nrows=0)
    return [detect_from_filename(name) for name in sheets.keys()]


def process_workbook(content: bytes, meta_map: dict = None) -> dict:
    """
    Read one Excel workbook (one tab per category file) and process every sheet,
    detecting category + type from the SHEET NAME (same keyword rules as filenames).

    meta_map: optional {sheet_name: {category, type}} of user-confirmed overrides.
              When provided, ONLY sheets present in meta_map are processed
              (so removed/unticked sheets are skipped).
    Returns the same shape as process_uploads().
    """
    from app.services.processor_service import DataProcessorService

    book = pd.read_excel(io.BytesIO(content), sheet_name=None)

    all_orders = []
    all_spends = []
    orders_by_cat = {}
    spends_by_cat = {}
    categories_seen = set()
    processed_count = 0

    for sheet_name, df in book.items():
        if meta_map is not None and sheet_name not in meta_map:
            continue

        det = detect_from_filename(sheet_name)
        override = (meta_map or {}).get(sheet_name, {})
        category = (override.get("category") or det["category"]).strip()
        ftype    = (override.get("type")     or det["type"]).strip()

        if not category or not ftype or df is None or df.empty:
            continue

        cat_lower = category.lower()
        categories_seen.add(category)

        if ftype == "Orders":
            processed = DataProcessorService.process_orders(df.copy(), category=category)
            all_orders.append(processed)
            orders_by_cat.setdefault(cat_lower, []).append(processed)
            processed_count += 1
        elif ftype == "Spends":
            processed = DataProcessorService.process_spends(df.copy())
            all_spends.append(processed)
            spends_by_cat.setdefault(cat_lower, []).append(processed)
            processed_count += 1

    combined_orders = pd.concat(all_orders, ignore_index=True) if all_orders else pd.DataFrame()
    combined_spends = pd.concat(all_spends, ignore_index=True) if all_spends else pd.DataFrame()

    if not combined_spends.empty:
        combined_spends = (
            combined_spends.groupby("order_date", as_index=False)
            .agg({"total_spends": "sum", "google_spend": "sum", "fb_spend": "sum"})
        )

    orders_by_cat_combined = {
        cat: pd.concat(frames, ignore_index=True) for cat, frames in orders_by_cat.items()
    }
    spends_by_cat_combined = {
        cat: pd.concat(frames, ignore_index=True) for cat, frames in spends_by_cat.items()
    }

    return {
        "orders":        combined_orders,
        "spends":        combined_spends,
        "categories":    sorted(categories_seen),
        "dataset_count": processed_count,
        "orders_by_cat": orders_by_cat_combined,
        "spends_by_cat": spends_by_cat_combined,
    }


def process_uploads(files_data: list) -> dict:
    """
    files_data: list of {filename, content_bytes, category, type}
    Returns {orders: pd.DataFrame, spends: pd.DataFrame, categories: [], dataset_count: int,
             orders_by_cat: {}, spends_by_cat: {}}
    """
    from app.services.processor_service import DataProcessorService

    all_orders = []
    all_spends = []
    orders_by_cat = {}
    spends_by_cat = {}
    categories_seen = set()

    for file_info in files_data:
        filename = file_info["filename"]
        content  = file_info["content"]
        category = file_info.get("category", "").strip()
        ftype    = file_info.get("type", "").strip()

        try:
            df = pd.read_csv(io.BytesIO(content))
        except Exception:
            continue

        cat_lower = category.lower() if category else "unknown"
        categories_seen.add(category)

        if ftype == "Orders":
            processed = DataProcessorService.process_orders(df, category=category)
            all_orders.append(processed)
            if cat_lower not in orders_by_cat:
                orders_by_cat[cat_lower] = []
            orders_by_cat[cat_lower].append(processed)

        elif ftype == "Spends":
            processed = DataProcessorService.process_spends(df)
            all_spends.append(processed)
            if cat_lower not in spends_by_cat:
                spends_by_cat[cat_lower] = []
            spends_by_cat[cat_lower].append(processed)

    combined_orders = pd.concat(all_orders, ignore_index=True) if all_orders else pd.DataFrame()
    combined_spends = pd.concat(all_spends, ignore_index=True) if all_spends else pd.DataFrame()

    # Aggregate spends by date
    if not combined_spends.empty:
        combined_spends = (
            combined_spends.groupby("order_date", as_index=False)
            .agg({
                "total_spends":  "sum",
                "google_spend":  "sum",
                "fb_spend":      "sum",
            })
        )

    # Combine per-category frames
    orders_by_cat_combined = {
        cat: pd.concat(frames, ignore_index=True)
        for cat, frames in orders_by_cat.items()
    }
    spends_by_cat_combined = {
        cat: pd.concat(frames, ignore_index=True)
        for cat, frames in spends_by_cat.items()
    }

    return {
        "orders":          combined_orders,
        "spends":          combined_spends,
        "categories":      sorted(categories_seen),
        "dataset_count":   len(files_data),
        "orders_by_cat":   orders_by_cat_combined,
        "spends_by_cat":   spends_by_cat_combined,
    }
