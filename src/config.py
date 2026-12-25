"""Central project paths and constants (single source of truth)."""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
MODEL_DIR = BASE_DIR / "models"

RAW_DATA_PATH = DATA_DIR / "quikr_car.csv"
CLEAN_DATA_PATH = DATA_DIR / "Cleaned_Car_data.csv"
MODEL_PATH = MODEL_DIR / "LinearRegressionModel.pkl"
METRICS_PATH = MODEL_DIR / "model_metrics.json"

REQUIRED_COLUMNS = ["name", "company", "year", "Price", "kms_driven", "fuel_type"]
CATEGORICAL_FEATURES = ["name", "company", "fuel_type"]
NUMERIC_FEATURES = ["year", "kms_driven"]
FEATURES = ["name", "company", "year", "kms_driven", "fuel_type"]
TARGET = "Price"

# The notebook removes listings priced at or above this value before modelling.
PRICE_OUTLIER_LIMIT = 6_000_000
TEST_SIZE = 0.2
RANDOM_STATE = 42
