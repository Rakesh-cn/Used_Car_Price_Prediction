"""Dataset loading (cached) and analytics derived from the cleaned dataset."""
import json
from datetime import date
from functools import lru_cache

import numpy as np
import pandas as pd

from src.config import CLEAN_DATA_PATH, METRICS_PATH, REQUIRED_COLUMNS
from src.data_preprocessing import remove_price_outliers


class DatasetUnavailableError(Exception):
    """Cleaned dataset missing or invalid."""


@lru_cache(maxsize=1)
def load_clean_data() -> pd.DataFrame:
    if not CLEAN_DATA_PATH.exists():
        raise DatasetUnavailableError(
            "Cleaned dataset not found. Run: python src/data_preprocessing.py")
    try:
        df = pd.read_csv(CLEAN_DATA_PATH)
    except Exception as exc:
        raise DatasetUnavailableError(f"Unable to read the cleaned dataset: {exc}") from exc
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise DatasetUnavailableError("Cleaned dataset is missing: " + ", ".join(missing))
    return df


def clear_caches() -> None:
    load_clean_data.cache_clear()
    get_options.cache_clear()


@lru_cache(maxsize=1)
def get_options() -> dict:
    """Dropdown values and validation limits derived from the dataset."""
    df = load_clean_data()
    name_to_company = df.drop_duplicates("name").set_index("name")["company"].to_dict()
    return {
        "companies": sorted(df["company"].unique().tolist()),
        "fuel_types": sorted(df["fuel_type"].unique().tolist()),
        "models": sorted(df["name"].unique().tolist()),
        "name_to_company": name_to_company,
        "min_year": int(df["year"].min()),
        "max_year": max(int(df["year"].max()), date.today().year),
        "max_kms": 1_000_000,
    }


def dataset_stats() -> dict:
    df = load_clean_data()
    return {
        "total_records": int(len(df)),
        "companies": int(df["company"].nunique()),
        "fuel_types": int(df["fuel_type"].nunique()),
        "avg_price": int(round(df["Price"].mean())),
        "car_models": int(df["name"].nunique()),
    }


def load_metrics():
    if not METRICS_PATH.exists():
        return None
    try:
        return json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def compute_analytics() -> dict:
    """Chart data. Uses the same Price < 60,00,000 filter the notebook applies before modelling."""
    full = load_clean_data()
    df = remove_price_outliers(full)

    by_company = df.groupby("company")["Price"].agg(["mean", "count"]).reset_index()
    avg_company = by_company.sort_values("mean", ascending=False)
    cnt_company = by_company.sort_values("count", ascending=False)

    by_fuel = df.groupby("fuel_type")["Price"].agg(["mean", "count"]).reset_index()

    counts, edges = np.histogram(df["Price"], bins=12)
    hist_labels = [f"{int(edges[i] / 1000):,}k–{int(edges[i + 1] / 1000):,}k" for i in range(len(counts))]

    models = (df.groupby(["name", "company"])["Price"].agg(["mean", "count"]).reset_index()
              .sort_values("mean", ascending=False).head(10))

    return {
        "excluded_outliers": int(len(full) - len(df)),
        "avg_price_by_company": {"labels": avg_company["company"].tolist(),
                                 "values": [int(round(v)) for v in avg_company["mean"]]},
        "count_by_company": {"labels": cnt_company["company"].tolist(),
                             "values": [int(v) for v in cnt_company["count"]]},
        "avg_price_by_fuel": {"labels": by_fuel["fuel_type"].tolist(),
                              "values": [int(round(v)) for v in by_fuel["mean"]],
                              "counts": [int(v) for v in by_fuel["count"]]},
        "price_vs_kms": [{"x": int(k), "y": int(p)} for k, p in zip(df["kms_driven"], df["Price"])],
        "price_vs_year": [{"x": int(y), "y": int(p)} for y, p in zip(df["year"], df["Price"])],
        "price_distribution": {"labels": hist_labels, "values": [int(c) for c in counts]},
        "top_models": {"labels": [f"{n}" for n in models["name"]],
                       "companies": models["company"].tolist(),
                       "values": [int(round(v)) for v in models["mean"]],
                       "counts": [int(c) for c in models["count"]]},
    }


def query_dataset(args: dict) -> dict:
    """Search / filter / sort / paginate the cleaned dataset (server side)."""
    df = load_clean_data()

    q = (args.get("search") or "").strip().lower()
    if q:
        mask = (df["name"].str.lower().str.contains(q, regex=False)
                | df["company"].str.lower().str.contains(q, regex=False)
                | df["fuel_type"].str.lower().str.contains(q, regex=False)
                | df["year"].astype(str).str.contains(q, regex=False))
        df = df[mask]
    if args.get("company"):
        df = df[df["company"] == args["company"]]
    if args.get("fuel_type"):
        df = df[df["fuel_type"] == args["fuel_type"]]

    def num(key):
        try:
            return float(args.get(key))
        except (TypeError, ValueError):
            return None

    for key, col, op in (("year_min", "year", "ge"), ("year_max", "year", "le"),
                         ("price_min", "Price", "ge"), ("price_max", "Price", "le")):
        v = num(key)
        if v is not None:
            df = df[df[col] >= v] if op == "ge" else df[df[col] <= v]

    sort = args.get("sort") if args.get("sort") in REQUIRED_COLUMNS else "Price"
    ascending = (args.get("order") or "desc").lower() == "asc"
    df = df.sort_values(sort, ascending=ascending, kind="stable")

    try:
        per_page = min(max(int(args.get("per_page", 15)), 5), 100)
        page = max(int(args.get("page", 1)), 1)
    except (TypeError, ValueError):
        per_page, page = 15, 1
    total = int(len(df))
    pages = max((total + per_page - 1) // per_page, 1)
    page = min(page, pages)
    chunk = df.iloc[(page - 1) * per_page: page * per_page]
    return {"rows": chunk.to_dict(orient="records"), "total": total, "page": page,
            "pages": pages, "per_page": per_page}
