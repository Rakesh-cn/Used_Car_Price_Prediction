"""Make sure the cleaned dataset and trained model exist before tests run."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import CLEAN_DATA_PATH, METRICS_PATH, MODEL_PATH  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def prepared_project():
    if not CLEAN_DATA_PATH.exists():
        from src.data_preprocessing import run_preprocessing
        run_preprocessing()
    if not (MODEL_PATH.exists() and METRICS_PATH.exists()):
        from src.train_model import train
        train(compare=False)


@pytest.fixture()
def client():
    from app import create_app
    app = create_app({"TESTING": True, "ADMIN_TOKEN": "test-token", "SECRET_KEY": "test"})
    return app.test_client()
