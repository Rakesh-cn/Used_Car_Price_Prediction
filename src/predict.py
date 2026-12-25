"""Reusable prediction + input-validation logic. The model is loaded once and cached."""
from functools import lru_cache

import joblib
import pandas as pd

from src.analytics import get_options, load_clean_data
from src.config import FEATURES, MODEL_PATH

RANGE_PERCENT = 0.10  # +/-10% display range; an approximation, NOT a confidence interval


class ModelNotAvailableError(Exception):
    """The trained pipeline is missing or cannot be loaded."""


class ValidationError(ValueError):
    """User input failed validation; the message is safe to show to users."""


@lru_cache(maxsize=1)
def load_model(path=str(MODEL_PATH)):
    try:
        return joblib.load(path)
    except FileNotFoundError as exc:
        raise ModelNotAvailableError(
            "Unable to load prediction model. Please train the model first.") from exc
    except Exception as exc:
        raise ModelNotAvailableError(
            "Unable to load prediction model. Please retrain the model.") from exc


def clear_model_cache() -> None:
    load_model.cache_clear()


def format_inr(amount) -> str:
    """Indian digit grouping: 416109 -> '₹4,16,109'."""
    n = int(round(amount))
    sign = "-" if n < 0 else ""
    s = str(abs(n))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        s = ",".join(groups + [tail])
    return f"{sign}₹{s}"


def validate_input(payload) -> dict:
    """Validate and normalise a prediction request. Raises ValidationError."""
    if not isinstance(payload, dict):
        raise ValidationError("Invalid request. Expected a JSON object.")
    opts = get_options()

    name = str(payload.get("name") or "").strip()
    company = str(payload.get("company") or "").strip()
    fuel = str(payload.get("fuel_type") or "").strip()
    for label, value in (("car name", name), ("company", company), ("fuel type", fuel)):
        if not value:
            raise ValidationError(f"Please select a {label}.")
    for key in ("year", "kms_driven"):
        if payload.get(key) in (None, ""):
            raise ValidationError(f"Please enter a value for {key.replace('_', ' ')}.")

    if name not in opts["models"]:
        raise ValidationError("The selected car model is not available in the trained dataset.")
    if company not in opts["companies"]:
        raise ValidationError("The selected company is not available in the dataset.")
    if fuel not in opts["fuel_types"]:
        raise ValidationError("The selected fuel type is not available in the dataset.")
    expected = opts["name_to_company"].get(name)
    if expected != company:
        raise ValidationError(f"{name} is listed under {expected} in the dataset, not {company}.")

    try:
        year = payload["year"]
        if isinstance(year, bool) or (isinstance(year, float) and not year.is_integer()):
            raise ValueError
        year = int(str(year).strip()) if not isinstance(year, (int, float)) else int(year)
    except (TypeError, ValueError):
        raise ValidationError("Please enter a valid manufacturing year.") from None
    if not opts["min_year"] <= year <= opts["max_year"]:
        raise ValidationError(
            f"Manufacturing year must be between {opts['min_year']} and {opts['max_year']}.")

    try:
        kms = payload["kms_driven"]
        if isinstance(kms, bool):
            raise ValueError
        kms = float(str(kms).replace(",", "").strip()) if not isinstance(kms, (int, float)) else float(kms)
        if kms != kms or kms in (float("inf"), float("-inf")) or not kms.is_integer():
            raise ValueError
        kms = int(kms)
    except (TypeError, ValueError):
        raise ValidationError("Please enter a valid number of kilometers.") from None
    if kms < 0:
        raise ValidationError("Kilometers driven cannot be negative.")
    if kms > opts["max_kms"]:
        raise ValidationError(f"Kilometers driven must be at most {opts['max_kms']:,}.")

    return {"name": name, "company": company, "year": year, "kms_driven": kms, "fuel_type": fuel}


def predict_price(name, company, year, kms_driven, fuel_type) -> int:
    """Return the predicted price in rupees (floored at the cheapest listing in the dataset)."""
    model = load_model()
    row = pd.DataFrame([[name, company, int(year), int(kms_driven), fuel_type]], columns=FEATURES)
    try:
        value = float(model.predict(row)[0])
    except Exception as exc:
        raise ModelNotAvailableError("The prediction model could not process this input.") from exc
    floor = int(load_clean_data()["Price"].min())
    return int(round(max(value, floor)))


def predict_with_details(payload) -> dict:
    """Validate, predict and build the full response used by the web UI and the API."""
    clean = validate_input(payload)
    price = predict_price(**clean)
    low, high = int(round(price * (1 - RANGE_PERCENT))), int(round(price * (1 + RANGE_PERCENT)))
    return {
        "success": True,
        "predicted_price": price,
        "formatted_price": format_inr(price),
        "range_low": low,
        "range_high": high,
        "formatted_range": f"{format_inr(low)} – {format_inr(high)}",
        "input": clean,
    }
