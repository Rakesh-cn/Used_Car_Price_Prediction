"""Data cleaning for the Quikr used-car dataset.

Reproduces the cleaning steps from the original notebook (Quikr_Analysis.ipynb).
Run from the command line:  python src/data_preprocessing.py
"""
import sys
from pathlib import Path

if __package__ in (None, ""):  # allow `python src/data_preprocessing.py`
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd

from src.config import (CLEAN_DATA_PATH, PRICE_OUTLIER_LIMIT, RAW_DATA_PATH,
                        REQUIRED_COLUMNS)


class DataPreprocessingError(Exception):
    """Raised when the dataset is missing, unreadable or malformed."""


def load_raw_data(path=RAW_DATA_PATH) -> pd.DataFrame:
    path = Path(path)
    if not path.exists():
        raise DataPreprocessingError(f"Dataset file not found: {path}")
    try:
        df = pd.read_csv(path)
    except Exception as exc:  # unreadable / corrupt CSV
        raise DataPreprocessingError(f"Could not read dataset '{path.name}': {exc}") from exc
    validate_columns(df)
    return df


def validate_columns(df: pd.DataFrame) -> None:
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise DataPreprocessingError(
            "Dataset is missing required column(s): " + ", ".join(missing)
            + ". Expected columns: " + ", ".join(REQUIRED_COLUMNS))


def clean_data(df: pd.DataFrame) -> pd.DataFrame:
    """Apply the notebook's cleaning steps in the same order."""
    validate_columns(df)
    car = df[REQUIRED_COLUMNS].copy()

    # 1. year: keep numeric values only, convert to int
    car = car[car["year"].astype(str).str.isnumeric()].copy()
    car["year"] = car["year"].astype(int)

    # 2. Price: drop "Ask For Price" (and blanks), strip commas, convert to int
    car = car[car["Price"].notna() & (car["Price"].astype(str) != "Ask For Price")].copy()
    car["Price"] = car["Price"].astype(str).str.replace(",", "", regex=False)
    car = car[car["Price"].str.isnumeric()].copy()
    car["Price"] = car["Price"].astype(int)

    # 3. kms_driven: take first token ("45,000 kms" -> "45000"), drop non-numeric
    car["kms_driven"] = (car["kms_driven"].astype(str).str.split().str.get(0)
                         .str.replace(",", "", regex=False))
    car = car[car["kms_driven"].str.isnumeric().fillna(False)].copy()
    car["kms_driven"] = car["kms_driven"].astype(int)

    # 4. fuel_type: drop missing
    car = car[~car["fuel_type"].isna()].copy()

    # 5. name: keep first three words
    car["name"] = car["name"].astype(str).str.split().str.slice(0, 3).str.join(" ")

    # 6. reset index
    return car.reset_index(drop=True)


def remove_price_outliers(df: pd.DataFrame, limit: int = PRICE_OUTLIER_LIMIT) -> pd.DataFrame:
    """Notebook step applied just before modelling: Price < 6,000,000."""
    return df[df["Price"] < limit].reset_index(drop=True)


def run_preprocessing(raw_path=RAW_DATA_PATH, clean_path=CLEAN_DATA_PATH) -> pd.DataFrame:
    raw = load_raw_data(raw_path)
    cleaned = clean_data(raw)
    Path(clean_path).parent.mkdir(parents=True, exist_ok=True)
    cleaned.to_csv(clean_path, index=False)
    print(f"Raw records     : {len(raw)}")
    print(f"Cleaned records : {len(cleaned)}  ({cleaned.shape[0]} rows x {cleaned.shape[1]} columns)")
    print(f"Saved to        : {clean_path}")
    return cleaned


if __name__ == "__main__":
    try:
        run_preprocessing()
    except DataPreprocessingError as err:
        print(f"ERROR: {err}")
        sys.exit(1)
