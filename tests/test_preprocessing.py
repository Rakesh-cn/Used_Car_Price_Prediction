import pandas as pd
import pytest

from src.config import CLEAN_DATA_PATH, REQUIRED_COLUMNS
from src.data_preprocessing import (DataPreprocessingError, clean_data, load_raw_data,
                                    remove_price_outliers, validate_columns)


def sample_raw():
    return pd.DataFrame({
        "name": ["Hyundai Santro Xing XO eRLX Euro III", "Maruti Suzuki Alto 800 Vxi",
                 "Honda City ZX", "Tata Indica V2 eLS", "Ford Figo Titanium", "Audi A4 New"],
        "company": ["Hyundai", "Maruti", "Honda", "Tata", "Ford", "Audi"],
        "year": ["2007", "2018", "2012", "I want to sell my car", "2014", "2016"],
        "Price": ["80,000", "Ask For Price", "3,25,000", "1,00,000", "2,50,000", "5,00,000"],
        "kms_driven": ["45,000 kms", "22,000 kms", "Petrol", "10,000 kms", "30,000 kms", "20 kms"],
        "fuel_type": ["Petrol", "Petrol", "Petrol", "Diesel", None, "Diesel"],
    })


def test_clean_data_applies_notebook_rules():
    out = clean_data(sample_raw())
    # kept: Santro (row 0) and Audi (row 5); removed: Ask For Price, non-numeric kms,
    # non-numeric year, missing fuel type
    assert list(out["company"]) == ["Hyundai", "Audi"]
    assert list(out.index) == [0, 1]
    assert out["year"].dtype.kind == "i" and out["Price"].dtype.kind == "i" and out["kms_driven"].dtype.kind == "i"
    assert out.loc[0, "Price"] == 80000 and out.loc[0, "kms_driven"] == 45000
    assert out.loc[0, "name"] == "Hyundai Santro Xing"  # first three words


def test_missing_column_raises_meaningful_error():
    with pytest.raises(DataPreprocessingError, match="kms_driven"):
        validate_columns(sample_raw().drop(columns=["kms_driven"]))


def test_missing_file_raises(tmp_path):
    with pytest.raises(DataPreprocessingError, match="not found"):
        load_raw_data(tmp_path / "nope.csv")


def test_outlier_filter():
    df = pd.DataFrame({"Price": [100, 5_999_999, 6_000_000, 8_500_003]})
    assert list(remove_price_outliers(df)["Price"]) == [100, 5_999_999]


def test_cleaned_dataset_matches_notebook_shape():
    df = pd.read_csv(CLEAN_DATA_PATH)
    assert list(df.columns) == REQUIRED_COLUMNS
    assert df.shape == (816, 6)
    assert df["fuel_type"].notna().all()
