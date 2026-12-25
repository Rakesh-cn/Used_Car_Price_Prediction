import pytest

from src.analytics import get_options, load_clean_data
from src.predict import (ModelNotAvailableError, ValidationError, format_inr, load_model,
                         predict_price, predict_with_details, validate_input)

VALID = {"name": "Maruti Suzuki Swift", "company": "Maruti", "year": 2019,
         "kms_driven": 100, "fuel_type": "Petrol"}


def test_dataset_loading_and_options():
    df = load_clean_data()
    opts = get_options()
    assert len(df) == 816
    assert set(opts["fuel_types"]) == {"Petrol", "Diesel", "LPG"}
    assert "Maruti Suzuki Swift" in opts["models"]


def test_model_loads_once():
    assert load_model() is load_model()


def test_predict_price_returns_positive_int():
    price = predict_price(**VALID)
    assert isinstance(price, int) and price > 0


def test_unseen_category_does_not_crash():
    # handle_unknown='ignore' in the pipeline; bypass the API validation on purpose
    assert predict_price("Unknown Model X", "Maruti", 2015, 50000, "Petrol") > 0


def test_predict_with_details_range_and_format():
    r = predict_with_details(VALID)
    assert r["range_low"] < r["predicted_price"] < r["range_high"]
    assert r["formatted_price"].startswith("₹")
    assert r["input"]["name"] == VALID["name"]


def test_format_inr():
    assert format_inr(416109) == "₹4,16,109"
    assert format_inr(999) == "₹999"
    assert format_inr(12345678) == "₹1,23,45,678"


@pytest.mark.parametrize("change,fragment", [
    ({"year": "abc"}, "valid manufacturing year"),
    ({"year": 1800}, "between"),
    ({"year": 2999}, "between"),
    ({"kms_driven": -5}, "negative"),
    ({"kms_driven": "lots"}, "valid number of kilometers"),
    ({"kms_driven": 1.5}, "valid number of kilometers"),
    ({"name": "Flying Car 3000"}, "not available in the trained dataset"),
    ({"company": "Nonexistent"}, "company is not available"),
    ({"fuel_type": "Steam"}, "fuel type is not available"),
    ({"company": "Hyundai"}, "listed under Maruti"),
    ({"name": ""}, "select a car name"),
    ({"year": None}, "year"),
])
def test_invalid_input_rejected(change, fragment):
    with pytest.raises(ValidationError, match=fragment):
        validate_input({**VALID, **change})


def test_non_dict_payload_rejected():
    with pytest.raises(ValidationError):
        validate_input(["not", "a", "dict"])


def test_missing_model_file_message(tmp_path):
    with pytest.raises(ModelNotAvailableError, match="train the model first"):
        load_model.__wrapped__(str(tmp_path / "missing.pkl"))
